from enum import Enum, unique
import datetime
import struct


@unique
class FieldType(int, Enum):
    """
    Mapeamento dos tipos DBISAM para uma enumeração Python.

    `_value_` é o ID do tipo no formato binário DBISAM.
    `_size` é o tamanho em bytes (0 para strings, cujo tamanho vem da definição da coluna).
    """

    STRING = (1, 0)
    DATE = (2, 4)
    BLOB = (3, -1)
    BOOLEAN = (4, 1)
    SHORT_INTEGER = (5, 2)
    INTEGER = (6, 4)
    FLOAT = (7, 8)
    TIMESTAMP = (11, 8)
    CURRENCY = (5383, 8)
    AUTOINCREMENT = (7430, 4)

    def __new__(cls, type_id: int, size: int):
        obj = int.__new__(cls, type_id)
        obj._value_ = type_id
        obj._size = size
        return obj

    @property
    def type_size(self) -> int:
        """Tamanho fixo do tipo em bytes (-1 = não suportado, 0 = variável)."""
        return self._size

    @property
    def type_name(self) -> str:
        """Nome legível do tipo."""
        return self.name.replace("_", " ").title()

    def get_size(self, col_size: int = 0) -> int:
        """
        Calcula o tamanho real do campo considerando o tamanho da coluna.

        Para strings, o tamanho vem da definição da coluna + 1 byte (trailing null).
        Para tipos fixos, usa o tamanho intrínseco do tipo.
        Para BLOBs, retorna 0 (dados em arquivo separado).
        """
        if self._size == -1:
            # BLOB — dados armazenados em arquivo .blb separado
            return 0
        elif self._value_ == FieldType.AUTOINCREMENT:
            return 4
        elif self._size and col_size:
            raise TypeError(
                f"Tipo {self.name} tem tamanho fixo ({self._size}) "
                f"mas recebeu col_size={col_size}."
            )
        elif self._size and not col_size:
            return self._size
        elif self._size == 0 and col_size:
            # String: +1 byte para trailing \x00
            return col_size + 1
        else:
            raise TypeError(
                f"Tipo {self.name}: nem tamanho fixo nem col_size foram fornecidos."
            )


class Field:
    """
    Representa a definição de um campo/coluna de uma tabela DBISAM.

    Armazena metadados da coluna (nome, tipo, tamanho, offset) e sabe
    decodificar valores brutos de um registro binário.
    """

    # Epoch de referência para datas DBISAM: AD 1, Jan 1
    _DATE_EPOCH = datetime.date(1, 1, 1)
    _DATETIME_EPOCH = datetime.datetime(1, 1, 1)

    def __init__(
        self,
        type_id: int,
        name: str,
        index: int,
        col_size: int,
        row_offset: int,
        encoding: str = "cp1252",
    ):
        self._type = FieldType(type_id)
        self._name = name
        self._index = index
        self._col_size = col_size
        self._size = self._type.get_size(col_size)
        self._row_offset = row_offset
        self._encoding = encoding

    def __str__(self) -> str:
        return f"{self._name} ({self._type.type_name})"

    def __repr__(self) -> str:
        return (
            f"Field(type={self._type.name}, name={self._name!r}, "
            f"index={self._index}, size={self._size}, offset={self._row_offset})"
        )

    # --- Properties ---

    @property
    def type(self) -> FieldType:
        """Tipo do campo (enum FieldType)."""
        return self._type

    @property
    def type_name(self) -> str:
        """Nome legível do tipo."""
        return self._type.type_name

    @property
    def name(self) -> str:
        """Nome do campo."""
        return self._name

    @property
    def index(self) -> int:
        """Índice do campo na tabela (começa em 1)."""
        return self._index

    @property
    def size(self) -> int:
        """Tamanho do campo em bytes."""
        return self._size

    @property
    def col_size(self) -> int:
        """Tamanho declarado na definição da coluna (relevante para strings)."""
        return self._col_size

    @property
    def row_offset(self) -> int:
        """Offset do campo dentro do registro (em bytes)."""
        return self._row_offset

    # --- Serialização ---

    def to_dict(self) -> dict:
        """
        Retorna a definição do campo como um dicionário.

        Útil para exportação JSON da estrutura da tabela.
        """
        result = {
            "index": self._index,
            "name": self._name,
            "type": self._type.name,
            "type_id": self._type.value,
            "type_name": self._type.type_name,
            "size_bytes": self._size,
            "row_offset": self._row_offset,
        }

        if self._type == FieldType.STRING:
            result["max_length"] = self._col_size

        return result

    # --- Decodificação de valores ---

    def decode_from_row(self, row_data: memoryview):
        """
        Decodifica o valor deste campo a partir dos bytes brutos de um registro.

        Retorna o valor Python correspondente, ou None se o campo estiver vazio.
        """
        field_data = row_data[self._row_offset : self._row_offset + self._size]

        # Boolean não tem marcador de campo vazio
        if self._type is FieldType.BOOLEAN:
            return bool(struct.unpack("<b", field_data)[0])

        # Todos os outros tipos: byte precedente indica se tem valor
        is_none_data = row_data[self._row_offset - 1 : self._row_offset]
        if not struct.unpack("<b", is_none_data)[0]:
            return None

        return self._decode_value(field_data)

    def _decode_value(self, field_data: memoryview):
        """Decodifica o valor bruto de acordo com o tipo do campo."""
        match self._type:
            case FieldType.STRING:
                return self._decode_string(field_data)
            case FieldType.DATE:
                return self._decode_date(field_data)
            case FieldType.BLOB:
                return None  # BLOBs estão em arquivo .blb separado
            case FieldType.SHORT_INTEGER:
                return struct.unpack("<h", field_data)[0]
            case FieldType.INTEGER:
                return struct.unpack("<i", field_data)[0]
            case FieldType.FLOAT:
                return struct.unpack("<d", field_data)[0]
            case FieldType.TIMESTAMP:
                return self._decode_timestamp(field_data)
            case FieldType.CURRENCY:
                return round(struct.unpack("<d", field_data)[0], 4)
            case FieldType.AUTOINCREMENT:
                return struct.unpack("<I", field_data)[0]
            case _:
                return None

    def _decode_string(self, field_data: memoryview) -> str:
        """Decodifica uma string usando o encoding configurado."""
        return (
            bytearray(field_data)
            .decode(self._encoding, errors="replace")
            .rstrip("\x00")
        )

    def _decode_date(self, field_data: memoryview):
        """
        Decodifica uma data DBISAM.

        O valor é um inteiro de 4 bytes representando dias desde AD 1, Jan 0.
        """
        days = struct.unpack("<i", field_data)[0]
        if days == 0:
            return None
        return self._DATE_EPOCH + datetime.timedelta(days=days - 1)

    def _decode_timestamp(self, field_data: memoryview):
        """
        Decodifica um timestamp DBISAM.

        O valor é um IEEE-754 double representando milissegundos desde AD 1, Jan 0.
        """
        milliseconds = struct.unpack("<d", field_data)[0]

        # Valores menores que 1 dia são considerados inválidos
        if milliseconds < 24 * 60 * 60 * 1000:
            return None

        ts = self._DATETIME_EPOCH
        ts += datetime.timedelta(milliseconds=milliseconds)
        ts -= datetime.timedelta(days=1)
        return ts

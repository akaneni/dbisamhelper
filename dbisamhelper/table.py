"""
dbisamhelper.table — Parser principal de tabelas DBISAM.

Lê arquivos .dat DBISAM (formato binário proprietário) e extrai:
- Metadados da tabela (checksum, data de atualização, versão, descrição)
- Definições de campos/colunas (nome, tipo, tamanho, offset)
- Registros de dados (incluindo opcionalmente registros deletados)
"""

import binascii
import datetime
import struct
from ctypes import create_string_buffer
from pathlib import Path
from typing import Iterator, Optional

from .field import Field, FieldType


class DBISAMTable:
    """
    Leitor de tabelas DBISAM (.dat).

    Uso básico:
        >>> with DBISAMTable("caminho/para/tabela.dat") as table:
        ...     print(table.structure())
        ...     for row in table.rows():
        ...         print(row)

    Ou diretamente:
        >>> table = DBISAMTable("caminho/para/tabela.dat")
        >>> table.fields()  # lista de nomes de campos
        >>> table.rows()    # gerador de registros
    """

    # Offset onde começam as definições de campo no arquivo .dat
    _FIELD_INFO_OFFSET = 0x200  # 512 bytes

    # Tamanho de cada bloco de definição de campo
    _FIELD_INFO_SIZE = 768

    def __init__(
        self,
        path: Optional[str | Path] = None,
        data: Optional[bytes] = None,
        encoding: str = "cp1252",
    ):
        """
        Inicializa o leitor de tabela DBISAM.

        Args:
            path: Caminho para o arquivo .dat
            data: Bytes brutos do arquivo (alternativo a path)
            encoding: Encoding para decodificação de strings (padrão: cp1252)
        """
        self._path: Optional[str] = None
        self._data_bytes: Optional[bytes] = None
        self._data: Optional[memoryview] = None
        self._encoding = encoding

        # Metadados do header
        self._md5_checksum: bytes = b""
        self._last_updated: Optional[datetime.datetime] = None
        self._total_fields: int = 0
        self._row_size: int = 0
        self._total_rows: int = 0
        self._deleted_rows: int = 0
        self._description: Optional[str] = None
        self._user_version: Optional[str] = None

        # Dados calculados
        self._data_offset: int = 0
        self._calc_row_area_size: int = 0
        self._row_area_size: int = 0

        # Colunas parseadas
        self._columns: list[Field] = []

        if path:
            file_path = Path(path)
            if not file_path.exists():
                raise FileNotFoundError(f"Arquivo não encontrado: {path}")
            if not file_path.suffix.lower() == ".dat":
                raise ValueError(f"Esperado arquivo .dat, recebido: {file_path.suffix}")

            with open(file_path, mode="rb") as file:
                self._path = str(file_path)
                self._data_bytes = file.read()
        elif data:
            self._path = "<memória>"
            self._data_bytes = data
        else:
            raise ValueError("Forneça 'path' ou 'data' para inicializar a tabela.")

        self._data = memoryview(self._data_bytes)
        self._parse_file_header()
        self._parse_field_definitions()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        pass

    def __repr__(self) -> str:
        return (
            f"DBISAMTable(path={self._path!r}, "
            f"fields={self._total_fields}, rows={self._total_rows})"
        )

    # =========================================================================
    # Properties — Metadados da tabela
    # =========================================================================

    @property
    def path(self) -> Optional[str]:
        """Caminho do arquivo .dat."""
        return self._path

    @property
    def md5_checksum(self) -> bytes:
        """Checksum MD5 do arquivo (bytes)."""
        return self._md5_checksum

    @property
    def md5_checksum_hex(self) -> str:
        """Checksum MD5 do arquivo (string hexadecimal)."""
        return binascii.hexlify(self._md5_checksum).decode().upper()

    @property
    def last_updated(self) -> Optional[datetime.datetime]:
        """Data da última atualização da tabela."""
        return self._last_updated

    @property
    def total_fields(self) -> int:
        """Número total de campos/colunas."""
        return self._total_fields

    @property
    def total_rows(self) -> int:
        """Número total de registros ativos."""
        return self._total_rows

    @property
    def deleted_rows(self) -> int:
        """Número de registros deletados (ainda presentes no arquivo)."""
        return self._deleted_rows

    @property
    def row_size(self) -> int:
        """Tamanho de cada registro em bytes."""
        return self._row_size

    @property
    def description(self) -> Optional[str]:
        """Descrição da tabela (definida no DBISAM)."""
        return self._description

    @property
    def user_version(self) -> Optional[str]:
        """Versão do usuário (major.minor)."""
        return self._user_version

    @property
    def columns(self) -> list[Field]:
        """Lista de definições de campo/coluna."""
        return list(self._columns)

    # =========================================================================
    # Métodos públicos
    # =========================================================================

    def fields(self) -> list[str]:
        """Retorna uma lista com os nomes de todos os campos."""
        return [col.name for col in self._columns]

    def field(self, name: str) -> Optional[Field]:
        """
        Busca um campo pelo nome (case-insensitive).

        Args:
            name: Nome do campo

        Returns:
            Objeto Field ou None se não encontrado
        """
        name_lower = name.lower()
        for col in self._columns:
            if col.name.lower() == name_lower:
                return col
        return None

    def rows(self, include_deleted: bool = False) -> Iterator[dict]:
        """
        Gerador que retorna registros da tabela como dicionários.

        Args:
            include_deleted: Se True, inclui registros marcados como deletados

        Yields:
            dict com {nome_campo: valor} para cada registro
        """
        total = self._total_rows + self._deleted_rows
        field_names = self.fields()

        for index in range(total):
            row_values = self._read_row(index, extract_deleted=include_deleted)
            if row_values is not None:
                yield dict(zip(field_names, row_values))

    def rows_list(self, include_deleted: bool = False) -> Iterator[list]:
        """
        Gerador que retorna registros como listas de valores (sem nomes).

        Args:
            include_deleted: Se True, inclui registros deletados

        Yields:
            list com valores na ordem dos campos
        """
        total = self._total_rows + self._deleted_rows

        for index in range(total):
            row_values = self._read_row(index, extract_deleted=include_deleted)
            if row_values is not None:
                yield row_values

    def row(self, index: int) -> Optional[dict]:
        """
        Lê um registro específico pelo índice.

        Args:
            index: Índice do registro (0-based)

        Returns:
            dict com {nome_campo: valor} ou None se deletado
        """
        row_values = self._read_row(index)
        if row_values is None:
            return None
        return dict(zip(self.fields(), row_values))

    def structure(self) -> dict:
        """
        Retorna a estrutura completa da tabela como dicionário.

        Inclui metadados da tabela e definições de todos os campos.
        """
        return {
            "table": {
                "path": self._path,
                "description": self._description,
                "user_version": self._user_version,
                "md5_checksum": self.md5_checksum_hex,
                "last_updated": (
                    self._last_updated.isoformat() if self._last_updated else None
                ),
                "total_fields": self._total_fields,
                "total_rows": self._total_rows,
                "deleted_rows": self._deleted_rows,
                "row_size_bytes": self._row_size,
                "data_offset": self._data_offset,
                "file_size": len(self._data) if self._data else 0,
            },
            "fields": [col.to_dict() for col in self._columns],
        }

    def dump_structure(self) -> None:
        """Imprime a estrutura da tabela no terminal de forma legível."""
        print(f"╔══════════════════════════════════════════════════")
        print(f"║  Tabela: {self._path}")
        print(f"╠══════════════════════════════════════════════════")
        print(f"║  MD5 Checksum : 0x{self.md5_checksum_hex}")
        print(f"║  Atualização  : {self._last_updated}")
        print(f"║  Descrição    : {self._description or '(nenhuma)'}")
        print(f"║  Versão       : {self._user_version}")
        print(f"║  Total Campos : {self._total_fields}")
        print(f"║  Total Linhas : {self._total_rows}")
        print(f"║  Deletados    : {self._deleted_rows}")
        print(f"║  Tam. Registro: {self._row_size} bytes")
        print(f"║  Offset Dados : {self._data_offset}")
        print(f"║  Tam. Arquivo : {len(self._data)} bytes")
        print(f"╠══════════════════════════════════════════════════")
        print(f"║  {'Idx':<5} {'Nome':<30} {'Tipo':<18} {'Tam':<8} {'Offset':<8}")
        print(f"╠══════════════════════════════════════════════════")

        for col in self._columns:
            tipo_str = col.type_name
            if col.type == FieldType.STRING:
                tipo_str = f"String({col.col_size})"

            print(
                f"║  {col.index:<5} {col.name:<30} {tipo_str:<18} "
                f"{col.size:<8} {col.row_offset:<8}"
            )

        print(f"╚══════════════════════════════════════════════════")

    # =========================================================================
    # Parsing interno
    # =========================================================================

    def _parse_file_header(self) -> None:
        """Lê e interpreta o header do arquivo .dat (primeiros 512 bytes)."""

        # MD5 checksum (ou assinatura) — 16 bytes a partir de 0x09
        self._md5_checksum = bytes(self._data[0x09 : 0x09 + 16])

        # Total de registros — 4 bytes unsigned int a partir de 0x29
        self._total_rows = struct.unpack_from("<I", self._data, 0x29)[0]

        # Tamanho do registro — 2 bytes unsigned short a partir de 0x2D
        self._row_size = struct.unpack_from("<H", self._data, 0x2D)[0]

        # Total de campos — 2 bytes unsigned short a partir de 0x2F
        self._total_fields = struct.unpack_from("<H", self._data, 0x2F)[0]

        # Data de atualização — IEEE-754 double, dias desde epoch especial
        days = struct.unpack_from("<d", self._data, 0x3F)[0]
        try:
            epoch = datetime.datetime(3798, 12, 28)
            self._last_updated = epoch + datetime.timedelta(days=days)
        except (ValueError, OverflowError):
            self._last_updated = None

        # Descrição da tabela
        desc_length = struct.unpack_from("<B", self._data, 0x47)[0]
        if desc_length > 0:
            desc_data = bytearray(self._data[0x48 : 0x48 + desc_length])
            self._description = desc_data.decode(
                self._encoding, errors="replace"
            ).rstrip("\x00")
        else:
            self._description = None

        # Versão do usuário
        u_major = struct.unpack_from("<H", self._data, 0xC1)[0]
        u_minor = struct.unpack_from("<B", self._data, 0xC3)[0]
        self._user_version = f"{u_major}.{u_minor}"

        # Calcular offset dos dados
        field_info_total_size = self._total_fields * self._FIELD_INFO_SIZE
        self._data_offset = self._FIELD_INFO_OFFSET + field_info_total_size

        # Calcular área de registros
        self._calc_row_area_size = self._total_rows * self._row_size
        self._row_area_size = len(self._data) - self._data_offset

        # Calcular registros deletados
        if self._row_size > 0:
            deleted = (self._row_area_size - self._calc_row_area_size) / self._row_size
            if not deleted.is_integer() or deleted < 0:
                # Pode indicar formato diferente ou versão incompatível
                self._deleted_rows = 0
            else:
                self._deleted_rows = int(deleted)
        else:
            self._deleted_rows = 0

        # Validar tamanho do arquivo
        calc_file_size = self._data_offset + self._calc_row_area_size
        meas_file_size = len(self._data)

        if calc_file_size > meas_file_size:
            raise IOError(
                "O tamanho real do arquivo é menor que o esperado.\n"
                f"  Calculado = {calc_file_size}\n"
                f"  Real      = {meas_file_size}\n"
                f"  Diferença = {meas_file_size - calc_file_size}"
            )

    def _parse_field_definitions(self) -> None:
        """Lê todas as definições de campo a partir do offset 0x200."""
        offset = self._FIELD_INFO_OFFSET
        self._columns = []

        for _ in range(self._total_fields):
            field_data = self._data[offset : offset + self._FIELD_INFO_SIZE]
            column = self._parse_single_field(field_data)
            self._columns.append(column)
            offset += self._FIELD_INFO_SIZE

    def _parse_single_field(self, data: memoryview) -> Field:
        """
        Parseia uma única definição de campo (768 bytes).

        Layout:
          0x00 (2 bytes) — Índice do campo (começa em 1)
          0x02 (1 byte)  — Tamanho do nome
          0x03 (N bytes) — Nome do campo
          0xA4 (2 bytes) — ID do tipo
          0xA6 (2 bytes) — Tamanho (apenas para strings)
          0xAC (2 bytes) — Offset dentro do registro
        """
        col_index = struct.unpack_from("<H", data, 0x00)[0]

        # Nome do campo: prefixado pelo tamanho
        name_length = struct.unpack_from("<B", data, 0x02)[0]
        if name_length > 162:
            raise RuntimeError(
                f"Tamanho do nome inesperado: {name_length} (máx. 162)"
            )
        col_name_buf = struct.unpack_from(f"<{name_length}s", data, 0x03)[0]
        name = create_string_buffer(col_name_buf).value.decode("utf-8")

        # Tipo do campo
        col_type_id = struct.unpack_from("<H", data, 0xA4)[0]

        # Tamanho declarado (relevante para strings)
        col_size = struct.unpack_from("<H", data, 0xA6)[0]

        # Offset dentro do registro (+1 para pular marcador de presença)
        col_offset = struct.unpack_from("<H", data, 0xAC)[0] + 1

        # Validar índice sequencial
        expected_index = len(self._columns) + 1
        if col_index != expected_index:
            raise RuntimeError(
                f"Índice de campo inesperado: {col_index}. Esperado: {expected_index}"
            )

        return Field(
            type_id=col_type_id,
            name=name,
            index=col_index,
            col_size=col_size,
            row_offset=col_offset,
            encoding=self._encoding,
        )

    def _read_row(self, index: int, extract_deleted: bool = False) -> Optional[list]:
        """
        Lê um registro específico pelo índice.

        Args:
            index: Índice do registro (0-based)
            extract_deleted: Se True, retorna mesmo registros deletados

        Returns:
            Lista de valores decodificados ou None se deletado
        """
        total = self._total_rows + self._deleted_rows

        if index < 0:
            raise IndexError(f"Índice negativo: {index}")
        if index >= total:
            raise IndexError(
                f"Índice {index} fora dos limites. Total: {total}"
            )

        row_offset = self._data_offset + (index * self._row_size)
        row_data = self._data[row_offset : row_offset + self._row_size]

        # Primeiro byte indica se o registro foi deletado
        row_deleted = struct.unpack_from("<B", row_data, 0x00)[0]

        if row_deleted and not extract_deleted:
            return None

        return [field.decode_from_row(row_data) for field in self._columns]

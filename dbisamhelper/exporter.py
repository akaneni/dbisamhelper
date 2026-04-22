"""
dbisamhelper.exporter — Exportação de tabelas DBISAM para JSON.

Converte estrutura e dados de tabelas DBISAM para formatos
serializáveis (dict/JSON) com tratamento especial de tipos
como date, datetime e bytes.
"""

import datetime
import json
from pathlib import Path
from typing import Any, Optional

from .table import DBISAMTable


class DBISAMJsonEncoder(json.JSONEncoder):
    """
    Encoder JSON customizado para tipos DBISAM.

    Converte:
    - datetime.date → string ISO 8601 (YYYY-MM-DD)
    - datetime.datetime → string ISO 8601 (YYYY-MM-DDTHH:MM:SS)
    - bytes → string hexadecimal
    """

    def default(self, obj: Any) -> Any:
        if isinstance(obj, datetime.datetime):
            return obj.isoformat()
        elif isinstance(obj, datetime.date):
            return obj.isoformat()
        elif isinstance(obj, bytes):
            return obj.hex().upper()
        return super().default(obj)


def export_structure(table: DBISAMTable) -> dict:
    """
    Exporta a estrutura da tabela como dicionário.

    Args:
        table: Instância de DBISAMTable

    Returns:
        dict com metadados e definições de campos
    """
    return table.structure()


def export_data(
    table: DBISAMTable,
    include_deleted: bool = False,
    limit: Optional[int] = None,
) -> list[dict]:
    """
    Exporta os dados da tabela como lista de dicionários.

    Args:
        table: Instância de DBISAMTable
        include_deleted: Incluir registros deletados
        limit: Número máximo de registros (None = todos)

    Returns:
        Lista de dicts com {nome_campo: valor}
    """
    result = []
    for i, row in enumerate(table.rows(include_deleted=include_deleted)):
        if limit is not None and i >= limit:
            break
        result.append(row)
    return result


def export_full(
    table: DBISAMTable,
    include_deleted: bool = False,
    limit: Optional[int] = None,
) -> dict:
    """
    Exporta estrutura + dados da tabela em um único dicionário.

    Args:
        table: Instância de DBISAMTable
        include_deleted: Incluir registros deletados
        limit: Número máximo de registros (None = todos)

    Returns:
        dict com chaves 'structure' e 'data'
    """
    return {
        "structure": export_structure(table),
        "data": export_data(table, include_deleted=include_deleted, limit=limit),
    }


def to_json(
    data: Any,
    pretty: bool = True,
    ensure_ascii: bool = False,
) -> str:
    """
    Serializa dados para JSON com encoder customizado.

    Args:
        data: dict ou list para serializar
        pretty: Formatar com indentação
        ensure_ascii: Forçar caracteres ASCII (padrão: False para manter acentos)

    Returns:
        String JSON
    """
    return json.dumps(
        data,
        cls=DBISAMJsonEncoder,
        indent=2 if pretty else None,
        ensure_ascii=ensure_ascii,
    )


def save_json(
    data: Any,
    output_path: str | Path,
    pretty: bool = True,
    ensure_ascii: bool = False,
) -> Path:
    """
    Salva dados em um arquivo JSON.

    Args:
        data: dict ou list para serializar
        output_path: Caminho do arquivo de saída
        pretty: Formatar com indentação
        ensure_ascii: Forçar caracteres ASCII

    Returns:
        Path do arquivo criado
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, "w", encoding="utf-8") as f:
        json.dump(
            data,
            f,
            cls=DBISAMJsonEncoder,
            indent=2 if pretty else None,
            ensure_ascii=ensure_ascii,
        )

    return path


def export_directory(
    directory: str | Path,
    output_dir: Optional[str | Path] = None,
    include_deleted: bool = False,
    structure_only: bool = False,
    pretty: bool = True,
) -> list[dict]:
    """
    Processa todas as tabelas .dat de um diretório.

    Args:
        directory: Diretório com arquivos .dat
        output_dir: Diretório de saída para JSONs (None = não salva)
        include_deleted: Incluir registros deletados
        structure_only: Exportar apenas estrutura (sem dados)
        pretty: Formatar JSON com indentação

    Returns:
        Lista de resultados [{file, status, output_path, error}]
    """
    dir_path = Path(directory)
    if not dir_path.is_dir():
        raise NotADirectoryError(f"Não é um diretório: {directory}")

    dat_files = sorted(dir_path.glob("*.dat"))
    if not dat_files:
        dat_files = sorted(dir_path.glob("*.DAT"))

    results = []

    for dat_file in dat_files:
        result = {
            "file": str(dat_file),
            "table_name": dat_file.stem,
            "status": "ok",
            "output_path": None,
            "error": None,
        }

        try:
            table = DBISAMTable(path=dat_file)

            if structure_only:
                data = export_structure(table)
            else:
                data = export_full(table, include_deleted=include_deleted)

            if output_dir:
                out_path = Path(output_dir)
                out_file = out_path / f"{dat_file.stem}.json"
                save_json(data, out_file, pretty=pretty)
                result["output_path"] = str(out_file)

            result["total_fields"] = table.total_fields
            result["total_rows"] = table.total_rows

        except Exception as e:
            result["status"] = "error"
            result["error"] = str(e)

        results.append(result)

    return results

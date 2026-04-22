"""
dbisamhelper — Ferramenta Python para leitura de tabelas DBISAM.

Extrai estrutura de tabelas (colunas, tipos, propriedades) e
exporta dados para JSON a partir de arquivos .dat do DBISAM.

Uso básico:
    >>> from dbisamhelper import DBISAMTable
    >>> table = DBISAMTable("caminho/para/tabela.dat")
    >>> print(table.fields())
    >>> for row in table.rows():
    ...     print(row)
"""

from .table import DBISAMTable
from .field import Field, FieldType
from .exporter import (
    export_structure,
    export_data,
    export_full,
    export_directory,
    to_json,
    save_json,
)

__version__ = "0.1.0"

__all__ = [
    "DBISAMTable",
    "Field",
    "FieldType",
    "export_structure",
    "export_data",
    "export_full",
    "export_directory",
    "to_json",
    "save_json",
]

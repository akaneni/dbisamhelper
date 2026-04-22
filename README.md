# 🗄️ DBISAM Helper

Ferramenta Python para leitura de tabelas DBISAM (`.dat`), extração de estrutura e exportação para JSON.

[![CI](https://github.com/akaneni/dbisamhelper/actions/workflows/test.yaml/badge.svg)](https://github.com/akaneni/dbisamhelper/actions/workflows/test.yaml)
[![PyPI version](https://badge.fury.io/py/dbisamhelper.svg)](https://badge.fury.io/py/dbisamhelper)
[![Python versions](https://img.shields.io/pypi/pyversions/dbisamhelper.svg)](https://pypi.org/project/dbisamhelper/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

## Instalação

```bash
# Clone o repositório
git clone https://github.com/akaneni/dbisamhelper.git
cd dbisamhelper

# Instale em modo de desenvolvimento
pip install -e .
```

## Uso via CLI

### Exibir estrutura de uma tabela

```bash
# Formato tabela no terminal
dbisamhelper structure caminho/para/tabela.dat

# Formato JSON
dbisamhelper structure caminho/para/tabela.dat --json
```

### Exportar dados para JSON

```bash
# Imprime JSON no terminal
dbisamhelper json caminho/para/tabela.dat

# Salva em arquivo
dbisamhelper json caminho/para/tabela.dat -o saida.json

# Apenas estrutura (sem dados)
dbisamhelper json caminho/para/tabela.dat --structure-only

# Primeiros 100 registros
dbisamhelper json caminho/para/tabela.dat --limit 100

# Incluir registros deletados
dbisamhelper json caminho/para/tabela.dat --include-deleted
```

### Processamento em lote

```bash
# Processa todas as .dat de um diretório
dbisamhelper batch caminho/para/diretorio/ -o saida/

# Apenas estruturas
dbisamhelper batch caminho/para/diretorio/ -o saida/ --structure-only
```

## Uso via Python

```python
from dbisamhelper import DBISAMTable, export_full, to_json

# Abrir uma tabela
table = DBISAMTable("caminho/para/tabela.dat")

# Ver estrutura
print(table.fields())          # Lista de nomes de campos
print(table.total_rows)        # Total de registros
print(table.structure())       # Dict completo da estrutura

# Iterar registros (como dicts)
for row in table.rows():
    print(row)

# Exportar tudo para JSON
data = export_full(table)
json_str = to_json(data)
print(json_str)

# Buscar campo específico
campo = table.field("NOME")
print(campo.to_dict())
```

### Context Manager

```python
from dbisamhelper import DBISAMTable

with DBISAMTable("tabela.dat") as table:
    for row in table.rows():
        print(row["NOME"], row["VALOR"])
```

## Tipos DBISAM suportados

| ID   | Tipo          | Python         |
|------|---------------|----------------|
| 1    | String        | `str`          |
| 2    | Date          | `datetime.date`|
| 3    | BLOB          | `None` *       |
| 4    | Boolean       | `bool`         |
| 5    | Short Integer | `int`          |
| 6    | Integer       | `int`          |
| 7    | Float/Double  | `float`        |
| 11   | Timestamp     | `datetime`     |
| 5383 | Currency      | `float`        |
| 7430 | AutoIncrement | `int`          |

\* BLOBs são armazenados em arquivos `.blb` separados (suporte futuro).

## Formato de saída JSON

### Estrutura da tabela

```json
{
  "table": {
    "path": "tabela.dat",
    "description": "Tabela de exemplo",
    "total_fields": 5,
    "total_rows": 1000
  },
  "fields": [
    {
      "index": 1,
      "name": "ID",
      "type": "AUTOINCREMENT",
      "type_id": 7430,
      "size_bytes": 4,
      "row_offset": 27
    }
  ]
}
```

### Dados exportados

```json
{
  "structure": { "..." },
  "data": [
    {"ID": 1, "NOME": "Exemplo", "VALOR": 99.90},
    {"ID": 2, "NOME": "Outro", "VALOR": 45.00}
  ]
}
```

## Limitações

- **Somente leitura**: não modifica arquivos DBISAM
- **DBISAM v4**: formato baseado em engenharia reversa (pode não funcionar com outras versões)
- **BLOBs**: campos BLOB retornam `None` (dados estão em arquivo `.blb` separado)
- **Encoding**: padrão `cp1252` (Windows Latin-1), configurável via `--encoding`

## Licença

MIT

"""
dbisamhelper.cli — Interface de linha de comando para o DBISAM Helper.

Subcomandos:
    structure   Mostra a estrutura de uma tabela .dat
    json        Exporta dados/estrutura para JSON
    batch       Processa todas as tabelas .dat de um diretório
"""

import argparse
import sys
from pathlib import Path

from .table import DBISAMTable
from .exporter import (
    export_structure,
    export_data,
    export_full,
    export_directory,
    to_json,
    save_json,
)


def cmd_structure(args: argparse.Namespace) -> None:
    """Exibe a estrutura da tabela no terminal."""
    try:
        table = DBISAMTable(path=args.path, encoding=args.encoding)

        if args.json:
            structure = export_structure(table)
            print(to_json(structure, pretty=True))
        else:
            table.dump_structure()

    except Exception as e:
        print(f"Erro: {e}", file=sys.stderr)
        sys.exit(1)


def cmd_json(args: argparse.Namespace) -> None:
    """Exporta dados da tabela para JSON."""
    try:
        table = DBISAMTable(path=args.path, encoding=args.encoding)

        if args.structure_only:
            data = export_structure(table)
        else:
            data = export_full(
                table,
                include_deleted=args.include_deleted,
                limit=args.limit,
            )

        json_str = to_json(data, pretty=not args.compact)

        if args.output:
            output_path = save_json(data, args.output, pretty=not args.compact)
            print(f"✓ Salvo em: {output_path}")
            print(f"  Campos: {table.total_fields}")
            print(f"  Registros: {table.total_rows}")
        else:
            print(json_str)

    except Exception as e:
        print(f"Erro: {e}", file=sys.stderr)
        sys.exit(1)


def cmd_batch(args: argparse.Namespace) -> None:
    """Processa todas as tabelas .dat de um diretório."""
    try:
        results = export_directory(
            directory=args.directory,
            output_dir=args.output,
            include_deleted=args.include_deleted,
            structure_only=args.structure_only,
            pretty=not args.compact,
        )

        print(f"╔══════════════════════════════════════════════════")
        print(f"║  Processamento em lote: {args.directory}")
        print(f"╠══════════════════════════════════════════════════")

        ok_count = 0
        err_count = 0

        for r in results:
            status_icon = "✓" if r["status"] == "ok" else "✗"

            if r["status"] == "ok":
                ok_count += 1
                fields = r.get("total_fields", "?")
                rows = r.get("total_rows", "?")
                print(
                    f"║  {status_icon} {r['table_name']:<25} "
                    f"{fields} campos, {rows} registros"
                )
                if r["output_path"]:
                    print(f"║    → {r['output_path']}")
            else:
                err_count += 1
                print(f"║  {status_icon} {r['table_name']:<25} ERRO: {r['error']}")

        print(f"╠══════════════════════════════════════════════════")
        print(
            f"║  Total: {len(results)} tabelas | ✓ {ok_count} OK | ✗ {err_count} erros"
        )
        print(f"╚══════════════════════════════════════════════════")

    except Exception as e:
        print(f"Erro: {e}", file=sys.stderr)
        sys.exit(1)


def main() -> None:
    """Entry point da CLI."""
    parser = argparse.ArgumentParser(
        prog="dbisamhelper",
        description=(
            "🗄️  DBISAM Helper — Leitura de tabelas DBISAM (.dat), "
            "extração de estrutura e exportação para JSON."
        ),
    )
    parser.add_argument(
        "--version",
        action="version",
        version="%(prog)s 0.1.0",
    )

    subparsers = parser.add_subparsers(
        dest="command",
        help="Comando a executar",
    )

    # ── Subcomando: structure ────────────────────────────────────────────
    sp_structure = subparsers.add_parser(
        "structure",
        help="Mostra a estrutura de uma tabela .dat",
        description="Exibe metadados e definições de campos de uma tabela DBISAM.",
    )
    sp_structure.add_argument(
        "path",
        type=str,
        help="Caminho para o arquivo .dat",
    )
    sp_structure.add_argument(
        "--json",
        action="store_true",
        help="Formato JSON ao invés de tabela formatada",
    )
    sp_structure.add_argument(
        "--encoding",
        type=str,
        default="cp1252",
        help="Encoding para strings (padrão: cp1252)",
    )
    sp_structure.set_defaults(func=cmd_structure)

    # ── Subcomando: json ────────────────────────────────────────────────
    sp_json = subparsers.add_parser(
        "json",
        help="Exporta dados/estrutura para JSON",
        description="Exporta dados e/ou estrutura de uma tabela DBISAM para JSON.",
    )
    sp_json.add_argument(
        "path",
        type=str,
        help="Caminho para o arquivo .dat",
    )
    sp_json.add_argument(
        "-o",
        "--output",
        type=str,
        default=None,
        help="Salvar JSON em arquivo (ao invés de stdout)",
    )
    sp_json.add_argument(
        "--structure-only",
        action="store_true",
        help="Exportar apenas a estrutura (sem dados)",
    )
    sp_json.add_argument(
        "--include-deleted",
        action="store_true",
        help="Incluir registros deletados",
    )
    sp_json.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Número máximo de registros a exportar",
    )
    sp_json.add_argument(
        "--compact",
        action="store_true",
        help="JSON compacto (sem indentação)",
    )
    sp_json.add_argument(
        "--encoding",
        type=str,
        default="cp1252",
        help="Encoding para strings (padrão: cp1252)",
    )
    sp_json.set_defaults(func=cmd_json)

    # ── Subcomando: batch ───────────────────────────────────────────────
    sp_batch = subparsers.add_parser(
        "batch",
        help="Processa todas as tabelas .dat de um diretório",
        description="Encontra e processa todos os arquivos .dat em um diretório.",
    )
    sp_batch.add_argument(
        "directory",
        type=str,
        help="Diretório contendo arquivos .dat",
    )
    sp_batch.add_argument(
        "-o",
        "--output",
        type=str,
        default=None,
        help="Diretório de saída para os arquivos JSON",
    )
    sp_batch.add_argument(
        "--structure-only",
        action="store_true",
        help="Exportar apenas estrutura (sem dados)",
    )
    sp_batch.add_argument(
        "--include-deleted",
        action="store_true",
        help="Incluir registros deletados",
    )
    sp_batch.add_argument(
        "--compact",
        action="store_true",
        help="JSON compacto (sem indentação)",
    )
    sp_batch.set_defaults(func=cmd_batch)

    # ── Parse e execução ────────────────────────────────────────────────
    args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        sys.exit(0)

    args.func(args)


if __name__ == "__main__":
    main()

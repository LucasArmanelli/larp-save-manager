"""CLI do gerenciador de saves LARP.

Nesta primeira entrega só a varredura (scan) está implementada.
Os demais comandos aparecem na ajuda como ainda não implementados.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Optional, Sequence

from larp_save_manager import __version__
from larp_save_manager.scan import render_report, scan_root


COMMANDS = ("scan", "list", "versions", "backup", "restore", "copy")

UNIMPLEMENTED = {
    "list": "listar saves",
    "versions": "mostrar versões",
    "backup": "fazer backup",
    "restore": "restaurar saves",
    "copy": "copiar saves entre pastas de versão",
}


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8")
            except (OSError, ValueError):
                pass


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="larp-save-manager",
        description=(
            "Gerenciador de saves do LARP, independente de qualquer launcher. "
            "A varredura é somente leitura."
        ),
        epilog=(
            "Exemplos:\n"
            "  python -m larp_save_manager CAMINHO_DA_RAIZ\n"
            "  python -m larp_save_manager scan CAMINHO_DA_RAIZ\n"
            "\n"
            "Comandos futuros (ainda não implementados): "
            "list, versions, backup, restore, copy."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    parser.add_argument(
        "command_or_root",
        nargs="?",
        help=(
            "Pasta raiz da instalação LARP, ou um comando "
            "(scan, list, versions, backup, restore, copy)"
        ),
    )
    parser.add_argument(
        "root",
        nargs="?",
        help="Pasta raiz, quando o primeiro argumento é um comando",
    )
    return parser


def _unimplemented(command: str) -> int:
    label = UNIMPLEMENTED.get(command, command)
    print(
        f"O comando '{command}' ({label}) ainda não está implementado. "
        "Nesta versão só a varredura somente leitura (scan) está disponível.",
        file=sys.stderr,
    )
    return 2


def _run_scan(root_value: str) -> int:
    root = Path(root_value)
    try:
        report = scan_root(root)
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except NotADirectoryError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"Não foi possível ler a raiz: {exc}", file=sys.stderr)
        return 1

    sys.stdout.write(render_report(report))
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    _configure_stdio()
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    first = args.command_or_root
    second = args.root

    if first is None:
        parser.print_help()
        return 0

    if first in UNIMPLEMENTED:
        return _unimplemented(first)

    if first == "scan":
        if not second:
            print("Informe a pasta raiz: scan CAMINHO_DA_RAIZ", file=sys.stderr)
            return 1
        return _run_scan(second)

    if first in COMMANDS:
        print(f"Comando desconhecido: {first}", file=sys.stderr)
        return 1

    if second is not None:
        print(
            "Argumentos demais. Use: python -m larp_save_manager CAMINHO_DA_RAIZ",
            file=sys.stderr,
        )
        return 1

    return _run_scan(first)


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations
import argparse
import sys
from pathlib import Path
from .tui_app import FelsokApp


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="felsok-tui", description="Interactive Textual PDB debugger")
    parser.add_argument("script", type=Path, help="Python script to debug")
    parser.add_argument("--theme", default=None, help="Code highlight theme (e.g., monokai). Optional.")
    parser.add_argument("--", dest="dashdash", nargs=argparse.REMAINDER, help=argparse.SUPPRESS)
    ns = parser.parse_args(argv)

    script = ns.script
    args = ns.dashdash or []
    # Strip leading "--" if present
    if args and args[0] == "--":
        args = args[1:]

    if not script.exists():
        print(f"Error: script not found: {script}", file=sys.stderr)
        raise SystemExit(2)

    try:
        app = FelsokApp(script, args, code_theme=ns.theme)
        app.run()
    except Exception as exc:
        print(f"TUI error: {exc}", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()

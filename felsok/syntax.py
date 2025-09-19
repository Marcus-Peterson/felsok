from __future__ import annotations
from pathlib import Path
from typing import Optional, Set
from rich.syntax import Syntax
from rich.console import Console, RenderableType
from rich.text import Text


def render_code(path: Path, line: Optional[int] = None, lexer: str = "python", theme: str | None = None) -> RenderableType:
    """Create a Rich Syntax renderable with optional line highlight.

    Args:
        path: file to read.
        line: 1-based line to highlight.
        lexer: language name for Pygments.
        theme: optional Rich theme.
    """
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except Exception as exc:
        return Text(f"Unable to read {path}: {exc}")

    hl: Set[int] = {int(line)} if line else set()

    # Attempt rich syntax; on any failure, fall back gracefully to plain text
    try:
        return Syntax(
            text,
            lexer,
            line_numbers=True,
            highlight_lines=hl,
            word_wrap=False,
            indent_guides=True,
            theme=theme,
        )
    except Exception:
        try:
            # Fallback to plain text (no theme)
            return Syntax(
                text,
                "text",
                line_numbers=True,
                highlight_lines=hl,
                word_wrap=False,
                indent_guides=True,
            )
        except Exception as exc2:
            return Text(f"Error rendering {path}: {exc2}")


def print_file(path: Path, line: Optional[int] = None, lexer: str = "python", theme: str | None = None) -> None:
    console = Console()
    try:
        console.print(render_code(path, line, lexer=lexer, theme=theme))
    except Exception as exc:
        console.print(Text(f"Unexpected error printing {path}: {exc}"))

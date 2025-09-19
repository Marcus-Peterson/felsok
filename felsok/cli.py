from __future__ import annotations
from pathlib import Path
from typing import List, Optional
import typer

from .syntax import print_file
from .headless import ExecConfig, run_headless

app = typer.Typer(add_completion=False, help="Felsok non-interactive CLI")


@app.command()
def inspect(
    file: Path = typer.Argument(..., exists=True, help="File to print with syntax highlighting"),
    line: Optional[int] = typer.Option(None, "--line", "-l", help="Highlight this 1-based line"),
    lexer: str = typer.Option("python", help="Pygments lexer name (default: python)"),
    theme: Optional[str] = typer.Option(None, help="Rich theme name (e.g., monokai)"),
) -> None:
    """Print a file with syntax highlighting to stdout."""
    if line is not None and line <= 0:
        typer.secho("--line must be a positive integer (1-based).", fg=typer.colors.RED, err=True)
        raise typer.Exit(2)
    try:
        print_file(file, line=line, lexer=lexer, theme=theme)
    except Exception as exc:
        typer.secho(f"Error: failed to render {file}: {exc}", fg=typer.colors.RED, err=True)
        raise typer.Exit(1)


@app.command("exec")
def exec_cmd(
    script: Path = typer.Argument(..., exists=True, help="Python script to run under pdb"),
    cmd: str = typer.Option("where", help="Semicolon-separated pdb commands to run at first stop"),
    brk: List[str] = typer.Option([], "--break", "-b", help="Breakpoint like file.py:42 (repeatable)"),
    brk_func: List[str] = typer.Option([], "--break-func", "-B", help="Breakpoint by function name (repeatable)"),
    no_entry_stop: bool = typer.Option(False, help="Don't stop at script entry (only hit explicit breakpoints)"),
    args: List[str] = typer.Argument([], help="Args passed to the target script. Use `--` before them."),
) -> None:
    """Run PDB headlessly, execute commands once, print output, then exit."""
    bps: list[tuple[Path, int]] = []
    try:
        for item in brk:
            if ":" not in item:
                raise typer.BadParameter(f"Invalid --break value: {item!r}; expected file.py:lineno")
            f, ln = item.rsplit(":", 1)
            ln_i = int(ln)
            if ln_i <= 0:
                raise typer.BadParameter("Breakpoint line must be a positive integer (1-based)")
            p = Path(f)
            if not p.exists():
                typer.secho(f"Warning: breakpoint file not found: {p}", fg=typer.colors.YELLOW, err=True)
            bps.append((p, ln_i))
    except ValueError:
        typer.secho("Error: --break expects an integer line number.", fg=typer.colors.RED, err=True)
        raise typer.Exit(2)

    try:
        cfg = ExecConfig(
            script=script,
            argv=[str(a) for a in args],
            pre_cmds=[*(f"break {fn}" for fn in brk_func), *[s.strip() for s in cmd.split(";")]],
            breakpoints=bps,
            stop_at_entry=not no_entry_stop,
        )
        code = run_headless(cfg)
    except Exception as exc:
        typer.secho(f"Error running headless debugger: {exc}", fg=typer.colors.RED, err=True)
        raise typer.Exit(1)
    raise typer.Exit(code)


@app.command()
def stack(
    script: Path = typer.Argument(..., exists=True, help="Python script to run under pdb and show a stack trace"),
    brk: List[str] = typer.Option([], "--break", "-b", help="Breakpoint like file.py:42 (repeatable)"),
    brk_func: List[str] = typer.Option([], "--break-func", "-B", help="Breakpoint by function name (repeatable)"),
    no_entry_stop: bool = typer.Option(False, help="Don't stop at script entry (only hit explicit breakpoints)"),
    args: List[str] = typer.Argument([], help="Args passed to the target script. Use `--` before them."),
) -> None:
    """Convenience wrapper for exec that prints a stack (where) and exits."""
    exec_cmd(
        script=script,
        cmd="where",
        brk=brk,
        brk_func=brk_func,
        no_entry_stop=no_entry_stop,
        args=args,
    )


@app.command()
def hint() -> None:
    # Show how to start the interactive TUI (separate entry point).
    typer.echo("Use: felsok-tui path/to/script.py -- [args]\nThis runs Textual directly, not through Typer.")


if __name__ == "__main__":  # pragma: no cover
    app()

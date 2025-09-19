# Felsok

- `felsok` — non-interactive CLI (Typer). Good for quick tasks:
  - `felsok inspect file.py --line 120` (syntax-highlighted output)
  - `felsok exec script.py --cmd "where; p(x); n; n; p(y)" --break file.py:42 -- arg1 arg2`

- `felsok-tui` — interactive Textual debugger (full-screen TUI):
  - `felsok-tui script.py -- --arg1 --flag`

## Install
```bash
python -m venv .venv && source .venv/bin/activate
pip install -e .
```

```bash
felsok/
  __init__.py
  syntax.py           # Rich/Pygments helpers (render & print highlighted code)
  debugger_core.py    # Pdb subclass + TUI event bridge (queues)
  tui_app.py          # Textual App (interactive)
  tui_main.py         # argparse-based entrypoint for interactive TUI
  headless.py         # Headless, one-shot pdb runner for CLI
  cli.py              # Typer app (non-interactive)
  __main__.py         # points to typer CLI only
pyproject.toml
README.md
```
# Felsok

Streamlined Python debugging with a clean CLI for automation and a full‑screen TUI for interactive workflows. Felsok keeps Typer (CLI) and Textual (TUI) separate so the UI never runs under Typer.

— felsok: non‑interactive CLI for quick, scriptable tasks
— felsok‑tui: interactive TUI for live debugging

Status: actively developed • License: MIT • Python: 3.9+

Table of Contents

- Overview
- Why Felsok
- Requirements
- Install
- Quick Start
- CLI Guide
- TUI Guide
- Recipes
- Features
- Project Layout
- Troubleshooting
- Development
- License

Overview

Felsok makes stepping through code and inspecting state fast and predictable:
- Script repeatable PDB sessions from the CLI for CI and automation.
- Use the TUI to see code, call stack, locals, and logs side by side.
- Clear errors and robust fallbacks avoid crashing on bad themes/lexers.

Why Felsok

- Fast workflows: one command for precise PDB runs.
- Clear UI: essential context in one place (code, stack, locals, log).
- Safe by default: resilient to common errors.

Requirements

- Python 3.9+
- Dependencies (installed automatically): textual>=0.50.0, rich>=13.7.0, typer>=0.12.0

Install

Stable (local):
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python -m pip install -U pip setuptools wheel
pip install .
```

Editable (dev):
```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -U pip setuptools wheel
pip install -e .
```

If editable install fails on an older toolchain, upgrade pip/setuptools as shown above.

Quick Start

Create a small script to debug (save as example.py):
```python
def bar(x):
    y = x + 1
    print("value:", y)
    return y

def foo(n):
    a = 41
    b = n
    return bar(a + b)

if __name__ == "__main__":
    foo(0)
```

Run the TUI:
```bash
felsok-tui example.py
```

Try keys: n (next), s (step), c (continue), b (break here), u/d (stack up/down). Watch the right column update with call stack, locals, and logs.

CLI Guide

Commands

- inspect — print a highlighted file (useful in CI logs)
- exec — run PDB headlessly, execute commands once, print output, then exit
- stack — convenience: print a stack trace and exit

Examples

- Highlight a file:
  felsok inspect example.py --line 5 --lexer python --theme monokai

- One‑shot PDB run:
  felsok exec example.py --cmd "where; p(a); n; p(y)" --break example.py:6 -- --flag

- Break by function name (repeatable):
  felsok exec example.py -B bar -B foo --cmd "where; c"

- Quick stack trace:
  felsok stack example.py

Options

- --cmd              Semicolon‑separated PDB commands injected at first stop
- --break, -b        Breakpoint specifiers like file.py:42 (repeatable)
- --break-func, -B   Breakpoint by function name (repeatable), e.g. -B my_func or -B module.Class.method
- --no-entry-stop    Do not break at script entry; only hit explicit breakpoints
- --                 Separator before arguments passed to the target script

Notes

- By default, Felsok breaks at the first executable line, runs --cmd, then continues.
- The exit status from your script is preserved (e.g. sys.exit(2) yields process code 2).

TUI Guide

Launch the TUI for example.py:
```bash
felsok-tui example.py -- --arg1 --flag
```

Panels

- Code — syntax‑highlighted view of the current file and line.
- Stack — live call stack (function, file:line) at the current stop.
- Locals — variables in the current frame (repr‑truncated for readability).
- Log — stdout, messages, returns, exceptions, and call/position events.

Keyboard shortcuts

- n — next (step over)
- s — step into
- c — continue
- b — break at current file:line
- u/d — navigate stack up/down
- q — quit

Tips

- Type any PDB command in the input: p expr, pp data, b file.py:42, ! code, where, args, ll, retval, etc.
- Use b to drop a breakpoint at the current file:line without typing the path.
- For large objects, prefer pp var for better readability.

Themes

- Default code theme: monokai (no setup required).
- Change code theme with --theme (optional):
  felsok-tui example.py --theme monokai
  Note: this theme affects code highlighting, not the overall UI skin.

Interactive TUI Deep Dive

Start the TUI

- Basic: `felsok-tui path/to/script.py`
- With script arguments: `felsok-tui path/to/script.py -- --arg1 value --flag`
- Theme (optional): `felsok-tui path/to/script.py --theme monokai`
- By default, Felsok stops at the first executable line of the script.

UI layout

```
+-----------------------------+---------------------+
|            Code             |       Stack         |
|                             +---------------------+
|                             |       Locals        |
|                             +---------------------+
|                             |        Log          |
+-----------------------------+---------------------+
| (Felsok) pdb command: ...                         |
+---------------------------------------------------+
```

- Code shows the current file with a highlight on the active line.
- Stack lists frames (function and file:line). New calls and returns appear in the Log.
- Locals shows variables for the current frame (repr‑truncated for readability).
- Log shows stdout, messages, exceptions, returns, calls, and other events.

Typing vs keys

- Use keys for the most common actions: `n` (next), `s` (step), `c` (continue), `b` (break here), `u`/`d` (stack up/down).
- Type any PDB command in the input box and press Enter. Examples: `p expr`, `pp obj`, `where`, `args`, `ll`, `retval`, `b file.py:42`, `b func`, `cl`, `disable 1`, `enable 1`.

Stepping and navigation

- Next (over): `n` → step to the next line in the current frame.
- Step (into): `s` → step into the next call.
- Continue: `c` → run until the next breakpoint or program end.
- Up/Down: `u` / `d` → move the current frame up/down the call stack.
- Jump to a frame by index: `frame N` (after `where` to see indices in PDB output).

Breakpoints

- Break here (current file:line): press `b`.
- Break at file and line: type `b path/to/file.py:123`.
- Break at function: type `b my_func` or `b module.Class.method`.
- List breakpoints: `b` with no args.
- Clear breakpoints: `cl` (all) or `cl N` (by number).
- Enable/disable: `enable N`, `disable N`.
- Conditional breakpoints: `b file.py:123, condition` (e.g., `b app.py:120, i > 10`).

Evaluating expressions

- Print: `p expr` (safe, reads the value).
- Pretty‑print: `pp expr`.
- Execute Python: `! statement` (e.g., `! import math; print(math.pi)`).
- Show arguments at current frame: `args`.
- Show return value (at return stops): `retval`.

Controlling flow

- Until current function returns: `return`.
- Run until a specific line: `until lineno`.
- Continue to next line within a loop: `until` (no args) while paused inside the loop.

Tips for large projects

- Use absolute paths in breakpoints when multiple files share names.
- Use function breakpoints for library code where paths are unstable.
- Keep locals readable by pretty‑printing specific variables (`pp var`).

Recipes

- Break once and print a variable, then exit:
  felsok exec app.py --cmd "p(config); c" -B main

- Hit multiple breakpoints then continue:
  felsok exec job.py -b job.py:20 -b job.py:55 --cmd "where; c"

- Inspect file around a failing line in CI:
  felsok inspect src/module.py --line 133 --lexer python --theme monokai

Features

- Clean separation of Typer CLI and Textual TUI
- Headless, one‑shot PDB command injection for automation/CI
- Programmatic file/line and function breakpoints
- Structured events for UI: position, stack, locals, call, return, exception, stdout, message
- Syntax‑highlighted code rendering with Rich and graceful fallbacks

Project Layout

```
felsok/
  __init__.py
  __main__.py        # python -m felsok -> CLI
  cli.py             # Typer app (non‑interactive)
  headless.py        # Headless one‑shot PDB runner for CLI
  debugger_core.py   # PDB subclass + TUI event bridge (queues)
  syntax.py          # Rich/Pygments helpers (render & print code)
  tui_app.py         # Textual app (interactive UI)
  tui_main.py        # argparse entrypoint for TUI
pyproject.toml
LICENSE
README.md
```

Troubleshooting

- Editable install: if pip install -e . fails, upgrade pip and setuptools and try again.
- Lexer/theme issues: falls back automatically; try --lexer python or a different --theme.
- Breakpoint file paths: use paths relative to your CWD or absolute paths if needed.
- Line numbers: all line numbers are 1‑based.

Development

Run from source:
```bash
python -m felsok --help        # Typer CLI
python -m felsok.cli --help    # Same as above
python -m felsok.tui_main      # TUI entrypoint
```

Build a wheel:
```bash
python -m pip wheel --no-deps .
```

License

MIT — see LICENSE for details.

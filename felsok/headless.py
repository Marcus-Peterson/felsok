from __future__ import annotations
import ast
import io
import pdb
import sys
import traceback
from dataclasses import dataclass
from pathlib import Path
from typing import List, Sequence
from .debugger_core import run_script


@dataclass
class ExecConfig:
    script: Path
    argv: List[str]
    pre_cmds: List[str]
    breakpoints: List[tuple[Path, int]]
    stop_at_entry: bool = True


class HeadlessPdb(pdb.Pdb):
    """A Pdb that runs a one-shot set of commands at the first stop, then continues."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._did_inject = False
        self._pre_cmds: list[str] = []

    def set_pre_cmds(self, cmds: Sequence[str]) -> None:
        self._pre_cmds = [c for c in cmds if c and c.strip()]

    def interaction(self, frame, traceback):  # type: ignore[override]
        if not self._did_inject and self._pre_cmds:
            # queue commands to run automatically, then continue
            self.cmdqueue.extend(list(self._pre_cmds) + ["continue"])  # type: ignore[attr-defined]
            self._did_inject = True
        return super().interaction(frame, traceback)


def _first_stmt_lineno(py_file: Path) -> int:
    try:
        node = ast.parse(py_file.read_text(encoding="utf-8", errors="replace"))
        if getattr(node, "body", None):
            return max(1, int(getattr(node.body[0], "lineno", 1)))
    except Exception:
        pass
    return 1


def run_headless(cfg: ExecConfig) -> int:
    sys.argv = [str(cfg.script)] + list(cfg.argv)
    dbg = HeadlessPdb(stdin=io.StringIO(""), stdout=sys.stdout, readrc=False)

    # Programmatic breakpoints
    for p, ln in cfg.breakpoints:
        dbg.set_break(str(p), int(ln))

    # Entry stop
    if cfg.stop_at_entry:
        dbg.set_break(str(cfg.script), _first_stmt_lineno(cfg.script), temporary=True)

    dbg.set_pre_cmds(cfg.pre_cmds)

    try:
        run_script(dbg, str(cfg.script))
        return 0
    except SystemExit as e:
        return int(getattr(e, "code", 0) or 0)
    except BaseException:
        traceback.print_exc()
        return 1

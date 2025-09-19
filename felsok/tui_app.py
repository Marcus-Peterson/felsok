from __future__ import annotations
from pathlib import Path
import queue
import sys
import threading
import traceback
from textual.app import App, ComposeResult
from textual.widgets import Header, Footer, Input, Static, RichLog
from textual.containers import Horizontal, Vertical

from .syntax import render_code
from .debugger_core import EventPdb, QueueInput, QueueOutput, run_script
from .headless import _first_stmt_lineno


class CodeView(Static):
    def __init__(self, code_theme: str | None = None, **kwargs):
        super().__init__(**kwargs)
        self.code_theme = code_theme
    def set_code(self, path: Path, line: int | None = None) -> None:
        try:
            self.update(render_code(path, line, lexer="python", theme=self.code_theme))
        except Exception as exc:  # pragma: no cover
            self.update(f"Unable to open {path}: {exc}")


class FelsokApp(App):
    CSS = """
    Screen { layout: vertical; }
    #main { height: 1fr; }
    #code { width: 2fr; }
    #side { width: 1fr; }
    #stack { height: 1fr; }
    #vars  { height: 1fr; }
    #log   { height: 2fr; }
    #cmd  { height: 3; }
    """
    BINDINGS = [
        ("q", "quit", "Quit"),
        ("n", "step_next", "Next"),
        ("s", "step_into", "Step"),
        ("c", "cont", "Continue"),
        ("b", "break_here", "Break here"),
        ("u", "up", "Up"),
        ("d", "down", "Down"),
    ]

    def __init__(self, script: Path, argv: list[str], code_theme: str | None = None):
        super().__init__()
        self.script = script
        self.argv = argv
        # Avoid clobbering Textual's App.theme property; store code highlighting theme separately.
        self.code_theme = code_theme or "monokai"
        self.code = CodeView(code_theme=self.code_theme, id="code")
        self.stack = Static(id="stack")
        self.vars = Static(id="vars")
        self.event_log = RichLog(id="log")
        self.cmd = Input(placeholder="(Felsok) Keys: n s c b u d | Or type PDB commands", id="cmd")
        # Queues and debugger wire-up
        self.cmd_q: "queue.Queue[str]" = queue.Queue()
        self.ui_q: "queue.Queue[dict]" = queue.Queue()
        self.stdin = QueueInput(self.cmd_q)
        self.stdout = QueueOutput(self.ui_q)
        self.thread: threading.Thread | None = None

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal(id="main"):
            yield self.code
            with Vertical(id="side"):
                yield self.stack
                yield self.vars
                yield self.event_log
        yield self.cmd
        yield Footer()

    def on_mount(self) -> None:
        self._start_debugger()
        self.set_interval(0.05, self._drain_events)

    def _start_debugger(self) -> None:
        def target() -> None:
            sys.argv = [str(self.script)] + list(self.argv)
            dbg = EventPdb(stdin=self.stdin, stdout=self.stdout, ui_queue=self.ui_q)
            try:
                # Stop at the first executable line of the target script.
                try:
                    first = _first_stmt_lineno(self.script)
                    dbg.set_break(str(self.script), first, temporary=True)
                except Exception:
                    pass
                run_script(dbg, str(self.script))
            except SystemExit:
                pass
            except BaseException:
                tb = traceback.format_exc()
                self.ui_q.put({"event": "stderr", "text": tb})
            finally:
                self.ui_q.put({"event": "exit"})
        self.thread = threading.Thread(target=target, name="FelsokPdb", daemon=True)
        self.thread.start()
        # Auto-continue to the first real breakpoint (we set a temporary entry breakpoint above).
        try:
            self.cmd_q.put("c\n")
        except Exception:
            pass

    def _drain_events(self) -> None:
        while True:
            try:
                ev = self.ui_q.get_nowait()
            except Exception:
                break
            try:
                et = ev.get("event")
                if et in {"stdout", "message", "stderr"}:
                    self.event_log.write(ev.get("text", ""))
                elif et == "position":
                    self._pos_file = Path(ev["file"])
                    self._pos_line = int(ev["line"])
                    # Only update the code view for real files on disk (ignore pseudo-files like "<string>")
                    if self._pos_file.exists():
                        self.code.set_code(self._pos_file, self._pos_line)
                elif et == "exception":
                    self.event_log.write(f"Exception at {ev['file']}:{ev['line']} {ev['type']}: {ev['msg']}")
                elif et == "return":
                    self.event_log.write(f"Return from {ev['file']}:{ev['line']} -> {ev['value']}")
                elif et == "call":
                    self.event_log.write(f"Call {ev.get('func','?')} at {ev.get('file','?')}:{ev.get('line','?')}")
                elif et == "stack":
                    lines = []
                    for idx, fr in enumerate(ev.get("frames", [])):
                        lines.append(f"#{idx:02d} {fr.get('func','?')} — {fr.get('file','?')}:{fr.get('line','?')}")
                    self.stack.update("\n".join(lines) if lines else "<empty stack>")
                elif et == "locals":
                    locs = ev.get("locals", {})
                    if locs:
                        text = "\n".join(f"{k} = {v}" for k, v in list(locs.items())[:50])
                    else:
                        text = "<no locals>"
                    self.vars.update(text)
                elif et == "exit":
                    self.event_log.write("Debugger finished.")
                else:
                    self.event_log.write(f"Unknown event: {ev}")
            except Exception as exc:
                self.event_log.write(f"UI error handling event {ev!r}: {exc}")

    def on_input_submitted(self, event: Input.Submitted) -> None:
        cmd = event.value.strip()
        if cmd:
            if not cmd.endswith("\n"):
                cmd += "\n"
            self.cmd_q.put(cmd)
            self.cmd.value = ""

    # Key bindings / actions
    def action_step_next(self) -> None:
        self.cmd_q.put("n\n")

    def action_step_into(self) -> None:
        self.cmd_q.put("s\n")

    def action_cont(self) -> None:
        self.cmd_q.put("c\n")

    def action_up(self) -> None:
        self.cmd_q.put("u\n")

    def action_down(self) -> None:
        self.cmd_q.put("d\n")

    def action_break_here(self) -> None:
        try:
            f = getattr(self, "_pos_file", None)
            l = getattr(self, "_pos_line", None)
            if f and l:
                self.cmd_q.put(f"break {f}:{l}\n")
        except Exception:
            pass

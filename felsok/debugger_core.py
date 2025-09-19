from __future__ import annotations
import io
import pdb
import traceback
import runpy
from typing import Any


class QueueInput(io.TextIOBase):
    """File-like that pulls commands (lines) from a queue."""
    def __init__(self, q):
        self.q = q
    def readable(self) -> bool:  # type: ignore[override]
        return True
    def readline(self, *args, **kwargs) -> str:  # type: ignore[override]
        return self.q.get()  # blocks
    def read(self, *args, **kwargs) -> str:  # type: ignore[override]
        return self.readline()


class QueueOutput(io.TextIOBase):
    """File-like that pushes text events to a queue."""
    def __init__(self, event_q):
        self.event_q = event_q
    def writable(self) -> bool:  # type: ignore[override]
        return True
    def write(self, s: str) -> int:  # type: ignore[override]
        if s:
            self.event_q.put({"event": "stdout", "text": s})
        return len(s)


class EventPdb(pdb.Pdb):
    """Pdb that emits structured events for a TUI."""
    def __init__(self, ui_queue=None, *args, **kwargs):
        self.ui_queue = ui_queue
        super().__init__(*args, **kwargs)

    def _emit(self, payload: dict) -> None:
        if self.ui_queue:
            try:
                self.ui_queue.put(payload)
            except Exception:
                pass

    def _stack_for(self, frame):
        frames: list[dict[str, Any]] = []
        i = 0
        while frame is not None and i < 64:
            try:
                frames.append({
                    "file": frame.f_code.co_filename,
                    "line": frame.f_lineno,
                    "func": frame.f_code.co_name,
                })
            except Exception:
                break
            frame = frame.f_back
            i += 1
        return frames

    def _locals_for(self, frame):
        out: dict[str, str] = {}
        try:
            locs = frame.f_locals or {}
        except Exception:
            locs = {}
        for k, v in list(locs.items())[:200]:  # avoid extremely large dumps
            try:
                r = repr(v)
            except Exception:
                r = "<unrepr>"
            if len(r) > 200:
                r = r[:197] + "..."
            out[str(k)] = r
        return out

    def user_line(self, frame):
        try:
            f = frame.f_code.co_filename
            l = frame.f_lineno
            self._emit({"event": "position", "file": f, "line": l})
            self._emit({"event": "stack", "frames": self._stack_for(frame)})
            self._emit({"event": "locals", "locals": self._locals_for(frame)})
        finally:
            return super().user_line(frame)

    def user_return(self, frame, return_value):
        try:
            self._emit({
                "event": "return",
                "file": frame.f_code.co_filename,
                "line": frame.f_lineno,
                "value": repr(return_value),
            })
        finally:
            return super().user_return(frame, return_value)

    def user_exception(self, frame, exc_info):
        try:
            et, ev, _tb = exc_info
            self._emit({
                "event": "exception",
                "file": frame.f_code.co_filename,
                "line": frame.f_lineno,
                "type": getattr(et, "__name__", str(et)),
                "msg": str(ev),
            })
        finally:
            return super().user_exception(frame, exc_info)

    def message(self, msg):
        self._emit({"event": "message", "text": msg})
        return super().message(msg)

    def user_call(self, frame, argument_list):
        try:
            self._emit({
                "event": "call",
                "file": frame.f_code.co_filename,
                "line": frame.f_lineno,
                "func": frame.f_code.co_name,
                "args": argument_list,
            })
        finally:
            return super().user_call(frame, argument_list)


def run_script(dbg: pdb.Pdb, script_path: str) -> None:
    """Run a Python script under Pdb, compatible across Python versions.

    Uses private _runscript when available; otherwise executes runpy.run_path
    under the debugger.
    """
    runner = getattr(dbg, "_runscript", None)
    if callable(runner):
        runner(script_path)  # type: ignore[misc]
        return
    # Fallback: execute via runpy using runcall to avoid a "<string>" frame
    dbg.runcall(runpy.run_path, script_path, run_name="__main__")

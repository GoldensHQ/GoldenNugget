"""Deep-inspection helpers for the GoldenNugget debug console.

Every helper is plain synchronous Python and safe to call from the console.
They are injected into the debug namespace under short names so an external
attach can explore the live process without importing anything first.
"""

from __future__ import annotations

import ctypes
import gc
import sys
import threading
from typing import Any, List, Optional

try:
    from PySide6.QtWidgets import QApplication, QWidget
except Exception:  # pragma: no cover - optional at import
    QApplication = None  # type: ignore
    QWidget = None  # type: ignore


def threads() -> List[dict]:
    """Return every live thread with its current Python stack."""
    frames = sys._current_frames()
    result = []
    for tid, frame in frames.items():
        stack = []
        f = frame
        while f is not None:
            stack.append(f"{f.f_code.co_filename}:{f.f_lineno} in {f.f_code.co_name}")
            f = f.f_back
        t = threading.Thread.__dict__.get("_threads", {}).get(tid) if False else None
        # find thread object
        tname = None
        for th in threading.enumerate():
            if th.ident == tid:
                tname = th.name
                break
        result.append({"tid": tid, "name": tname, "stack": stack})
    return result


def all_widgets() -> List[Any]:
    if QApplication is None:
        return []
    app = QApplication.instance()
    if app is None:
        return []
    return list(app.allWidgets())


def ui_tree(root=None, depth: int = 0, max_depth: int = 8) -> str:
    if QWidget is None:
        return "Qt unavailable"
    if root is None:
        app = QApplication.instance() if QApplication is not None else None
        roots = list(app.topLevelWidgets()) if app is not None else []
    else:
        roots = [root]
    lines = []
    def walk(w, d):
        if d > max_depth:
            return
        indent = "  " * d
        try:
            name = w.objectName() or w.__class__.__name__
        except Exception:
            name = repr(w)
        lines.append(f"{indent}{w.__class__.__name__} name={name!r} visible={getattr(w,'isVisible',lambda: '?')()}")
        try:
            for c in w.children():
                if isinstance(c, QWidget):
                    walk(c, d + 1)
        except Exception:
            pass
    for r in roots:
        walk(r, depth)
    return "\n".join(lines)


def by_id(obj_id: int) -> Optional[Any]:
    """Return the live object whose id() == obj_id, if still alive."""
    for o in gc.get_objects():
        if id(o) == obj_id:
            return o
    return None


def objects_of_type(name: str) -> List[Any]:
    out = []
    for o in gc.get_objects():
        if type(o).__name__ == name or type(o).__qualname__ == name:
            out.append(o)
    return out


def mem(addr: int, size: int = 64) -> bytes:
    """Read `size` raw bytes from a (process) memory address. Unsafe."""
    buf = (ctypes.c_ubyte * size)()
    ctypes.memmove(buf, addr, size)
    return bytes(buf)


def modules() -> List[str]:
    return sorted(sys.modules.keys())


def asyncio_tasks() -> List[str]:
    out = []
    try:
        import asyncio
        for t in asyncio.all_tasks():
            out.append(repr(t))
    except Exception as e:
        out.append(f"err: {e}")
    return out


def phone_lockdown():
    """Open a lockdown session to the currently selected device (best-effort)."""
    try:
        import asyncio
        from src.devicemanagement.session import lockdown_session
        # The UDID comes from the live device manager when available.
        udid = None
        try:
            dm = None
            # search globals of main module
            import sys as _sys
            main = _sys.modules.get("__main__")
            if main is not None:
                dm = getattr(main, "dm", None)
            if dm is not None:
                udid = dm.get_current_device_udid() if hasattr(dm, "get_current_device_udid") else None
        except Exception:
            udid = None
        if udid is None:
            return None
        async def _open():
            async with lockdown_session(udid) as ld:
                return ld
        return asyncio.run(_open())
    except Exception as e:
        return f"error: {e}"


def phone_debugserver_hint() -> str:
    return (
        "On-device native debugging requires the iOS developer disk image plus a "
        "routable tunnel. Use pymobiledevice3 from a terminal, e.g.:\n"
        "  pymobiledevice3 developer debugserver start-server --local-port 6666\n"
        "then connect LLDB with:\n"
        "  platform select remote-ios\n"
        "  process connect connect://127.0.0.1:6666\n"
        "The app's device_manager (exposed as `device_manager`) can provide the UDID."
    )


def eval_in_globals(expr: str, ns: dict) -> Any:
    return eval(expr, ns)


HELPERS = {
    "threads": threads,
    "all_widgets": all_widgets,
    "ui_tree": ui_tree,
    "by_id": by_id,
    "objects_of_type": objects_of_type,
    "mem": mem,
    "modules": modules,
    "asyncio_tasks": asyncio_tasks,
    "phone_lockdown": phone_lockdown,
    "phone_debugserver_hint": phone_debugserver_hint,
}

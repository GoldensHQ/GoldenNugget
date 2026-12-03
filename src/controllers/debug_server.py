"""Optional in-process debugger for GoldenNugget.

Started only when explicitly requested (``--debug-server`` on the command
line or the ``GOLDENNUGGET_DEBUG_PORT`` environment variable). It opens a
TCP socket bound to **localhost only** and serves a single interactive
Python REPL per connection, with the running application's objects in its
namespace. Nothing is enabled by default and the socket never binds to a
public interface, so the attack surface is limited to the local machine.

The REPL runs on a dedicated thread; Qt objects must still be touched only
from the GUI thread, but read-only inspection and calling thread-safe
helpers is fine.
"""

from __future__ import annotations

import code
import socket
import threading
from typing import Any, Dict, Optional

try:
    from .debug_helpers import HELPERS as _DEBUG_HELPERS
except Exception:  # pragma: no cover
    _DEBUG_HELPERS = {}


class _DebugConsole(code.InteractiveConsole):
    def __init__(self, namespace: Dict[str, Any]) -> None:
        super().__init__(locals=namespace)
        self.stdin = None
        self.stdout = None
        self.stderr = None

    def write(self, data: str) -> None:
        stream = self.stdout if self.stdout is not None else None
        if stream is not None:
            try:
                stream.write(data)
                stream.flush()
            except Exception:
                pass
        else:
            try:
                import sys as _sys
                _sys.stdout.write(data)
            except Exception:
                pass

    def raw_input(self, prompt: str = "") -> str:
        if self.stdout is not None:
            try:
                self.stdout.write(prompt)
                self.stdout.flush()
            except Exception:
                pass
        stream = self.stdin if self.stdin is not None else None
        if stream is None:
            return input(prompt)
        line = stream.readline()
        if not line:
            raise EOFError
        return line.rstrip("\n")

    def interact(self, banner: Optional[str] = None, exitmsg: Optional[str] = None) -> None:
        import sys as _sys
        _old_stdout = _sys.stdout
        _old_stderr = _sys.stderr
        _old_stdin = _sys.stdin
        if self.stdout is not None:
            _sys.stdout = self.stdout
        if self.stderr is not None:
            _sys.stderr = self.stderr
        if self.stdin is not None:
            _sys.stdin = self.stdin
        try:
            super().interact(banner=banner, exitmsg=exitmsg)
        finally:
            _sys.stdout = _old_stdout
            _sys.stderr = _old_stderr
            _sys.stdin = _old_stdin


_server_thread: Optional[threading.Thread] = None
_server_socket: Optional[socket.socket] = None


def start_debug_server(context: Dict[str, Any], port: int = 5678) -> int:
    """Start the localhost debug console. Returns the bound port (0 on failure)."""
    global _server_thread, _server_socket

    if _server_thread is not None and _server_thread.is_alive():
        return _server_socket.getsockname()[1] if _server_socket else 0

    # Merge deep-inspection helpers into the exposed namespace.
    merged = dict(context)
    for name, fn in _DEBUG_HELPERS.items():
        merged.setdefault(name, fn)
    merged.setdefault("gc", __import__("gc"))
    merged.setdefault("sys", __import__("sys"))
    merged.setdefault("threading", __import__("threading"))
    context = merged

    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("127.0.0.1", port))
        sock.listen(16)
    except OSError:
        try:
            sock.close()
        except Exception:
            pass
        return 0

    _server_socket = sock
    bound_port = sock.getsockname()[1]

    def _handle_client(client) -> None:
        try:
            with client:
                rfile = client.makefile("r", encoding="utf-8", errors="replace")
                wfile = client.makefile("w", encoding="utf-8", errors="replace", buffering=1)
                console = _DebugConsole(dict(context))
                console.stdin = rfile
                console.stdout = wfile
                console.stderr = wfile
                banner = (
                    "GoldenNugget debug console\n"
                    "Available names: " + ", ".join(sorted(context)) + "\n"
                    "Type 'exit()' or close the connection to detach.\n"
                )
                console.interact(banner=banner, exitmsg="detached")
        except Exception:
            pass

    def _serve() -> None:
        while True:
            try:
                client, _ = sock.accept()
            except OSError:
                break
            threading.Thread(target=_handle_client, args=(client,), daemon=True).start()

    thread = threading.Thread(target=_serve, name="gn-debug-console", daemon=True)
    thread.start()
    _server_thread = thread
    return bound_port


def stop_debug_server() -> None:
    global _server_thread, _server_socket
    if _server_socket is not None:
        try:
            _server_socket.close()
        except Exception:
            pass
        _server_socket = None
    _server_thread = None

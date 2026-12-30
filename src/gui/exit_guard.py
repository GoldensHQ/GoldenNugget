"""Graceful-exit guard: send an exit signal on close and force-kill on timeout.

On close we ask Qt to quit immediately. A watchdog thread waits up to 10
seconds; if the process is still alive after that, it is killed hard so a
hung background thread can never keep the app running after the window is
gone.
"""
import os
import threading
import time


_EXIT_REQUESTED = threading.Event()
_WATCHDOG_STARTED = False
_TIMEOUT_SEC = 10


def start_watchdog(timeout: int = _TIMEOUT_SEC) -> None:
    """Start the watchdog (once). It does nothing until request_exit() is called."""
    global _WATCHDOG_STARTED, _TIMEOUT_SEC
    if _WATCHDOG_STARTED:
        return
    _WATCHDOG_STARTED = True
    _TIMEOUT_SEC = timeout

    def _run() -> None:
        _EXIT_REQUESTED.wait()
        time.sleep(_TIMEOUT_SEC)
        try:
            os._exit(0)
        except SystemExit:
            pass

    threading.Thread(target=_run, daemon=True, name="exit-watchdog").start()


def request_exit(quit_now: bool = True) -> None:
    """Send the exit signal now. Safe to call more than once.

    ``quit_now`` asks Qt to leave its event loop immediately. Pass False when
    a background operation is still winding down and the deferred close will
    call quit() once it is done; the watchdog still arms and kills on timeout.
    """
    if not _EXIT_REQUESTED.is_set():
        _EXIT_REQUESTED.set()

    if quit_now:
        # Ask Qt to leave its event loop immediately.
        try:
            from PySide6.QtWidgets import QApplication

            app = QApplication.instance()
            if app is not None:
                app.quit()
        except Exception:
            pass


def is_exit_requested() -> bool:
    return _EXIT_REQUESTED.is_set()

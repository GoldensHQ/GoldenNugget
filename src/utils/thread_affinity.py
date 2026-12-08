"""Best-effort CPU affinity helpers.

The app splits work across two execution contexts: the Qt/GUI thread (core 0)
and a backend/device thread (core 1). Affinity is only a hint to the OS
scheduler -- it is applied when the platform exposes an API and silently
ignored otherwise (e.g. single-core machines, sandboxed runners, macOS).
"""

import os
import sys


def _core_count() -> int:
    try:
        n = os.cpu_count() or 1
    except Exception:
        n = 1
    return max(1, n)


def _pin_linux(core: int) -> bool:
    try:
        os.sched_setaffinity(0, {core})
        return True
    except (AttributeError, OSError):
        return False


def _pin_windows(core: int) -> bool:
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetCurrentThread()
        mask = 1 << core
        # SetThreadAffinityMask returns the previous mask (0 on failure).
        prev = kernel32.SetThreadAffinityMask(handle, mask)
        return bool(prev)
    except Exception:
        return False


def _pin_macos(core: int) -> bool:
    # macOS has no simple per-thread affinity setter exposed to userland;
    # THREAD_AFFINITY_POLICY requires mach port plumbing. Best-effort only.
    return False


def pin_current_thread(core: int = 0) -> bool:
    """Pin the calling thread to ``core`` (clamped to available cores)."""
    core = max(0, min(core, _core_count() - 1))
    if sys.platform.startswith("linux"):
        return _pin_linux(core)
    if sys.platform == "win32":
        return _pin_windows(core)
    if sys.platform == "darwin":
        return _pin_macos(core)
    return False


def pin_backend_thread() -> bool:
    """Pin a backend/device worker thread to core 1 (or 0 on single-core)."""
    return pin_current_thread(1 if _core_count() > 1 else 0)


def pin_ui_thread() -> bool:
    """Pin the GUI thread to core 0."""
    return pin_current_thread(0)
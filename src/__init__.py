"""GoldenNugget source package.

The ``idevice_bindings`` git submodule lives at ``src/idevice_bindings`` and
keeps its importable package in ``idevice_bindings/`` under that root. Append
the submodule root to ``sys.path`` so it imports as a top-level package,
exactly like the old repository-root symlink did. Appending (not inserting)
keeps the repository root first, so the ``simpleidevice`` delegating package at
the root keeps winning over ``src/simpleidevice``.
"""

import os as _os
import sys as _sys

_BINDINGS_DIR = _os.path.join(
    _os.path.dirname(_os.path.abspath(__file__)), "idevice_bindings")
if _BINDINGS_DIR not in _sys.path:
    _sys.path.append(_BINDINGS_DIR)


def _configure_device_engine() -> None:
    """Point the ctypes loaders at the engine bundled with the frozen app.

    Two independent loaders need the native stack: ``simpleidevice._library``
    (the in-process engine) and ``idevice_bindings._loader`` (device discovery
    and lockdown). ``simpleidevice`` already probes ``sys._MEIPASS/idevice``,
    but ``idevice_bindings`` only searches system directories, so in a bundle
    both are pinned explicitly. On Windows the folder also has to join the DLL
    search path before the first ``ctypes.CDLL``: the engine's DLLs import each
    other by name and the frozen app does not run inside MSYS2.
    """
    meipass = getattr(_sys, "_MEIPASS", None)
    if not meipass:
        return
    engine_dir = _os.path.join(meipass, "idevice")
    if not _os.path.isdir(engine_dir):
        return

    if _sys.platform == "win32" and hasattr(_os, "add_dll_directory"):
        try:
            _os.add_dll_directory(engine_dir)
        except OSError:
            pass

    try:
        names = sorted(_os.listdir(engine_dir))
    except OSError:
        return

    def _pick(prefix: str):
        for name in names:
            lowered = name.lower()
            if not lowered.startswith(prefix):
                continue
            if lowered.endswith((".dylib", ".dll")) or ".so" in lowered:
                return _os.path.join(engine_dir, name)
        return None

    main = _pick("libimobiledevice-1.0")
    plist = _pick("libplist-2.0")
    if main:
        _os.environ.setdefault("SIMPLEIDEVICE_LIBRARY", main)
        _os.environ.setdefault("LIBIMOBILEDEVICE_PATH", main)
    if plist:
        _os.environ.setdefault("SIMPLEIDEVICE_PLIST_LIBRARY", plist)
        _os.environ.setdefault("LIBPLIST_PATH", plist)


_configure_device_engine()

"""GoldenNugget source package.

Appends nothing extra: ``simpleidevice`` is imported as a top-level package
from ``src/simpleidevice/python`` (see the device manager's path setup).
"""

import os as _os
import sys as _sys


def _configure_device_engine() -> None:
    """Point the ctypes loaders at the engine bundled with the frozen app.

    ``simpleidevice`` probes ``sys._MEIPASS/idevice`` on its own, but is
    pinned explicitly here too so the frozen bundle's engine wins. On Windows
    the folder also has to join the DLL search path before the first
    ``ctypes.CDLL``: the engine's DLLs import each other by name and the
    frozen app does not run inside MSYS2.
    """
    meipass = getattr(_sys, "_MEIPASS", None)
    if meipass:
        engine_dir = _os.path.join(meipass, "idevice")
    else:
        # Dev checkout: the prebuilt engine ships at <project root>/idevice.
        engine_dir = _os.path.join(
            _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "idevice"
        )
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
    if plist:
        _os.environ.setdefault("SIMPLEIDEVICE_PLIST_LIBRARY", plist)


_configure_device_engine()

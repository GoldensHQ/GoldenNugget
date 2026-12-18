"""GoldenNugget source package.

Appends nothing extra: ``simpleidevice`` is imported as a top-level package
from ``src/simpleidevice/python`` (see the device manager's path setup).
"""

import os as _os
import sys as _sys

# Keeps the preloaded bundled libplist loaded for the life of the process.
_PRELOADED_PLIST = None


def _configure_device_engine() -> None:
    """Point the ctypes loaders at the engine bundled with the frozen app.

    ``simpleidevice`` probes ``sys._MEIPASS/idevice`` on its own, but is
    pinned explicitly here too so the frozen bundle's engine wins. On Windows
    the folder also has to join the DLL search path before the first
    ``ctypes.CDLL``: the engine's DLLs import each other by name and the
    frozen app does not run inside MSYS2.
    """
    global _PRELOADED_PLIST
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

    def _pick(prefix: str, prefer_versioned: bool = False):
        matches = []
        for name in names:
            lowered = name.lower()
            if not lowered.startswith(prefix):
                continue
            if lowered.endswith((".dylib", ".dll")) or ".so" in lowered:
                matches.append(name)
        if prefer_versioned:
            # The engine's DT_NEEDED names libplist-2.0.so.4 (the SONAME). Load
            # that exact file, not the unversioned copy, or glibc maps two
            # copies of libplist and hands plist pointers across them.
            versioned = [name for name in matches if ".so." in name.lower()]
            if versioned:
                matches = versioned
        if not matches:
            return None
        return _os.path.join(engine_dir, matches[0])

    main = _pick("libimobiledevice-1.0")
    plist = _pick("libplist-2.0", prefer_versioned=True)
    if main:
        _os.environ.setdefault("SIMPLEIDEVICE_LIBRARY", main)
    if plist:
        _os.environ.setdefault("SIMPLEIDEVICE_PLIST_LIBRARY", plist)

    # Load the bundled libplist BEFORE the engine. Its SONAME is the name
    # libimobiledevice links against, so the dynamic loader reuses this already
    # mapped copy even when the engine's RUNPATH cannot reach the bundle.
    # Without this, the engine can bind to the system libplist while Python's
    # plist conversion uses the bundled one: two allocators/layouts, and a plist
    # pointer handed from one to the other corrupts memory (SIGBUS in backup2).
    plist_path = _os.environ.get("SIMPLEIDEVICE_PLIST_LIBRARY")
    if (_sys.platform.startswith("linux") and plist_path
            and _os.path.isfile(plist_path)):
        try:
            import ctypes
            _PRELOADED_PLIST = ctypes.CDLL(
                plist_path, mode=getattr(ctypes, "RTLD_GLOBAL", 0)
            )
        except OSError:
            _PRELOADED_PLIST = None


_configure_device_engine()

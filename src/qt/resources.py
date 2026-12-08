"""Register the compiled Qt resource bundle.

The artwork used to ship as a generated ``resources_rc.py``: 28 MB of Python
byte literals (609k lines) that the interpreter compiled and parsed on every
launch, costing ~0.14 s and keeping a large ``bytes`` object alive. It is a
binary ``.rcc`` now and :func:`ensure_resources` maps it through
``QResource.registerResource``, so startup only pays for opening the file.

``resources_rc.py`` is still honoured when the binary is absent, so an old
checkout (or a build whose PySide6 ships no ``rcc`` tool) keeps working.
"""
from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QResource

log = logging.getLogger("GoldenNugget.resources")

_registered = False


def ensure_resources() -> bool:
    """Register the bundled Qt resources once. Returns True when available."""
    global _registered
    if _registered:
        return True
    rcc = Path(__file__).resolve().with_name("resources.rcc")
    if rcc.is_file() and QResource.registerResource(str(rcc)):
        _registered = True
        return True
    # Legacy fallback: a generated resources_rc.py registers on import. The
    # compatibility shim in this tree calls back into here, so verify that
    # something was actually registered instead of trusting the import.
    try:
        from . import resources_rc  # noqa: F401  (side-effect: registers :/ resources)
    except Exception:
        if rcc.is_file():
            log.warning("Could not register Qt resources from %s", rcc)
        return False
    if not QResource(":/icon").isValid():
        return False
    _registered = True
    return True

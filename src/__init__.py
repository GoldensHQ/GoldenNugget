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

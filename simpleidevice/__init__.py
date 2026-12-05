"""Delegating package.

The real ``simpleidevice`` implementation lives in the ``simpleidevice`` git
submodule at ``src/simpleidevice`` (its Python package is under ``python/``).
This thin wrapper exposes it as a top-level ``simpleidevice`` package without
requiring a symlink or extra ``sys.path`` entries, so imports keep working in
both the GUI and the headless/Qt-free regression harnesses.
"""

import os
import sys

_self_name = __name__
_self_module = sys.modules.pop(_self_name, None)

_python_dir = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "src", "simpleidevice", "python")
)
if _python_dir not in sys.path:
    sys.path.insert(0, _python_dir)

import simpleidevice as _real  # noqa: E402  (loads the real package)

sys.modules[_self_name] = _real

# Re-bind module-level attributes so ``from simpleidevice import X`` and
# attribute access on this (now-orphaned) module object also resolve.
for _attr in dir(_real):
    globals()[_attr] = getattr(_real, _attr)
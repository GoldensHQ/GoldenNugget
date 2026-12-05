"""Single entry point for opening lockdown connections.

Every device conversation should use ``lockdown_session`` so connections are
always closed safely (a rebooted device makes ``close()`` raise, which must
never mask the real result).

This now delegates to ``idevice_bindings.compat.golden_nugget`` so the
underlying engine can be switched between pymobiledevice3 (default, GoldenNugget's
current engine) and libimobiledevice via the ``IDEVICE_BINDINGS_BACKEND`` env var,
without changing call sites.
"""
from contextlib import asynccontextmanager
from typing import Optional

# Make the standalone bindings importable when running from the worktree root.
try:
    import idevice_bindings  # noqa: F401
except ImportError:  # pragma: no cover - src/__init__ normally handles this
    import os
    import sys
    _here = os.path.dirname(os.path.abspath(__file__))
    # the bindings submodule lives next to this package's parent: src/
    _bindings_root = os.path.abspath(os.path.join(_here, "..", "idevice_bindings"))
    if _bindings_root not in sys.path:
        sys.path.append(_bindings_root)
    import idevice_bindings  # noqa: F401

from idevice_bindings.compat.golden_nugget import (
    lockdown_session as _compat_lockdown_session,
)


@asynccontextmanager
async def lockdown_session(serial: Optional[str] = None, *,
                           autopair: bool = True,
                           pair_timeout: Optional[float] = 120.0,
                           connection_type: Optional[str] = None,
                           usbmux_address: Optional[str] = None):
    """Open a lockdown connection to the device and close it safely on exit.

    Delegates to ``idevice_bindings.compat.golden_nugget.lockdown_session``.
    """
    async with _compat_lockdown_session(
            serial=serial, autopair=autopair, pair_timeout=pair_timeout,
            connection_type=connection_type, usbmux_address=usbmux_address) as ld:
        yield ld
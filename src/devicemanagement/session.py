"""Single entry point for opening lockdown connections.

All device conversations go through ``lockdown_session`` so connections are
always closed safely (a rebooted device makes ``close()`` raise, which must
never mask the real result).

The async adapter and session live in ``simpleidevice.lockdown`` now; this
module only re-exports them so existing imports keep working.
"""

from simpleidevice.lockdown import LockdownAdapter, lockdown_session

__all__ = ["lockdown_session", "LockdownAdapter"]

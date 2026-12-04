"""Idempotent compatibility adapters for the pinned mobilebackup2 protocol.

The native ``simpleidevice`` engine (``sid_backup2_run``) owns the transfer
logic now, so the pymobiledevice3 ``DeviceLink`` hooks this module used to
install are gone: the C engine already answers a missing ``DLContentsOfDirectory``
target with an empty listing and bounds its own protocol reads.

What survives is the silence budget: the native engine blocks on a device that
stops answering, so an apply must still be able to abandon it.
"""

import os

from simpleidevice.exceptions import NotEnoughDiskSpaceError, SimpleIDeviceError

# How long the device may stay completely silent in the middle of a transfer
# before the backup is abandoned. A healthy engine answers within seconds; a
# silent device leaves it blocked, which is exactly how an apply used to hang.
DEFAULT_RECV_TIMEOUT_SECS = 900.0
RECV_TIMEOUT_ENV = "GOLDENNUGGET_BACKUP_STALL_SECS"


def recv_timeout_secs() -> float:
    """Silence budget for one transfer, overridable for slow setups."""
    try:
        value = float(os.environ.get(RECV_TIMEOUT_ENV, DEFAULT_RECV_TIMEOUT_SECS))
    except ValueError:
        return DEFAULT_RECV_TIMEOUT_SECS
    return value if value > 0 else DEFAULT_RECV_TIMEOUT_SECS


class DeviceLinkStalled(SimpleIDeviceError):
    """The device stopped sending data mid-transfer.

    Raised instead of blocking forever on a read that will never complete.
    Deliberately worded without the connection-error keywords
    (``connection``/``terminated``/``incomplete``) so ``is_connection_error``
    does not mistake a dead transfer for a transient link flap and silently
    replay the whole backup.
    """


def install_recv_timeout(timeout_secs: float = None) -> None:
    """No-op: the native engine carries its own silence budget."""
    return None


def install_verbose(disk_space_message) -> None:
    """No-op: the native engine reports free space and answers purge requests."""
    return None


def install_contents() -> None:
    """No-op: the native engine answers missing directories with an empty listing."""
    return None

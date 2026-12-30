"""Shared error classification for device backup/restore operations."""
import plistlib
import re

try:
    import simpleidevice.exceptions as pm3_exc
except ImportError:
    # The engine can be missing entirely (a partial bundle, a CLI-only
    # install). This module sits on the startup path through
    # src.exceptions.crash_handler, so a hard failure here would kill the
    # app before it could report anything: classify without it instead.
    pm3_exc = None  # type: ignore[assignment]


class _MissingEngineError(Exception):
    """Never raised: stands in for engine errors that cannot exist without it."""


if pm3_exc is None:
    class _EngineErrorsStub:
        ConnectionTerminatedError = _MissingEngineError
        MuxException = _MissingEngineError
        DeviceNotFoundError = _MissingEngineError
        ConnectionFailedError = _MissingEngineError
        IncorrectModeError = _MissingEngineError

    pm3_exc = _EngineErrorsStub()  # type: ignore[assignment]


def is_find_my_error(exc: BaseException | None) -> bool:
    """Recognize explicit Find My restore errors, including wrapped causes."""
    if not isinstance(exc, BaseException):
        return False
    pending = [exc]
    inspected = set()
    while pending:
        current = pending.pop()
        if not isinstance(current, BaseException) or id(current) in inspected:
            continue
        inspected.add(id(current))
        if "find my" in str(current).casefold():
            return True
        pending.extend(cause for cause in
                       (current.__cause__, current.__context__)
                       if isinstance(cause, BaseException))
        pending.extend(arg for arg in current.args
                       if isinstance(arg, BaseException))
    return False


def is_icloud_restore_in_progress(exc: BaseException | None) -> bool:
    if not isinstance(exc, BaseException):
        return False
    pending = [exc]
    seen = set()
    while pending:
        current = pending.pop()
        if not isinstance(current, BaseException) or id(current) in seen:
            continue
        seen.add(id(current))
        text = str(current).casefold()
        if re.search(r'mberrordomain/25(?:\D|$)', text) or (
                'icloud restore' in text and 'in progress' in text):
            return True
        pending.extend(error for error in (current.__cause__, current.__context__, *current.args)
                       if isinstance(error, BaseException))
    return False


def is_backup_not_ready_error(exc: BaseException | None) -> bool:
    """True when the device cannot report its iCloud Restore state yet.

    mobilebackup2 answers MBErrorDomain/1 ("Failed to determine iCloud Restore
    state") while the phone is still settling after a boot, unlock or restore.
    Nothing has been transferred at that point, so a fresh attempt is safe.
    """
    if not isinstance(exc, BaseException):
        return False
    pending = [exc]
    seen = set()
    while pending:
        current = pending.pop()
        if not isinstance(current, BaseException) or id(current) in seen:
            continue
        seen.add(id(current))
        text = str(current).casefold()
        if "failed to determine icloud restore state" in text:
            return True
        pending.extend(error for error in (current.__cause__, current.__context__, *current.args)
                       if isinstance(error, BaseException))
    return False


def is_device_locked_error(exc: BaseException | None) -> bool:
    """Check if an exception indicates the device is locked (ErrorCode 208)."""
    if not isinstance(exc, BaseException):
        return False
    if is_device_lock_required_error(exc):
        return True
    msg = str(exc)
    return bool(re.search(
        r"\bdevice\s+(?:is\s+)?locked\b|\bMBErrorDomain\s*/\s*208\b|"
        r"\bErrorCode\b[\"']?\s*(?:[:=]\s*|>\s*|\s+)208\b",
        msg, re.IGNORECASE))


#: libimobiledevice messages a rebooting / not-yet-ready device answers with.
#: usbmuxd keeps listing the USB endpoint while lockdownd is still coming up,
#: so the handshake fails with "invalid host id" and friends until it is.
_NOT_READY_TEXT = ("invalid host id", "no device found", "could not connect",
                   "connection refused", "not paired")


def _is_not_ready_device_error(exc: BaseException) -> bool:
    """True for the native backend's "device is still booting" handshake errors."""
    text = str(exc).casefold()
    return any(phrase in text for phrase in _NOT_READY_TEXT)


def is_connection_error(exc: BaseException | None) -> bool:
    """Check if an exception is a transient connection failure worth retrying.

    ``exc`` may be ``None``: informational alerts (no attached exception) are
    delivered through the same GUI path as real connection failures.
    """
    if not isinstance(exc, BaseException):
        return False
    from src.exceptions.nugget_exception import (
        BackupStalledError,
        PosterBoardBackupEncryptionError,
    )
    if (isinstance(exc, (PosterBoardBackupEncryptionError, BackupStalledError))
            or is_icloud_restore_in_progress(exc)):
        return False
    msg = str(exc).lower()
    return isinstance(exc, (
        pm3_exc.ConnectionTerminatedError,
        pm3_exc.MuxException,
        pm3_exc.DeviceNotFoundError,
        pm3_exc.ConnectionFailedError,
        ConnectionError,
        OSError,
        TimeoutError,  # builtin since 3.11; asyncio.TimeoutError is an alias
    )) or "connection" in msg or "incomplete" in msg or "terminated" in msg \
        or _is_not_ready_device_error(exc)


def is_device_lock_required_error(exc: BaseException | None) -> bool:
    """True when lockdown refused to start a service because the device is locked.

    Distinct from :func:`is_device_locked_error`, which sniffs the
    mobilebackup2 "ErrorCode 208" text. A *paired* lockdown session can be
    established while the device still sits at the lock screen, so
    ``StartService`` answers ``PasswordProtected`` even though nothing is
    actually wrong: the device just has to be unlocked. That makes it a
    wait-and-retry condition, not a failure.
    """
    if not isinstance(exc, BaseException):
        return False
    # The backend may not expose every pymobiledevice3 class name; resolve
    # them defensively so error classification can never mask the real error
    # with an AttributeError.
    lock_errors = tuple(
        cls for cls in (getattr(pm3_exc, name, None)
                        for name in ("PasswordRequiredError",
                                     "PasscodeRequiredError"))
        if isinstance(cls, type)
    )
    if lock_errors and isinstance(exc, lock_errors):
        return True
    msg = str(exc)
    return "PasswordProtected" in msg or "PasscodeRequired" in msg


#: The device's verdict when a payload it received does not hash to the digest
#: recorded in the backup manifest. Mobilebackup2 words it as
#: "Digest didn't match for some files" under error 205.
_DIGEST_MISMATCH_TEXT = (
    "digest didn't match",
    "digest mismatch",
    "digest does not match",
)


def is_digest_mismatch_error(exc: BaseException | None) -> bool:
    """True when the device rejected restored files because a digest mismatched.

    ``MBErrorDomain/205`` alone is NOT enough: the same code covers a manifest
    row whose payload is missing, which a retry cannot fix. Only the explicit
    digest verdict counts, and it is looked for in chained causes too because
    the engine wraps the device's message before it reaches the retry boundary.
    """
    if not isinstance(exc, BaseException):
        return False
    pending = [exc]
    seen = set()
    while pending:
        current = pending.pop()
        if not isinstance(current, BaseException) or id(current) in seen:
            continue
        seen.add(id(current))
        text = str(current).casefold()
        if any(marker in text for marker in _DIGEST_MISMATCH_TEXT):
            return True
        pending.extend(error for error in (current.__cause__, current.__context__, *current.args)
                       if isinstance(error, BaseException))
    return False


def is_transient_restore_error(error: BaseException | None) -> bool:
    """True for Phase 3 errors that mean 'device still booting, try again'."""
    if not isinstance(error, BaseException):
        return False
    if is_find_my_error(error) or is_icloud_restore_in_progress(error):
        return False
    if is_backup_not_ready_error(error):
        return True
    name = type(error).__name__
    msg = str(error)
    # ssl.SSLError subclasses OSError, so this covers SSL drops too.
    if isinstance(error, (pm3_exc.ConnectionTerminatedError, OSError)):
        return True
    if "InvalidService" in name:
        return True
    if "NotEnoughDiskSpace" in str(error):
        return True  # device-side purge request — retry after cleanup
    # MBErrorDomain/1: SpringBoard not ready for a restore yet.
    if "SpringBoard" in msg and "ready for a restore" in msg:
        return True
    # A malformed plist over the restore channel. On a freshly-rebooted iOS 27
    # device this is almost always the mobilebackup2 tunnel being torn down or
    # truncated mid-handshake, not a broken backup — retrying on a fresh
    # service reconnects and completes the restore. Aborting on the first
    # occurrence strands the user right after Phase 2 wiped the device (the
    # exact data-loss route seen with "InvalidFileException in Phase 3").
    if isinstance(error, plistlib.InvalidFileException):
        return True
    if "parse_plist invalid data" in msg:
        return True
    return "start" in msg.lower() and "service" in msg.lower()


def is_restore_mode_error(exc: BaseException) -> bool:
    return isinstance(exc, pm3_exc.IncorrectModeError) and "com.apple.mobile.restored" in str(exc)

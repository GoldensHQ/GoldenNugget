"""Shared error classification for device backup/restore operations.

The classifiers live in ``simpleidevice.device_errors`` now. This module keeps
GoldenNugget's names and its app-specific exception exclusions, and degrades
to "not classified" when the engine package is missing (the startup path
imports this module, so a hard failure here would kill the app before it
could report anything).
"""
try:
    from simpleidevice import device_errors as _sid_errors
except Exception:  # engine missing entirely (partial bundle / CLI install)
    _sid_errors = None  # type: ignore[assignment]


def _no(_exc):
    return False


if _sid_errors is None:
    is_find_my_error = _no
    is_icloud_restore_in_progress = _no
    is_backup_not_ready_error = _no
    is_device_locked_error = _no
    is_device_lock_required_error = _no
    is_connection_error = _no
    is_digest_mismatch_error = _no
    is_transient_restore_error = _no
    is_restore_mode_error = _no
else:
    is_find_my_error = _sid_errors.is_find_my_error
    is_icloud_restore_in_progress = _sid_errors.is_icloud_restore_in_progress
    is_backup_not_ready_error = _sid_errors.is_backup_not_ready_error
    is_device_locked_error = _sid_errors.is_device_locked_error
    is_device_lock_required_error = _sid_errors.is_device_lock_required_error
    is_digest_mismatch_error = _sid_errors.is_digest_mismatch_error
    is_transient_restore_error = _sid_errors.is_transient_restore_error
    is_restore_mode_error = _sid_errors.is_restore_mode_error

    def is_connection_error(exc):
        """Transient connection failure worth retrying.

        GoldenNugget's own refusal exceptions are never connection errors,
        so exclude them before asking simpleidevice.
        """
        from src.exceptions.nugget_exception import (
            BackupStalledError,
            PosterBoardBackupEncryptionError,
        )
        if isinstance(exc, (PosterBoardBackupEncryptionError, BackupStalledError)):
            return False
        return _sid_errors.is_connection_error(exc)

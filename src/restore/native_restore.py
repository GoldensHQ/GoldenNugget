"""Phase 3 restore through the simpleidevice native engine.

This is the supported replacement for ``pymobiledevice3``'s DeviceLink restore.
The engine is the same mobilebackup2 implementation that ``idevicebackup2``
drives, but it runs in-process through ``sid_backup2_run()``: no subprocess,
no stdout scraping, no Python-side protocol handling.  Progress and log lines
travel through the library's callbacks; library users can also cancel through
the service's ``cancel()`` and a ``threading.Event``.

Why it exists: the pymobiledevice3 DeviceLink restore stalls part-way through
the transfer (the progress bar freezes around 83%) and never reaches
``DLMessageProcessMessage``.  The C engine keeps the same protocol but drives
every step itself, so the restore completes or reports the device's own error
description.

The restore is blocking C code, so it runs on a worker thread; callbacks are
marshalled back onto the event loop with ``call_soon_threadsafe`` so GUI code
keeps its normal thread affinity.
"""

from __future__ import annotations

import asyncio
import os
import threading
from typing import Callable, Optional

from src.exceptions.nugget_exception import NuggetException

from .protective import log_info

#: Set to 0/false/off to fall back to the pymobiledevice3 restore path.
ENABLE_ENV = "GOLDENNUGGET_NATIVE_RESTORE"

#: Emitted once per run so a log always proves which engine restored the data.
ENGINE_TAG = "simpleidevice::sid_backup2_run"

_status_lock = threading.Lock()
_status: Optional[tuple[bool, str]] = None


class NativeRestoreError(NuggetException):
    """A native-engine restore failure that is not a connection problem."""


class NativeConnectionError(NativeRestoreError, ConnectionError):
    """The native engine lost or could not open the device connection.

    Subclasses the builtin ``ConnectionError`` so the existing Phase 3 retry
    and merged-mode fallback treat it exactly like the pymobiledevice3
    connection exceptions.
    """


class NativeRestoreUnavailable(RuntimeError):
    """``simpleidevice`` (or its ``sid_backup2_run`` symbol) is not usable."""


def disabled() -> bool:
    """True when the user asked for the pymobiledevice3 restore path."""
    value = os.environ.get(ENABLE_ENV, "1").strip().lower()
    return value in {"0", "false", "no", "off"}


def engine_status(refresh: bool = False) -> tuple[bool, str]:
    """Returns ``(usable, detail)`` without raising.

    ``detail`` is the loaded library path on success, otherwise a one-line
    reason.  The result is cached: importing and binding ctypes prototypes once
    is enough for the life of the process.
    """
    global _status
    with _status_lock:
        if _status is not None and not refresh:
            return _status
        try:
            from simpleidevice._api import lib
            from simpleidevice._library import library_path

            # Binding every prototype is what proves the library is this fork
            # and not a stock libimobiledevice: a missing sid_* symbol raises.
            lib().sid_backup2_run
            _status = (True, library_path())
        except Exception as error:  # ImportError, OSError, AttributeError
            _status = (False, f"{type(error).__name__}: {error}")
        return _status


def describe() -> str:
    """Human-readable backend line for logs and dialogs."""
    usable, detail = engine_status()
    if usable:
        return f"simpleidevice native engine ({ENGINE_TAG}) — {detail}"
    return f"simpleidevice native engine unavailable — {detail}"


def _translate(error: BaseException) -> Exception:
    """Maps a ``simpleidevice`` error onto the classes Phase 3 classifies."""
    from simpleidevice import errors as sid_errors

    text = str(error) or type(error).__name__
    code = getattr(error, "code", None)

    if code in (sid_errors.SID_E_CONNECTION, sid_errors.SID_E_TIMEOUT):
        return NativeConnectionError(text)

    lowered = text.casefold()
    if code == sid_errors.SID_E_NOT_FOUND and ("device" in lowered or "usbmux" in lowered):
        return NativeConnectionError(text)
    # The mobilebackup2 loop leaves result_code at its -1 sentinel when it ends
    # without a device verdict, so "device error code 1" means the transport
    # died mid-restore (USB drop, reboot, backupd crash) rather than the device
    # rejecting the backup. An ErrorCode 1 sent by the device itself (SpringBoard
    # not ready for a restore) is the same wait-and-retry situation.
    if code == sid_errors.SID_E_IO and "restore failed (device error code 1)" in lowered:
        return NativeConnectionError(text)
    if code == sid_errors.SID_E_DEVICE_LOCKED or "password protected" in lowered:
        # The caller catches pymobiledevice3's PasswordRequiredError to offer
        # the "unlock and resume" prompt; keep that contract.
        from simpleidevice.exceptions import PasswordRequiredError

        return PasswordRequiredError(text)

    if code == sid_errors.SID_E_CANCELLED:
        from src.restore.find_my_wait import ApplyCancelledError

        return ApplyCancelledError(text)

    service_unavailable = (
        "could not start" in lowered
        or ("start" in lowered and "service" in lowered)
    )
    if service_unavailable:
        from simpleidevice.exceptions import InvalidServiceError

        # Phase 3 treats InvalidServiceError as "mobilebackup2 is not up yet".
        # The identifier is the only one this path can start; the version is
        # already in ``text`` when the device supplied it.
        try:
            return InvalidServiceError(text, "com.apple.mobilebackup2", "")
        except TypeError:  # older pymobiledevice3 signatures
            return InvalidServiceError(text)

    return NativeRestoreError(text)


def _run_blocking(
    backup_root: str,
    udid: str,
    *,
    reboot: bool,
    copy: bool,
    skip_apps: bool,
    password: str,
    progress_cb: Optional[Callable[[float], None]],
    log_cb: Optional[Callable[[str], None]],
) -> None:
    """Performs the restore; called on a worker thread by :func:`restore`."""
    from simpleidevice import errors as sid_errors
    from simpleidevice.backup2 import Mobilebackup2Service
    from simpleidevice.device import Connection

    # A restore runs over the USB link (the reference CLI used idevicebackup2's
    # default USB lookup as well); a Wi-Fi session is not a restore transport.
    def on_progress(percent: float) -> None:
        if progress_cb is not None:
            progress_cb(percent)

    def on_log(message: str) -> None:
        text = message.rstrip()
        if not text:
            return
        if log_cb is not None:
            log_cb(text)

    try:
        # Inside the try: a rebooting device makes the constructor itself fail
        # with a device-not-found error, which must be translated (and thus
        # retried) like any other connection loss.
        service = Mobilebackup2Service(udid=udid, connection=int(Connection.USB))
        service.restore_sync(
            backup_root,
            system=True,
            no_reboot=not reboot,
            copy=copy,
            skip_apps=skip_apps,
            password=password or None,
            progress=on_progress,
            log=on_log,
        )
    except sid_errors.SimpleIDeviceError as error:
        raise _translate(error) from error


async def restore(
    backup_root: str,
    udid: str,
    *,
    reboot: bool = False,
    copy: bool = True,
    skip_apps: bool = True,
    password: str = "",
    progress_callback: Optional[Callable[[float], None]] = None,
    on_line: Optional[Callable[[str], None]] = None,
) -> None:
    """Restores ``backup_root/<udid>`` onto the device.

    ``backup_root`` is the parent directory of the per-device backup folder,
    matching both ``idevicebackup2 restore`` and pymobiledevice3.  The call
    returns only when the device acknowledged the restore.
    """
    usable, detail = engine_status()
    if not usable:
        raise NativeRestoreUnavailable(detail)

    loop = asyncio.get_running_loop()
    last_percent = [-1.0]

    def progress_from_thread(percent: float) -> None:
        # The engine emits in bursts; one event per whole percent is plenty
        # and keeps the loop from drowning in callbacks.
        if percent - last_percent[0] < 1.0 and percent != 100.0:
            return
        last_percent[0] = percent
        if progress_callback is not None:
            try:
                loop.call_soon_threadsafe(progress_callback, percent)
            except RuntimeError:
                pass

    def line_from_thread(message: str) -> None:
        # Status/error lines are few; forward them so the session log shows
        # the engine's own view of the restore (and the device's error text).
        log_info(f"Phase 3 [native] {message}")
        if on_line is not None:
            try:
                loop.call_soon_threadsafe(on_line, message)
            except RuntimeError:
                pass

    log_info(f"Phase 3: restoring through the {describe()}")

    await asyncio.to_thread(
        _run_blocking,
        backup_root,
        udid,
        reboot=reboot,
        copy=copy,
        skip_apps=skip_apps,
        password=password,
        progress_cb=progress_from_thread,
        log_cb=line_from_thread,
    )

    log_info("Phase 3: native engine reported the restore complete")


__all__ = [
    "ENABLE_ENV",
    "ENGINE_TAG",
    "NativeConnectionError",
    "NativeRestoreError",
    "NativeRestoreUnavailable",
    "describe",
    "disabled",
    "engine_status",
    "restore",
]

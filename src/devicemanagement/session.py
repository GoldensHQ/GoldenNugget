"""Single entry point for opening lockdown connections.

All device conversations go through ``lockdown_session`` so connections are
always closed safely (a rebooted device makes ``close()`` raise, which must
never mask the real result).

This implementation is built on ``simpleidevice`` (the in-process engine). It
exposes the same async ``LockdownClient``-shaped surface GoldenNugget uses,
wrapping the synchronous native ``Device`` so callers can ``await`` service
calls.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from typing import Any, Dict, Optional

try:
    from simpleidevice.lockdown import create_using_usbmux as _create_using_usbmux
except ImportError:
    import os
    import sys
    _root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    _sid = os.path.join(_root, "src", "simpleidevice", "python")
    if _sid not in sys.path:
        sys.path.insert(0, _sid)
    from simpleidevice.lockdown import create_using_usbmux as _create_using_usbmux

from simpleidevice.device import Device as _NativeDevice
from simpleidevice.exceptions import (
    ConnectionTerminatedError,  # noqa: F401 - back-compat re-export
    DeviceNotFoundError,
    MuxException,  # noqa: F401 - back-compat re-export
    OperationNotSupported,
    PairingDialogResponsePendingError,  # noqa: F401 - back-compat re-export
    PasswordRequiredError,  # noqa: F401 - back-compat re-export
    UserDeniedPairingError,  # noqa: F401 - back-compat re-export
)

# Back-compat re-exports for callers that imported these from session.py's
# previous idevice_bindings-backed version.
IDeviceError = None


#: Lockdown keys GoldenNugget reads through ``LockdownClient.all_values``.
_ALL_VALUES_KEYS = (
    "BuildVersion", "CPUArchitecture", "DeviceClass", "DeviceName",
    "HardwareModel", "HardwarePlatform", "ModelNumber", "ProductName",
    "ProductType", "ProductVersion", "RegionInfo", "SerialNumber",
    "TimeIntervalSince1970", "UniqueDeviceID", "WiFiAddress",
)


class LockdownAdapter:
    """Async-shaped wrapper around a synchronous ``simpleidevice.Device``.

    Mirrors the ``LockdownClient`` surface GoldenNugget uses: ``get_value``,
    ``set_value``, ``remove_value``, ``query_type``, ``all_values``,
    ``paired``, ``udid``, ``device_name``, ``get_locale``, ``pair``,
    ``unpair`` and ``close``.
    """

    paired = True

    def __init__(self, device: _NativeDevice) -> None:
        self._device = device
        self._values: Optional[Dict[str, Any]] = None

    @property
    def udid(self) -> str:
        return self._device.udid

    @property
    def device_name(self) -> Optional[str]:
        return getattr(self._device, "device_name", None) or self._device.udid

    @property
    def product_version(self) -> Optional[str]:
        try:
            return self.all_values.get("ProductVersion")
        except Exception:
            return None

    @property
    def product_type(self) -> Optional[str]:
        try:
            return self.all_values.get("ProductType")
        except Exception:
            return None

    @property
    def all_values(self) -> Dict[str, Any]:
        if self._values is None:
            values: Dict[str, Any] = {}
            for key in _ALL_VALUES_KEYS:
                try:
                    value = self._device.get_value(None, key)
                except Exception:
                    continue
                if value is not None:
                    values[key] = value
            self._values = values
        return self._values

    async def get_value(self, domain: Optional[str] = None,
                        key: Optional[str] = None) -> Any:
        return await asyncio.to_thread(self._device.get_value, domain, key)

    async def set_value(self, value: Any, domain: Optional[str] = None,
                        key: Optional[str] = None) -> None:
        await asyncio.to_thread(self._device.set_value, value, domain, key)
        self._values = None

    async def remove_value(self, domain: Optional[str] = None,
                           key: Optional[str] = None) -> None:
        await asyncio.to_thread(self._device.remove_value, domain, key)
        self._values = None

    async def query_type(self) -> Optional[str]:
        return await asyncio.to_thread(self._device.query_type)

    async def get_locale(self) -> Optional[str]:
        try:
            domain = await asyncio.to_thread(
                self._device.get_value, "com.apple.international", None)
        except Exception:
            return None
        if isinstance(domain, dict):
            return (domain.get("Locale")
                    or domain.get("AppleLocale")
                    or domain.get("Language"))
        return None

    async def pair(self) -> None:
        await asyncio.to_thread(self._device.pair)

    async def unpair(self) -> None:
        await asyncio.to_thread(self._device.unpair)

    def start_lockdown_service(self, *args, **kwargs):
        raise OperationNotSupported(
            "start_lockdown_service() needs a pymobiledevice3 LockdownClient")

    def start_lockdown_developer_service(self, *args, **kwargs):
        raise OperationNotSupported(
            "start_lockdown_developer_service() needs a pymobiledevice3 LockdownClient")

    def create_service_connection(self, *args, **kwargs):
        raise OperationNotSupported(
            "create_service_connection() needs a pymobiledevice3 LockdownClient")

    async def close(self) -> None:
        try:
            await asyncio.to_thread(self._device.close)
        except Exception:
            pass


@asynccontextmanager
async def lockdown_session(serial: Optional[str] = None, *, 
                           autopair: bool = True,
                           pair_timeout: Optional[float] = 120.0,
                           connection_type: Optional[str] = None,
                           usbmux_address: Optional[str] = None):
    """Open a lockdown connection to the device and close it safely on exit."""
    device: Optional[_NativeDevice] = None
    try:
        device = await _create_using_usbmux(
            serial=serial, autopair=False,
            pair_timeout=pair_timeout if pair_timeout is not None else 120.0,
            connection_type=connection_type, usbmux_address=usbmux_address)
    except Exception:
        # Fall back to manual enumeration if create_using_usbmux failed.
        from simpleidevice.device import list_devices
        entries = await asyncio.to_thread(list_devices)
        for entry in entries:
            if serial is None or entry.udid == serial or entry.serial == serial:
                device = _NativeDevice(serial=entry.udid)
                break
        if device is None:
            raise DeviceNotFoundError(f"no device found for serial {serial!r}")

    if autopair and not getattr(device, "is_paired", lambda: True)():
        try:
            await asyncio.to_thread(device.pair)
        except Exception:
            pass

    adapter = LockdownAdapter(device)
    try:
        yield adapter
    finally:
        await adapter.close()


# Re-export names some callers/tests expect.
__all__ = ["lockdown_session", "LockdownAdapter"]

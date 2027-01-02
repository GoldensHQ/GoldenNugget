"""
status bar magic shit
iOS 27+ reads StatusBarOverrides.archive while iOS 26 reads the classic
statusBarOverrides struct, so both paths have to exist.
"""
from src.utils.file_to_restore import FileToRestore

from ..tweak_classes import Tweak
from .status_setter import ffi, Setter, StatusBarItem
from .statusbar_archive import ARCHIVE_DOMAIN, ARCHIVE_PATH, build_archive


class StatusBarTweak(Tweak):
    def __init__(self):
        super().__init__(key=None)
        self.setter = Setter()
        # the classic struct has no ringer/silent slot, so it's a plain flag
        self.ringer_silence_hidden = False

    def _apply_changes(self, overrides) -> None:
        self.setter.apply_changes(overrides)
        self._change_bus.notify()
        return None

    def apply_ios27_tweak(self, files_to_restore: list) -> None:
        if not self.enabled:
            return
        def get(val, flag):
            return val() if flag() else None
        files_to_restore.append(FileToRestore(
            contents=build_archive(
                get(self.get_carrier_override, self.is_carrier_overridden),
                get(self.get_secondary_carrier_override, self.is_secondary_carrier_overridden),
                get(self.get_primary_service_badge_override, self.is_primary_service_badge_overridden),
                get(self.get_secondary_service_badge_override, self.is_secondary_service_badge_overridden),
                get(self.get_gsm_signal_strength_bars_override, self.is_gsm_signal_strength_bars_overridden),
                get(self.get_secondary_gsm_signal_strength_bars_override, self.is_secondary_gsm_signal_strength_bars_overridden),
                primary_network_type=get(self.get_data_network_type_override, self.is_data_network_type_overridden),
                secondary_network_type=get(self.get_secondary_data_network_type_override, self.is_secondary_data_network_type_overridden),
                time_text=get(self.get_time_override, self.is_time_overridden),
                battery_capacity=get(self.get_battery_capacity_override, self.is_battery_capacity_overridden),
                wifi_bars=get(self.get_wifi_signal_strength_bars_override, self.is_wifi_signal_strength_bars_overridden),
                breadcrumb=get(self.get_crumb_override, self.is_crumb_overridden),
                **self.ios27_hidden_icons()),
            restore_path=ARCHIVE_PATH, domain=ARCHIVE_DOMAIN))

    def is_item_hidden(self, item: StatusBarItem) -> bool:
        return self.is_item_overridden(item) and not self.get_item_override(item)

    def is_ringer_silence_hidden(self) -> bool:
        return bool(getattr(self, "ringer_silence_hidden", False))

    def set_ringer_silence_hidden(self, hidden: bool) -> None:
        self.ringer_silence_hidden = bool(hidden)

    def ios27_hidden_icons(self) -> dict:
        return {
            "hide_ringer_silence": self.is_ringer_silence_hidden(),
            "hide_bluetooth": self.is_item_hidden(StatusBarItem.BluetoothStatusBarItem),
            "hide_alarm": self.is_item_hidden(StatusBarItem.AlarmStatusBarItem),
            "hide_location": self.is_item_hidden(StatusBarItem.LocationStatusBarItem),
            "hide_rotation_lock": self.is_item_hidden(StatusBarItem.RotationLockStatusBarItem),
            "hide_quiet_mode": self.is_item_hidden(StatusBarItem.QuietModeStatusBarItem),
            "hide_vpn": self.is_item_hidden(StatusBarItem.VPNStatusBarItem),
        }

    def apply_classic_tweak(self, files_to_restore: list) -> None:
        if not self.enabled:
            return
        files_to_restore.append(FileToRestore(
            contents=self.setter.get_data(),
            restore_path="/Library/SpringBoard/statusBarOverrides",
            domain="HomeDomain"))

    def _overrides(self):
        return self.setter.get_overrides()

    def _is_flag_overridden(self, flag: str) -> bool:
        return getattr(self._overrides(), flag) == 1

    def _get_str(self, field: str) -> str:
        return ffi.string(getattr(self._overrides().values, field)).decode()

    def _get_int(self, field: str) -> int:
        return getattr(self._overrides().values, field)

    @staticmethod
    def _bytes_fit(text: str, max_bytes: int) -> bytes:
        # fixed byte arrays: slicing by chars can still encode past the field size
        encoded = text.encode("utf-8")
        if len(encoded) <= max_bytes:
            return encoded
        return encoded[:max_bytes].decode("utf-8", errors="ignore").encode("utf-8")

    def _set_flag(self, flag: str, field: str = None, value=None, max_len: int = None) -> None:
        overrides = self._overrides()
        setattr(overrides, flag, 1)
        if field is not None:
            data = value
            if max_len is not None:
                data = self._bytes_fit(value, max_len) if isinstance(value, str) else value[:max_len]
            setattr(overrides.values, field, data.encode() if isinstance(data, str) else data)
        self._apply_changes(overrides)

    def _unset_flag(self, flag: str) -> None:
        overrides = self._overrides()
        setattr(overrides, flag, 0)
        self._apply_changes(overrides)

    def is_carrier_overridden(self) -> bool:
        return self._is_flag_overridden("overrideServiceString")
    def get_carrier_override(self) -> str:
        return self._get_str("serviceString")
    def set_carrier_override(self, text: str) -> None:
        overrides = self._overrides()
        truncated = self._bytes_fit(text, 100)
        overrides.values.serviceString = truncated
        overrides.values.serviceCrossfadeString = truncated
        self._set_flag("overrideServiceString")
    def unset_carrier_override(self) -> None:
        self._unset_flag("overrideServiceString")

    def is_primary_service_badge_overridden(self) -> bool:
        return self._is_flag_overridden("overridePrimaryServiceBadgeString")
    def get_primary_service_badge_override(self) -> str:
        return self._get_str("primaryServiceBadgeString")
    def set_primary_service_badge(self, text: str) -> None:
        self._set_flag("overridePrimaryServiceBadgeString", "primaryServiceBadgeString", text, max_len=100)
    def unset_primary_service_badge(self) -> None:
        self._unset_flag("overridePrimaryServiceBadgeString")

    def is_data_network_type_overridden(self) -> bool:
        return self._is_flag_overridden("overrideDataNetworkType")
    def get_data_network_type_override(self) -> int:
        return self._get_int("dataNetworkType")
    def set_data_network_type(self, id: int) -> None:
        self._set_flag("overrideDataNetworkType", "dataNetworkType", id)
    def unset_data_network_type(self) -> None:
        self._unset_flag("overrideDataNetworkType")

    def is_gsm_signal_strength_bars_overridden(self) -> bool:
        return self._is_flag_overridden("overrideGSMSignalStrengthBars")
    def get_gsm_signal_strength_bars_override(self) -> int:
        return self._get_int("GSMSignalStrengthBars")
    def _set_cellular_bars(self, item, flag, field, value):
        overrides = self._overrides()
        overrides.overrideItemIsEnabled[item.value] = 1
        overrides.values.itemIsEnabled[item.value] = 1
        self._set_flag(flag, field, value)
    def set_gsm_signal_strength_bars(self, id: int) -> None:
        self._set_cellular_bars(StatusBarItem.CellularSignalStrengthStatusBarItem,
                                "overrideGSMSignalStrengthBars", "GSMSignalStrengthBars", id)
    def unset_gsm_signal_strength_bars(self) -> None:
        overrides = self._overrides()
        overrides.overrideItemIsEnabled[StatusBarItem.CellularSignalStrengthStatusBarItem.value] = 0
        self._unset_flag("overrideGSMSignalStrengthBars")

    def is_secondary_carrier_overridden(self) -> bool:
        return self._is_flag_overridden("overrideSecondaryServiceString")
    def get_secondary_carrier_override(self) -> str:
        return self._get_str("secondaryServiceString")
    def set_secondary_carrier_override(self, text: str) -> None:
        overrides = self._overrides()
        truncated = self._bytes_fit(text, 100)
        overrides.values.secondaryServiceString = truncated
        overrides.values.secondaryServiceCrossfadeString = truncated
        self._set_flag("overrideSecondaryServiceString")
    def unset_secondary_carrier_override(self) -> None:
        self._unset_flag("overrideSecondaryServiceString")

    def is_secondary_service_badge_overridden(self) -> bool:
        return self._is_flag_overridden("overrideSecondaryServiceBadgeString")
    def get_secondary_service_badge_override(self) -> str:
        return self._get_str("secondaryServiceBadgeString")
    def set_secondary_service_badge(self, text: str) -> None:
        self._set_flag("overrideSecondaryServiceBadgeString", "secondaryServiceBadgeString", text, max_len=100)
    def unset_secondary_service_badge(self) -> None:
        self._unset_flag("overrideSecondaryServiceBadgeString")

    def is_secondary_data_network_type_overridden(self) -> bool:
        return self._is_flag_overridden("overrideSecondaryDataNetworkType")
    def get_secondary_data_network_type_override(self) -> int:
        return self._get_int("secondaryDataNetworkType")
    def set_secondary_data_network_type(self, id: int) -> None:
        self._set_flag("overrideSecondaryDataNetworkType", "secondaryDataNetworkType", id)
    def unset_secondary_data_network_type(self) -> None:
        self._unset_flag("overrideSecondaryDataNetworkType")

    def is_secondary_gsm_signal_strength_bars_overridden(self) -> bool:
        return self._is_flag_overridden("overrideSecondaryGSMSignalStrengthBars")
    def get_secondary_gsm_signal_strength_bars_override(self) -> int:
        return self._get_int("secondaryGSMSignalStrengthBars")
    def set_secondary_gsm_signal_strength_bars(self, id: int) -> None:
        self._set_cellular_bars(StatusBarItem.SecondaryCellularSignalStrengthStatusBarItem,
                                "overrideSecondaryGSMSignalStrengthBars",
                                "secondaryGSMSignalStrengthBars", id)
    def unset_secondary_gsm_signal_strength_bars(self) -> None:
        overrides = self._overrides()
        overrides.overrideItemIsEnabled[StatusBarItem.SecondaryCellularSignalStrengthStatusBarItem.value] = 0
        self._unset_flag("overrideSecondaryGSMSignalStrengthBars")

    def is_time_overridden(self) -> bool:
        return self._is_flag_overridden("overrideTimeString")
    def get_time_override(self) -> str:
        return self._get_str("timeString")
    def set_time(self, text: str) -> None:
        self._set_flag("overrideTimeString", "timeString", text, max_len=64)
    def unset_time(self) -> None:
        self._unset_flag("overrideTimeString")

    def is_date_overridden(self) -> bool:
        return self._is_flag_overridden("overrideDateString")
    def get_date_override(self) -> str:
        return self._get_str("dateString")
    def set_date(self, text: str) -> None:
        self._set_flag("overrideDateString", "dateString", text, max_len=256)
    def unset_date(self) -> None:
        self._unset_flag("overrideDateString")

    def is_crumb_overridden(self) -> bool:
        return self._is_flag_overridden("overrideBreadcrumb")
    def get_crumb_override(self) -> str:
        # set_crumb appends " ▶" as the chevron; strip exactly that suffix
        text = self._get_str("breadcrumbTitle")
        suffix = " \u25b6"
        if text.endswith(suffix):
            return text[:-len(suffix)]
        return text if len(text) > 1 else ""
    def set_crumb(self, text: str) -> None:
        overrides = self._overrides()
        overrides.overrideBreadcrumb = 1
        new_crumb = self._bytes_fit(text + " ▶", 256) if text != "" else ""
        overrides.values.breadcrumbTitle = new_crumb.encode() if isinstance(new_crumb, str) else new_crumb
        self._apply_changes(overrides)
    def unset_crumb(self) -> None:
        overrides = self._overrides()
        overrides.overrideBreadcrumb = 0
        overrides.values.breadcrumbTitle = "".encode()
        self._apply_changes(overrides)

    def is_battery_detail_overridden(self) -> bool:
        return self._is_flag_overridden("overrideBatteryDetailString")
    def get_battery_detail_override(self) -> str:
        return self._get_str("batteryDetailString")
    def set_battery_detail(self, text: str) -> None:
        self._set_flag("overrideBatteryDetailString", "batteryDetailString", text, max_len=150)
    def unset_battery_detail(self) -> None:
        self._unset_flag("overrideBatteryDetailString")

    def is_battery_capacity_overridden(self) -> bool:
        return self._is_flag_overridden("overrideBatteryCapacity")
    def get_battery_capacity_override(self) -> int:
        return self._get_int("batteryCapacity")
    def set_battery_capacity(self, id: int) -> None:
        self._set_flag("overrideBatteryCapacity", "batteryCapacity", id)
    def unset_battery_capacity(self) -> None:
        self._unset_flag("overrideBatteryCapacity")

    def is_wifi_signal_strength_bars_overridden(self) -> bool:
        return self._is_flag_overridden("overrideWifiSignalStrengthBars")
    def get_wifi_signal_strength_bars_override(self) -> int:
        return self._get_int("wifiSignalStrengthBars")
    def set_wifi_signal_strength_bars(self, id: int) -> None:
        self._set_flag("overrideWifiSignalStrengthBars", "wifiSignalStrengthBars", id)
    def unset_wifi_signal_strength_bars(self) -> None:
        self._unset_flag("overrideWifiSignalStrengthBars")

    def _show_raw(self, flag, field, shown):
        overrides = self._overrides()
        setattr(overrides, flag, 1 if shown else 0)
        if shown:
            setattr(overrides.values, field, 1)
        self._apply_changes(overrides)
    def is_raw_wifi_signal_shown(self) -> bool:
        return self._is_flag_overridden("overrideDisplayRawWifiSignal")
    def show_raw_wifi_signal(self, shown: bool) -> None:
        self._show_raw("overrideDisplayRawWifiSignal", "displayRawWifiSignal", shown)
    def is_raw_gsm_signal_shown(self) -> bool:
        return self._is_flag_overridden("overrideDisplayRawGSMSignal")
    def show_raw_gsm_signal(self, shown: bool) -> None:
        self._show_raw("overrideDisplayRawGSMSignal", "displayRawGSMSignal", shown)

    def is_item_overridden(self, item: StatusBarItem) -> bool:
        return self._overrides().overrideItemIsEnabled[item.value] == 1
    def get_item_override(self, item: StatusBarItem) -> bool:
        return self._overrides().values.itemIsEnabled[item.value] == 1
    def set_item_override(self, item: StatusBarItem, shown: bool) -> None:
        overrides = self._overrides()
        overrides.overrideItemIsEnabled[item.value] = 1
        overrides.values.itemIsEnabled[item.value] = 1 if shown else 0
        self._apply_changes(overrides)
    def unset_item_override(self, item: StatusBarItem) -> None:
        overrides = self._overrides()
        overrides.overrideItemIsEnabled[item.value] = 0
        self._apply_changes(overrides)

    def is_silly_mode_enabled(self) -> bool:
        return self.setter.silly_mode
    def toggle_silly_mode(self, value: bool) -> None:
        self.setter.silly_mode = value

    def count_overrides(self) -> int:
        # every override* flag set to 1 plus every enabled overrideItemIsEnabled entry
        overrides = self._overrides()
        count = 0
        try:
            for i in range(len(overrides.overrideItemIsEnabled)):
                if overrides.overrideItemIsEnabled[i]:
                    count += 1
        except Exception:
            pass
        for name in dir(overrides):
            if not name.startswith("override") or name == "overrideItemIsEnabled":
                continue
            try:
                val = getattr(overrides, name)
            except Exception:
                continue
            if isinstance(val, int) and val:
                count += 1
        return count

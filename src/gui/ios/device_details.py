"""Compact device metrics beside the selected device preview."""

from PySide6.QtCore import Property, QObject, Signal

from src.devicemanagement.storage_info import format_device_capacity
from src.gui.qml_support import QmlPage


class _DetailsController(QObject):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._storage_text = ""
        self._storage_value = 0
        self._available_text = ""
        self._battery_text = ""
        self._battery_level = -1
        self._charging = False
        self._low_power = False
        self._battery_visible = False

    @Property(str, notify=changed)
    def storageText(self):
        return self._storage_text

    @Property(int, notify=changed)
    def storageValue(self):
        return self._storage_value

    @Property(str, notify=changed)
    def availableText(self):
        return self._available_text

    @Property(str, notify=changed)
    def batteryText(self):
        return self._battery_text

    @Property(int, notify=changed)
    def batteryLevel(self):
        return self._battery_level

    @Property(bool, notify=changed)
    def charging(self):
        return self._charging

    @Property(bool, notify=changed)
    def lowPower(self):
        return self._low_power

    @Property(bool, notify=changed)
    def batteryVisible(self):
        return self._battery_visible

    def update(self, storage_text, storage_value, available_text, battery_text,
               battery_level, charging, low_power):
        self._storage_text = storage_text
        self._storage_value = int(storage_value)
        self._available_text = available_text
        self._battery_text = battery_text
        self._battery_level = int(battery_level)
        self._charging = bool(charging)
        self._low_power = bool(low_power)
        self.changed.emit()


class DeviceDetailsWidget(QmlPage):
    selection_counts_changed = Signal(object, object)

    def __init__(self, window, parent=None):
        self.window = window
        self._controller = _DetailsController()
        super().__init__(
            window.ios_pages.qml_engine(),
            "device_details.qml",
            {"detailsController": self._controller},
            parent=parent,
            clear_color="bg_primary",
        )
        self._retheme()

    def update_info(self):
        tr = self.tr
        manager = self.window.device_manager
        udid = manager.get_current_device_udid()
        storage = getattr(self.window, "_storage_info", None)
        available = ""
        if storage and storage.get("udid") == udid and storage.get("total", 0) > 0:
            capacity = storage.get("capacity") or storage["total"]
            capacity_label = format_device_capacity(storage.get("capacity"))
            if capacity_label:
                storage_text = tr("{0:.0f} GB used · {1}").format(
                    max(0, capacity - storage["free"]) / 1_000_000_000, capacity_label)
            else:
                storage_text = tr("{0:.0f} GB used").format(
                    max(0, capacity - storage["free"]) / 1_000_000_000)
            storage_value = min(100, max(0, round(
                (storage["total"] - storage["free"]) * 100 / storage["total"])))
            available = tr("{0:.1f} GB available").format(
                storage["free"] / 1_000_000_000)
        else:
            loading = (udid in getattr(self.window.ios_home, "_storage_workers", {})
                       if hasattr(self.window, "ios_home") else False)
            storage_text = tr("Reading storage…") if loading else tr("Storage: —")
            storage_value = 0
        battery = getattr(self.window, "_battery_info", None)
        percent = battery.get("percent") if battery and battery.get("udid") == udid else None
        valid = isinstance(percent, (int, float)) and 0 <= percent <= 100
        charging = bool(battery.get("charging")) if valid else False
        low_power = battery.get("low_power") is True if valid else False
        battery_text = tr("Battery") if valid else tr("Battery: —")
        self._controller.update(
            storage_text, storage_value, available, battery_text,
            percent if valid else -1, charging, low_power)

    def showEvent(self, event):
        super().showEvent(event)
        self.update_info()

    def _update_selection_counts(self):
        from src.gui.ios.compat import device_family, is_tweak_compatible
        from src.tweaks.hidden import (
            current_hidden_feature_names,
            current_hidden_tweak_names,
        )
        from src.tweaks.registry import SECTION_FEATURES, SPECS
        from src.tweaks.tweaks import TweakID, tweaks
        manager = self.window.device_manager
        model, version = manager.get_current_device_model(), manager.get_current_device_version()
        hidden, features = current_hidden_tweak_names(), current_hidden_feature_names()
        tweak_count = sum(1 for spec in SPECS if not spec.disabled
                          and spec.id.name not in hidden and SECTION_FEATURES.get(spec.section) not in features
                          and is_tweak_compatible(spec.id, version, device_family(model) == "iphone", model)
                          and spec.id in tweaks and tweaks[spec.id].enabled)
        daemons = tweaks.get(TweakID.Daemons)
        from src.tweaks.daemons_tweak import INTERFACE_KEYS, Daemon
        controls = [daemon for daemon in Daemon if all(key in INTERFACE_KEYS for key in daemon.value)]
        selected = daemons._filter_keys(daemons.value or {}) if daemons and daemons.enabled else {}
        daemon_count = sum(all(selected.get(key) is True for key in daemon.value) for daemon in controls)
        counts = {"tweaks": tweak_count, "daemons": daemon_count}
        totals = {"tweaks": sum(not spec.disabled for spec in SPECS), "daemons": len(controls)}
        self.selection_counts_changed.emit(counts, totals)

    def _retheme(self):
        self.apply_theme()
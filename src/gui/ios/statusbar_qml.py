"""QML-rendered Status Bar page.

Same pattern as the Tweaks and Daemons pages: the rows live in a
:class:`ControlListModel` and are drawn by ``src/gui/qml/control_list.qml``
with recycled delegates. The page keeps every behavior — text/number editors,
iOS 27 gating, the master switch and its first-run signal-bar prompt — in
Python.
"""

from __future__ import annotations

from packaging.version import InvalidVersion, Version
from PySide6.QtCore import QCoreApplication
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QVBoxLayout,
    QWidget,
)

from src.controllers.settings import Settings
from src.devicemanagement.device_capabilities import device_os_name
from src.gui.ios.components import NumberInputDialog, TextInputDialog
from src.gui.theme import ColorThemeManager
from src.tweaks.status_bar.status_setter import StatusBarItem
from src.tweaks.tweaks import TweakID, tweaks

FIRST_ARCHIVE_VERSION = "27.0"
NETWORK_TYPES = {
    0: "—", 4: "3G", 5: "4G", 7: "4G (7)", 8: "LTE", 9: "LTE (9)",
    10: "5G", 11: "5G+", 12: "5G Ultra / UWB", 13: "5G UC",
}

# Icons the iOS 27+ archive can hide (each has its own SystemStatus entry).
ARCHIVE_ICON_ITEMS = frozenset({
    StatusBarItem.QuietModeStatusBarItem,
    StatusBarItem.BluetoothStatusBarItem,
    StatusBarItem.AlarmStatusBarItem,
    StatusBarItem.LocationStatusBarItem,
    StatusBarItem.RotationLockStatusBarItem,
    StatusBarItem.VPNStatusBarItem,
})


def _network_label(value):
    return NETWORK_TYPES.get(value, str(value))


class QmlStatusBarContent(QWidget):
    """The Status Bar rows, drawn by QML."""

    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.window = window
        self.status_manager = tweaks[TweakID.StatusBar]
        self._rows: list = []
        self._built_version = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        top = QVBoxLayout()
        top.setContentsMargins(16, 16, 16, 0)
        top.setSpacing(10)
        top.addWidget(self._make_master_card())
        layout.addLayout(top)

        from src.gui.ios.control_list_view import ControlListView
        from src.gui.ios.control_model import ControlListModel

        self.model = ControlListModel(self)
        self.view = ControlListView(self.model, self)
        layout.addWidget(self.view, 1)

        ColorThemeManager.instance().theme_changed.connect(self._retheme)
        self.rebuild()
        self._retheme()
        self._sync_whole_card_toggle()

    def _sync_whole_card_toggle(self):
        enabled = False
        try:
            enabled = bool(
                self.window.settings.value("tweak_click_anywhere", False, type=bool))
        except Exception:
            enabled = False
        self.view.set_whole_card_toggle(enabled)

    def set_whole_card_toggle(self, enabled: bool) -> None:
        self.view.set_whole_card_toggle(bool(enabled))

    # ---------- building ----------

    def _make_master_card(self) -> QWidget:
        from awesomeui.liquid.controls import LiquidCard, LiquidSwitch

        c = ColorThemeManager.instance().colors
        card = LiquidCard()
        row = QHBoxLayout(card)
        row.setContentsMargins(16, 12, 16, 12)
        row.setSpacing(12)
        text = QVBoxLayout()
        text.setSpacing(4)
        self._master_title = QLabel(self.tr('Enable Status Bar Modifications'))
        self._master_title.setWordWrap(True)
        self._master_detail = QLabel(self.tr(
            'Choose visual overrides below. Nothing changes on your device until you apply.'))
        self._master_detail.setWordWrap(True)
        self._master_title.setStyleSheet(
            f'color:{c.text_primary};font-size:15px;background-color:transparent;')
        self._master_detail.setStyleSheet(
            f'color:{c.text_secondary};font-size:13px;background-color:transparent;')
        text.addWidget(self._master_title)
        text.addWidget(self._master_detail)
        row.addLayout(text, 1)
        self.enabled_switch = LiquidSwitch(self.status_manager.enabled)
        self.enabled_switch.setAccessibleName(self._master_title.text())
        self.enabled_switch.toggled.connect(self._on_enabled_toggled)
        row.addWidget(self.enabled_switch)
        return card

    def _current_version(self) -> str:
        try:
            return self.window.device_manager.get_current_device_version() or ""
        except Exception:
            return ""

    def _is_ios27(self) -> bool:
        version = self._current_version()
        if not version:
            return False
        try:
            return Version(version) >= Version(FIRST_ARCHIVE_VERSION)
        except InvalidVersion:
            return False

    def _text_display(self, value: str, shown: bool) -> str:
        if not shown:
            return QCoreApplication.translate("Nugget", "Default")
        return value if value else QCoreApplication.translate("Nugget", "Hidden")

    def _number_display(self, value, shown: bool, network: bool) -> str:
        if not shown:
            return QCoreApplication.translate("Nugget", "Default")
        return _network_label(value) if network else str(value)

    def _text_row(self, title, get_overridden, get_current, setter, unsetter,
                  survives=False, pattern=None, placeholder=None):
        from src.gui.ios.control_model import CONTROL, ControlRow
        current = get_current() or ""
        overridden = bool(get_overridden())
        return ControlRow(
            CONTROL, title=title,
            checked=overridden, value=self._text_display(current, overridden),
            show_toggle=True, show_edit=True,
            enabled=bool(self.status_manager.enabled), editable=overridden,
            search=title.casefold(), key="status:" + title,
            payload={"kind": "text", "title": title, "survives": survives,
                     "get_overridden": get_overridden, "get_current": get_current,
                     "setter": setter, "unsetter": unsetter,
                     "pattern": pattern, "placeholder": placeholder},
        )

    def _number_row(self, title, get_overridden, get_current, setter, unsetter,
                    min_val, max_val, survives=False, network=False):
        from src.gui.ios.control_model import CONTROL, ControlRow
        current = get_current()
        overridden = bool(get_overridden())
        return ControlRow(
            CONTROL, title=title,
            checked=overridden,
            value=self._number_display(current, overridden, network),
            show_toggle=True, show_edit=True,
            enabled=bool(self.status_manager.enabled), editable=overridden,
            search=title.casefold(), key="status:" + title,
            payload={"kind": "number", "title": title, "survives": survives,
                     "get_overridden": get_overridden, "get_current": get_current,
                     "setter": setter, "unsetter": unsetter,
                     "min": min_val, "max": max_val, "network": network,
                     "current": current},
        )

    def _switch_row(self, title, get_checked, callback, survives=False):
        from src.gui.ios.control_model import CONTROL, ControlRow
        return ControlRow(
            CONTROL, title=title, checked=bool(get_checked()),
            show_toggle=True, enabled=bool(self.status_manager.enabled),
            search=title.casefold(), key="switch:" + title,
            payload={"kind": "switch", "title": title, "survives": survives,
                     "get_checked": get_checked, "callback": callback},
        )

    def _build_rows(self) -> list:
        from src.gui.ios.control_model import HEADER, NOTE, ControlRow
        m = self.status_manager

        def group(title, rows):
            rows = [row for row in rows if row is not None]
            if not rows:
                return []
            return [ControlRow(HEADER, category=title, title=title), *rows]

        rows: list = []

        rows += group(self.tr("Primary SIM"), [
            self._text_row(QCoreApplication.translate("Nugget", "Change Carrier Text"),
                           m.is_carrier_overridden, m.get_carrier_override,
                           m.set_carrier_override, m.unset_carrier_override, True),
            self._text_row(QCoreApplication.translate("Nugget", "Change Service Badge Text"),
                           m.is_primary_service_badge_overridden,
                           m.get_primary_service_badge_override,
                           m.set_primary_service_badge, m.unset_primary_service_badge, True),
            self._number_row(QCoreApplication.translate("Nugget", "Change Signal Strength"),
                             m.is_gsm_signal_strength_bars_overridden,
                             m.get_gsm_signal_strength_bars_override,
                             m.set_gsm_signal_strength_bars, m.unset_gsm_signal_strength_bars,
                             0, 5, True),
            self._number_row(QCoreApplication.translate("Nugget", "Change Data Network Type"),
                             m.is_data_network_type_overridden,
                             m.get_data_network_type_override,
                             m.set_data_network_type, m.unset_data_network_type,
                             0, 30, True, network=True),
        ])

        rows += group(self.tr("Secondary SIM"), [
            self._text_row(QCoreApplication.translate("Nugget", "Secondary Carrier Name"),
                           m.is_secondary_carrier_overridden,
                           m.get_secondary_carrier_override,
                           m.set_secondary_carrier_override,
                           m.unset_secondary_carrier_override, True),
            self._text_row(QCoreApplication.translate("Nugget", "Secondary Service Badge"),
                           m.is_secondary_service_badge_overridden,
                           m.get_secondary_service_badge_override,
                           m.set_secondary_service_badge,
                           m.unset_secondary_service_badge, True),
            self._number_row(QCoreApplication.translate("Nugget", "Secondary Cellular Signal Bars"),
                             m.is_secondary_gsm_signal_strength_bars_overridden,
                             m.get_secondary_gsm_signal_strength_bars_override,
                             m.set_secondary_gsm_signal_strength_bars,
                             m.unset_secondary_gsm_signal_strength_bars, 0, 5, True),
            self._number_row(QCoreApplication.translate("Nugget", "Secondary Data Network Type"),
                             m.is_secondary_data_network_type_overridden,
                             m.get_secondary_data_network_type_override,
                             m.set_secondary_data_network_type,
                             m.unset_secondary_data_network_type, 0, 30, True, network=True),
        ])

        rows += group(self.tr("Text Overrides"), [
            self._text_row(QCoreApplication.translate("Nugget", "Change Status Bar Time Text*"),
                           m.is_time_overridden, m.get_time_override,
                           m.set_time, m.unset_time, True),
            self._text_row(QCoreApplication.translate("Nugget", "Change Status Bar Date Text"),
                           m.is_date_overridden, m.get_date_override,
                           m.set_date, m.unset_date),
            self._text_row(QCoreApplication.translate("Nugget", "Change Breadcrumb Text"),
                           m.is_crumb_overridden, m.get_crumb_override,
                           m.set_crumb, m.unset_crumb, True),
            self._text_row(QCoreApplication.translate("Nugget", "Change Battery Detail Text"),
                           m.is_battery_detail_overridden, m.get_battery_detail_override,
                           m.set_battery_detail, m.unset_battery_detail),
        ])

        rows += group(self.tr("Signal & Battery Levels"), [
            self._number_row(QCoreApplication.translate("Nugget", "Change Wi-Fi Signal Strength"),
                             m.is_wifi_signal_strength_bars_overridden,
                             m.get_wifi_signal_strength_bars_override,
                             m.set_wifi_signal_strength_bars,
                             m.unset_wifi_signal_strength_bars, 0, 5, True),
            self._number_row(QCoreApplication.translate("Nugget", "Change Battery Icon Capacity"),
                             m.is_battery_capacity_overridden,
                             m.get_battery_capacity_override,
                             m.set_battery_capacity, m.unset_battery_capacity, 0, 100, True),
        ])

        rows += group(self.tr("Signal Measurements"), [
            self._switch_row(QCoreApplication.translate("Nugget", "Show Numeric Cellular Strength"),
                             m.is_raw_gsm_signal_shown,
                             lambda checked: m.show_raw_gsm_signal(checked)),
            self._switch_row(QCoreApplication.translate("Nugget", "Show Numeric Wi-Fi Strength"),
                             m.is_raw_wifi_signal_shown,
                             lambda checked: m.show_raw_wifi_signal(checked)),
        ])

        icon_rows = []
        for name, item in [
            (QCoreApplication.translate("Nugget", "Disable Focus Mode icon"), StatusBarItem.QuietModeStatusBarItem),
            (QCoreApplication.translate("Nugget", "Disable Airplane Mode icon"), StatusBarItem.AirplaneModeStatusBarItem),
            (QCoreApplication.translate("Nugget", "Disable Cellular Service icon"), StatusBarItem.CellularServiceStatusBarItem),
            (QCoreApplication.translate("Nugget", "Disable Wi-Fi icon"), StatusBarItem.CellularDataNetworkStatusBarItem),
            (QCoreApplication.translate("Nugget", "Disable Battery icon"), StatusBarItem.MainBatteryStatusBarItem),
            (QCoreApplication.translate("Nugget", "Disable Bluetooth icon"), StatusBarItem.BluetoothStatusBarItem),
            (QCoreApplication.translate("Nugget", "Disable Alarm icon"), StatusBarItem.AlarmStatusBarItem),
            (QCoreApplication.translate("Nugget", "Disable Location icon"), StatusBarItem.LocationStatusBarItem),
            (QCoreApplication.translate("Nugget", "Disable Rotation Lock icon"), StatusBarItem.RotationLockStatusBarItem),
            (QCoreApplication.translate("Nugget", "Disable AirPlay icon"), StatusBarItem.AirPlayStatusBarItem),
            (QCoreApplication.translate("Nugget", "Disable CarPlay icon"), StatusBarItem.CarPlayStatusBarItem),
            (QCoreApplication.translate("Nugget", "Disable VPN icon"), StatusBarItem.VPNStatusBarItem),
            (QCoreApplication.translate("Nugget", "Disable Voice Control icon"), StatusBarItem.VoiceControlStatusBarItem),
            (QCoreApplication.translate("Nugget", "Disable Liquid Detection Warning icon"), StatusBarItem.LiquidDetectionStatusBarItem),
        ]:
            icon_rows.append(self._switch_row(
                name, lambda i=item: (m.is_item_overridden(i)
                                      and m.get_item_override(i) == 0),
                self._item_handler(item), item in ARCHIVE_ICON_ITEMS))
        if self._is_ios27():
            # The silent-bell icon has no slot in the classic struct, so this
            # hide exists on 27+ only (it rides the archive, not the struct).
            icon_rows.append(self._switch_row(
                QCoreApplication.translate("Nugget", "Disable Silent Bell icon"),
                m.is_ringer_silence_hidden,
                lambda checked: m.set_ringer_silence_hidden(checked), True))
        rows += group(self.tr("Icon Visibility"), icon_rows)

        rows += group(self.tr("Additional Options"), [
            self._switch_row(QCoreApplication.translate("Nugget", "Silly Mode"),
                             m.is_silly_mode_enabled,
                             lambda checked: m.toggle_silly_mode(checked)),
        ])

        if self._is_ios27():
            note = QCoreApplication.translate(
                "Nugget",
                "{0} 27 supports carrier names, service badges, cellular bars, "
                "fixed network labels, clock text, battery percentage, Wi-Fi "
                "bars, breadcrumb text, and hiding the Bluetooth, Alarm, "
                "Location, Rotation Lock, Focus, VPN and Silent Bell icons. "
                "Leave a carrier "
                "name blank to hide the label. These are visual overrides, not "
                "connection changes.").format(
                    device_os_name(self.window.device_manager.get_current_device_model()))
            rows.append(ControlRow(NOTE, title=note))
        return rows

    def _item_handler(self, item: StatusBarItem):
        def handler(checked: bool):
            if checked:
                self.status_manager.set_item_override(item, False)
            elif self.status_manager.is_item_overridden(item):
                self.status_manager.unset_item_override(item)
        return handler

    def rebuild(self) -> None:
        self._built_version = self._current_version()
        rows = self._build_rows()
        ios27 = self._is_ios27()
        if ios27:
            filtered = []
            pending = None
            for row in rows:
                if row.kind == 0:
                    pending = row
                    continue
                if row.payload is not None and not row.payload.get("survives"):
                    continue
                if pending is not None:
                    filtered.append(pending)
                    pending = None
                filtered.append(row)
            rows = filtered
        self._rows = rows
        self.model.set_rows(rows)
        self.refresh_from_state()

    def refresh_from_state(self) -> None:
        m = self.status_manager
        for row in self.model.rows():
            payload = row.payload
            if not payload:
                continue
            kind = payload.get("kind")
            if kind == "text":
                current = payload["get_current"]() or ""
                overridden = bool(payload["get_overridden"]())
                row.checked = overridden
                row.value = self._text_display(current, overridden)
                row.editable = overridden
            elif kind == "number":
                current = payload["get_current"]()
                overridden = bool(payload["get_overridden"]())
                payload["current"] = current
                row.checked = overridden
                row.value = self._number_display(current, overridden, payload["network"])
                row.editable = overridden
            elif kind == "switch":
                row.checked = bool(payload["get_checked"]())
            row.enabled = bool(m.enabled)
        self.enabled_switch.blockSignals(True)
        self.enabled_switch.setChecked(m.enabled)
        self.enabled_switch.blockSignals(False)
        self.model.refresh_all()

    # ---------- actions ----------

    def on_row_toggled(self, row, checked: bool) -> None:
        payload = row.payload or {}
        kind = payload.get("kind")
        if kind == "text":
            if checked:
                payload["setter"](payload["get_current"]() or "")
            else:
                payload["unsetter"]()
            current = payload["get_current"]() or ""
            row.checked = checked
            row.value = self._text_display(current, checked)
            row.editable = checked
        elif kind == "number":
            if checked:
                payload["setter"](payload.get("current", 0))
            else:
                payload["unsetter"]()
            current = payload["get_current"]()
            payload["current"] = current
            row.checked = checked
            row.value = self._number_display(current, checked, payload["network"])
            row.editable = checked
        elif kind == "switch":
            payload["callback"](checked)
            row.checked = bool(checked)
        self.model.refresh_row(row)

    def on_row_favorite(self, row) -> None:
        return None

    def on_row_info(self, row) -> None:
        return None

    def on_row_edit(self, row) -> None:
        payload = row.payload or {}
        kind = payload.get("kind")
        if kind not in ("text", "number"):
            return
        if not row.enabled or not row.checked:
            return
        title = payload["title"]
        if kind == "text":
            current = payload["get_current"]() or ""
            dialog = TextInputDialog(title, current, self,
                                     pattern=payload.get("pattern"),
                                     placeholder=payload.get("placeholder"))
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            value = dialog.get_value()
            try:
                payload["setter"](value)
            except ValueError as exc:
                QMessageBox.warning(self, title, str(exc))
                return
            row.checked = True
            row.value = self._text_display(value, True)
        else:
            current = payload.get("current", 0)
            if payload.get("network"):
                values = list(NETWORK_TYPES)
                if current not in values:
                    values.append(current)
                from awesomeui.liquid.choice_editor import ChoiceDialog
                dialog = ChoiceDialog(
                    [(_network_label(value), value, True, None) for value in values],
                    current, self)
                dialog.input.setPlaceholderText(self.tr('Search network labels'))
                if dialog.exec() != QDialog.DialogCode.Accepted:
                    return
                value = dialog.get_value()
            else:
                dialog = NumberInputDialog(
                    title, current, payload["min"], payload["max"], self)
                if dialog.exec() != QDialog.DialogCode.Accepted:
                    return
                value = dialog.get_value()
            payload["setter"](value)
            payload["current"] = value
            row.checked = True
            row.value = self._number_display(value, True, payload.get("network", False))
        row.editable = True
        self.model.refresh_row(row)

    def _on_enabled_toggled(self, checked: bool) -> None:
        settings = Settings("settings")
        if checked and not settings.value("statusbar/signal_choice_done", False, type=bool):
            current = (self.status_manager.get_gsm_signal_strength_bars_override()
                       if self.status_manager.is_gsm_signal_strength_bars_overridden() else 4)
            dialog = NumberInputDialog(
                QCoreApplication.translate("Nugget", "Choose cellular signal bars (0–5)"),
                current, 0, 5, self)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                self.enabled_switch.blockSignals(True)
                self.enabled_switch.setChecked(False)
                self.enabled_switch.blockSignals(False)
                return
            value = dialog.get_value()
            self.status_manager.set_gsm_signal_strength_bars(value)
            settings.setValue("statusbar/signal_choice_done", True)
        self.status_manager.set_enabled(checked)
        self.refresh_from_state()

    def sync_controls_enabled(self) -> None:
        m = self.status_manager
        self.enabled_switch.blockSignals(True)
        self.enabled_switch.setChecked(m.enabled)
        self.enabled_switch.blockSignals(False)
        for row in self.model.rows():
            if row.payload is not None:
                row.enabled = bool(m.enabled)
        self.model.refresh_all()

    # ---------- header / theme ----------

    def nav_categories(self) -> list:
        return [(row.title, lambda name=row.category: self.jump_to_category(name))
                for row in self.model.rows() if row.kind == 0]

    def jump_to_category(self, category: str) -> None:
        for index, row in enumerate(self.model.rows()):
            if row.kind == 0 and row.category == category:
                self.view.jump_to_row(index)
                return

    def _retheme(self) -> None:
        c = ColorThemeManager.instance().colors
        self._master_title.setStyleSheet(
            f'color:{c.text_primary};font-size:15px;background-color:transparent;')
        self._master_detail.setStyleSheet(
            f'color:{c.text_secondary};font-size:13px;background-color:transparent;')
        self.view.apply_theme()

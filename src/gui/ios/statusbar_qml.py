"""QML-rendered Status Bar page.

Same pattern as the Tweaks and Daemons pages: the rows live in a
:class:`ControlListModel` and are drawn by ``src/gui/qml/control_list.qml``
with recycled delegates. The page chrome and the value/choice editors are QML
too (``statusbar_page.qml``, ``statusbar_value_editor.qml``,
``statusbar_choice_dialog.qml``); every behavior — text/number editors, iOS 27
gating, the master switch and its first-run signal-bar prompt — stays in
Python.
"""


from __future__ import annotations

from packaging.version import InvalidVersion, Version
from PySide6.QtCore import (
    Property,
    QCoreApplication,
    QObject,
    QRegularExpression,
    QTimer,
    Signal,
    Slot,
)
from PySide6.QtQuick import QQuickItem

from awesomeui.liquid.controls import PAGE_BOTTOM_INSET
from src.controllers.settings import Settings
from src.devicemanagement.device_capabilities import device_os_name
from src.gui.ios.control_model import ControlIconProvider, ControlListModel
from src.gui.qml_support import QmlPage, QmlWindow, theme_palette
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


def _tr(text: str) -> str:
    return QCoreApplication.translate("Nugget", text)


def _network_label(value):
    return NETWORK_TYPES.get(value, str(value))


def _palette() -> dict:
    """Theme slots for the page chrome plus the shared list."""
    palette = theme_palette()
    palette["badge"] = "#c62828"
    return palette


# ---------- page chrome controller ----------

class _StatusBarController(QObject):
    """QML-facing adapter for the master switch."""

    changed = Signal()

    def __init__(self, content: "QmlStatusBarContent"):
        super().__init__()
        self._content = content

    @Property(bool, notify=changed)
    def masterEnabled(self) -> bool:
        return bool(self._content.status_manager.enabled)

    @Property(str, notify=changed)
    def masterTitle(self) -> str:
        return _tr("Enable Status Bar Modifications")

    @Property(str, notify=changed)
    def masterDetail(self) -> str:
        return _tr("Choose visual overrides below. Nothing changes on your device "
                   "until you apply.")

    @Slot(bool)
    def setMasterEnabled(self, checked: bool) -> None:
        self._content._on_enabled_toggled(bool(checked))


# ---------- value / choice editors ----------

class _ValueEditorController(QObject):
    """Text or integer entry with the range/pattern validation the old
    ``TextInputDialog``/``NumberInputDialog`` widgets applied."""

    changed = Signal()

    def __init__(self, title: str, mode: str, current, *, minimum: int = 0,
                 maximum: int = 0, pattern: str | None = None,
                 placeholder: str = ""):
        super().__init__()
        self._dialog = None
        self._title = title
        self._mode = mode
        self._minimum = int(minimum)
        self._maximum = int(maximum)
        self._pattern = pattern
        self._placeholder = placeholder
        self._text = "" if current is None else str(current)
        self._value = None
        self._validate()

    @Property(str, notify=changed)
    def titleText(self) -> str:
        return self._title

    @Property(str, notify=changed)
    def valueText(self) -> str:
        return self._text

    @Property(str, notify=changed)
    def placeholder(self) -> str:
        return self._placeholder

    @Property(str, notify=changed)
    def hintText(self) -> str:
        if self._mode != "number":
            return ""
        return _tr("Range: {0} – {1}").format(self._minimum, self._maximum)

    @Property(bool, notify=changed)
    def okEnabled(self) -> bool:
        return self._value is not None

    @Property(str, notify=changed)
    def confirmText(self) -> str:
        return _tr("OK")

    @Property(str, notify=changed)
    def cancelText(self) -> str:
        return _tr("Cancel")

    @Slot(str)
    def setValue(self, text: str) -> None:
        self._text = text or ""
        self._validate()
        self.changed.emit()

    def _validate(self) -> None:
        self._value = None
        if self._mode == "text":
            if not self._pattern or QRegularExpression(self._pattern).match(self._text).hasMatch():
                self._value = self._text
            return
        text = self._text.strip()
        if not QRegularExpression(r"^[+-]?\d+$").match(text).hasMatch():
            return
        number = int(text)
        if self._minimum <= number <= self._maximum:
            self._value = number

    def get_value(self):
        return self._value

    @Slot()
    def accept(self) -> None:
        if self._value is not None and self._dialog is not None:
            self._dialog.accept()

    @Slot()
    def cancel(self) -> None:
        if self._dialog is not None:
            self._dialog.reject()


class _ChoiceController(QObject):
    """Searchable single-choice list (the old awesomeUI ``ChoiceDialog``)."""

    changed = Signal()

    def __init__(self, title: str, options, current, placeholder: str):
        super().__init__()
        self._dialog = None
        self._title = title
        self._options = [(label, value) for label, value in options]
        self._query = ""
        self._selected = current
        self._placeholder = placeholder

    @Property(str, notify=changed)
    def titleText(self) -> str:
        return self._title

    @Property(str, notify=changed)
    def placeholder(self) -> str:
        return self._placeholder

    @Property("QVariantList", notify=changed)
    def rows(self) -> list:
        query = self._query.casefold().strip()
        rows = []
        for label, value in self._options:
            if query and query not in label.casefold():
                continue
            rows.append({"label": label, "value": value,
                         "selected": value == self._selected})
        return rows

    @Property(str, notify=changed)
    def confirmText(self) -> str:
        return _tr("Choose")

    @Property(str, notify=changed)
    def cancelText(self) -> str:
        return _tr("Cancel")

    @Slot(str)
    def setQuery(self, text: str) -> None:
        self._query = text or ""
        self.changed.emit()

    @Slot(int)
    def choose(self, index: int) -> None:
        rows = self.rows
        if 0 <= index < len(rows):
            self._selected = rows[index]["value"]
            self.changed.emit()

    def get_value(self):
        return self._selected

    @Slot()
    def accept(self) -> None:
        if self._selected is not None and self._dialog is not None:
            self._dialog.accept()

    @Slot()
    def cancel(self) -> None:
        if self._dialog is not None:
            self._dialog.reject()


class _ValueEditorDialog(QmlWindow):
    def __init__(self, controller: _ValueEditorController, parent=None):
        self._controller = controller
        controller._dialog = self
        super().__init__(
            "statusbar_value_editor.qml",
            {"valueController": controller},
            parent=parent,
            title=controller.titleText,
            size=(420, 260),
            clear_color="bg",
        )


class _ChoiceDialog(QmlWindow):
    def __init__(self, controller: _ChoiceController, parent=None):
        self._controller = controller
        controller._dialog = self
        super().__init__(
            "statusbar_choice_dialog.qml",
            {"choiceController": controller},
            parent=parent,
            title=controller.titleText,
            size=(460, 520),
            clear_color="bg",
        )


class QmlStatusBarContent(QmlPage):
    """The Status Bar rows and their editors, drawn by QML."""

    def __init__(self, window, parent=None):
        self.window = window
        self.status_manager = tweaks[TweakID.StatusBar]
        self._rows: list = []
        self._built_version = None
        self._icon_version = 0
        # Read by the main window's navigation to decide whether to retheme.
        self._applied_theme_revision = ColorThemeManager.instance().revision

        self.model = ControlListModel(self)
        self._controller = _StatusBarController(self)

        super().__init__(
            window.ios_pages.qml_engine(),
            "statusbar_page.qml",
            {
                "statusbarController": self._controller,
                "controlModel": self.model,
                "iconVersion": self._icon_version,
                "emptyHint": "",
                "guideTitle": "",
                "guideDescription": "",
                "guideFavorite": "",
                "guideCautions": "",
                "guideEnabled": "",
                "guideDisabled": "",
                "bottomInset": PAGE_BOTTOM_INSET,
                "themePalette": _palette(),
            },
            parent,
            image_providers={"tweakicon": ControlIconProvider()},
        )

        ColorThemeManager.instance().theme_changed.connect(self._retheme)
        self.rebuild()
        self._retheme()
        self._sync_whole_card_toggle()

    # ---------- lifecycle ----------

    def prepare_content(self, *, finish=True):
        """The view is the page; keep the lazy-build API the main window calls."""
        return self

    def on_shown(self):
        super().on_shown()
        # The page outlives device changes, so re-gate every time it is shown.
        if self._built_version != self._current_version():
            self.rebuild()
        else:
            self.refresh_from_state()

    def _sync_whole_card_toggle(self):
        enabled = False
        try:
            enabled = bool(
                self.window.settings.value("tweak_click_anywhere", False, type=bool))
        except Exception:
            enabled = False
        self.set_whole_card_toggle(enabled)

    def set_whole_card_toggle(self, enabled: bool) -> None:
        self.model._set_whole_card_toggle(bool(enabled))

    def refresh_from_tweaks(self) -> None:
        """Resync every row with the current tweak state (page API)."""
        self.refresh_from_state()

    # ---------- building ----------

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
            return _tr("Default")
        return value if value else _tr("Hidden")

    def _number_display(self, value, shown: bool, network: bool) -> str:
        if not shown:
            return _tr("Default")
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
        self._controller.changed.emit()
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
            accepted, value = self._text_editor(
                title, current, pattern=payload.get("pattern"),
                placeholder=payload.get("placeholder"))
            if not accepted:
                return
            try:
                payload["setter"](value)
            except ValueError as exc:
                self._alert(title, str(exc))
                return
            row.checked = True
            row.value = self._text_display(value, True)
        else:
            current = payload.get("current", 0)
            if payload.get("network"):
                values = list(NETWORK_TYPES)
                if current not in values:
                    values.append(current)
                accepted, value = self._choice_editor(
                    title,
                    [(_network_label(value), value) for value in values],
                    current,
                    self.tr("Search network labels"))
                if not accepted:
                    return
            else:
                accepted, value = self._number_editor(
                    title, current, payload["min"], payload["max"])
                if not accepted:
                    return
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
            accepted, value = self._number_editor(
                _tr("Choose cellular signal bars (0–5)"), current, 0, 5)
            if not accepted:
                self._controller.changed.emit()
                return
            self.status_manager.set_gsm_signal_strength_bars(value)
            settings.setValue("statusbar/signal_choice_done", True)
        self.status_manager.set_enabled(checked)
        self.refresh_from_state()

    # ---------- editors ----------

    def _run_dialog(self, dialog: QmlWindow) -> bool:
        try:
            return dialog.exec() == 1
        finally:
            dialog.deleteLater()

    def _text_editor(self, title, current, pattern=None, placeholder=None):
        controller = _ValueEditorController(
            title, "text", current, pattern=pattern,
            placeholder=placeholder or self.tr("Enter value..."))
        dialog = _ValueEditorDialog(controller, self.window)
        if not self._run_dialog(dialog):
            return False, None
        return True, controller.get_value()

    def _number_editor(self, title, current, minimum, maximum):
        controller = _ValueEditorController(
            title, "number", current, minimum=minimum, maximum=maximum)
        dialog = _ValueEditorDialog(controller, self.window)
        if not self._run_dialog(dialog):
            return False, None
        return True, controller.get_value()

    def _choice_editor(self, title, options, current, placeholder):
        controller = _ChoiceController(title, options, current, placeholder)
        dialog = _ChoiceDialog(controller, self.window)
        if not self._run_dialog(dialog):
            return False, None
        return True, controller.get_value()

    def _alert(self, title: str, message: str) -> None:
        from src.gui.dialogs.confirmation import ConfirmationDialog

        dialog = ConfirmationDialog(self.window, title, message, _tr("OK"))
        dialog.cancel_btn.hide()
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    # ---------- shared list plumbing ----------

    def _loaded_root(self):
        root = self.item
        if root is None:
            return None
        loader = root.findChild(QQuickItem, "controlLoader")
        if loader is None:
            return None
        return loader.property("item")

    def _list_view(self):
        root = self._loaded_root()
        if root is None:
            return None
        return root.findChild(QQuickItem, "controlList")

    def save_scroll(self) -> float:
        lst = self._list_view()
        if lst is None:
            return 0.0
        try:
            return float(lst.property("contentY"))
        except (TypeError, ValueError):
            return 0.0

    def restore_scroll(self, y: float) -> None:
        if self._list_view() is None:
            return
        saved = float(y)

        def _do():
            target = self._list_view()
            if target is None:
                return
            try:
                max_y = max(0.0, float(target.property("contentHeight"))
                            - float(target.property("height")))
            except (TypeError, ValueError):
                max_y = 0.0
            target.setProperty("contentY", max(0.0, min(saved, max_y)))

        QTimer.singleShot(0, _do)

    def jump_to_row(self, row: int) -> None:
        root = self._loaded_root()
        if root is not None:
            root.setProperty("jumpTarget", int(row))

    def set_empty_hint(self, text: str) -> None:
        self.set_property("emptyHint", text)

    # ---------- header / theme ----------

    def nav_categories(self) -> list:
        return [(row.title, lambda name=row.category: self.jump_to_category(name))
                for row in self.model.rows() if row.kind == 0]

    def jump_to_category(self, category: str) -> None:
        for index, row in enumerate(self.model.rows()):
            if row.kind == 0 and row.category == category:
                self.jump_to_row(index)
                return

    def _palette(self) -> dict:
        return _palette()

    def _retheme(self) -> None:
        self.apply_theme()
        self._icon_version += 1
        self.set_property("iconVersion", self._icon_version)

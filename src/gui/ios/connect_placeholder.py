# QML-MIGRATION (host to be rewritten): content is QML; the QtWidgets host/chrome -> QtQuick/QML. See docs/QML_MIGRATION.md.

from PySide6.QtCore import Property, QCoreApplication, QObject, Signal, Slot
from PySide6.QtWidgets import QApplication

from src.gui.qml_support import QmlView


def _tr(text: str) -> str:
    return QCoreApplication.translate("Nugget", text)


_GENERIC_SCAN_SOURCES = (
    "Checking connected devices…",
    "Waiting for device after reboot…",
    "Device found.",
    "No device found. Check the cable, unlock the device and confirm Trust on its screen.",
)


class _ConnectController(QObject):
    changed = Signal()

    def __init__(self, window, parent=None):
        super().__init__(parent)
        self._window = window
        self._action = ""
        self._busy = False
        self._scan_text = ""

    def _current_state(self) -> str:
        if self._action in {"unlock", "trust", "denied"}:
            return self._action
        low = self._scan_text.casefold()
        if self._busy and ("reboot" in low or "перезагруз" in low):
            return "reboot"
        if self._busy:
            return "scanning"
        return "idle"

    def _current_message(self, state: str) -> str:
        if state == "unlock":
            return _tr("Your device is connected via USB, but locked. Enter your passcode to continue.")
        if state == "trust":
            return _tr("Tap “Trust” on your device screen and enter your passcode if prompted.")
        if state == "denied":
            return _tr("Reconnect the USB cable and tap “Trust” when your device asks.")
        if state == "reboot":
            return _tr("Your device is restarting. Keep the USB cable connected — GoldenNugget will reconnect automatically.")
        return _tr("Connect an Apple device with iOS 26.2+")

    def _current_detail(self, state: str) -> str:
        text = self._scan_text.strip()
        if not text:
            return ""
        ignored = {s.strip() for s in _GENERIC_SCAN_SOURCES}
        ignored.update(_tr(s).strip() for s in _GENERIC_SCAN_SOURCES)
        ignored.add(self._current_message(state).strip())
        return "" if text in ignored else text

    @Property(str, notify=changed)
    def state(self) -> str:
        return self._current_state()

    @Property(str, notify=changed)
    def tone(self) -> str:
        state = self._current_state()
        if state == "denied":
            return "error"
        if state in {"unlock", "trust"}:
            return "warning"
        return "accent"

    @Property(str, notify=changed)
    def statusBadge(self) -> str:
        state = self._current_state()
        labels = {
            "scanning": "Scanning USB…",
            "reboot": "Waiting for reconnect…",
            "unlock": "Unlock required",
            "trust": "Trust required",
            "denied": "Pairing declined",
            "idle": "Listening for USB",
        }
        return _tr(labels[state])

    @Property(str, notify=changed)
    def heroIcon(self) -> str:
        state = self._current_state()
        icons = {
            "unlock": ":/icon/lock.svg",
            "trust": ":/icon/check-circle.svg",
            "denied": ":/icon/restore-warning.svg",
            "reboot": ":/icon/phone-restart.svg",
        }
        return icons.get(state, ":/icon/iphone-island.svg")

    @Property(str, notify=changed)
    def badgeIcon(self) -> str:
        state = self._current_state()
        if state in {"scanning", "reboot"}:
            return ":/icon/arrow-clockwise.svg"
        if state == "idle":
            return ":/icon/cable.svg"
        return ""

    @Property(str, notify=changed)
    def title(self) -> str:
        state = self._current_state()
        titles = {
            "unlock": "Unlock your iPhone",
            "trust": "Trust this computer",
            "denied": "Connection was declined",
            "reboot": "Waiting for your iPhone",
        }
        return _tr(titles.get(state, "No device connected"))

    @Property(str, notify=changed)
    def message(self) -> str:
        return self._current_message(self._current_state())

    @Property(str, notify=changed)
    def detailText(self) -> str:
        return self._current_detail(self._current_state())

    @Property(bool, notify=changed)
    def detailIsError(self) -> bool:
        state = self._current_state()
        return bool(self._current_detail(state)) and (state == "denied" or not self._busy)

    @Property("QVariantList", notify=changed)
    def steps(self) -> list[dict[str, str]]:
        state = self._current_state()
        connected = state in {"unlock", "trust", "denied"}
        return [
            {
                "icon": ":/icon/cable.svg",
                "title": _tr("Connect USB"),
                "caption": _tr("Plug in with a cable"),
                "status": "complete" if connected else "active",
            },
            {
                "icon": ":/icon/lock.svg",
                "title": _tr("Unlock device"),
                "caption": _tr("Enter your passcode"),
                "status": (
                    "warning" if state == "unlock"
                    else "complete" if state in {"trust", "denied"}
                    else "pending"
                ),
            },
            {
                "icon": ":/icon/check-circle.svg",
                "title": _tr("Tap Trust"),
                "caption": _tr("Allow this computer"),
                "status": (
                    "warning" if state == "trust"
                    else "error" if state == "denied"
                    else "pending"
                ),
            },
        ]

    @Property(bool, notify=changed)
    def busy(self) -> bool:
        return self._busy

    @Property(bool, notify=changed)
    def animating(self) -> bool:
        return self._busy or self._current_state() in {"reboot", "unlock", "trust"}

    @Property(str, notify=changed)
    def refreshLabel(self) -> str:
        return _tr("Checking…") if self._busy else _tr("Refresh")

    @Property(str, notify=changed)
    def continueLabel(self) -> str:
        return _tr("Continue without a phone")

    @Property(str, notify=changed)
    def footerHint(self) -> str:
        return _tr("Automatic USB detection is active · iOS 26.2+")

    @Property(bool, notify=changed)
    def reduceMotion(self) -> bool:
        app = QApplication.instance()
        return bool(app and app.property("liquid_reduce_motion"))

    def set_action(self, action) -> None:
        normalized = str(action or "").strip().lower()
        if normalized not in {"unlock", "trust", "denied"}:
            normalized = ""
        if normalized != self._action:
            self._action = normalized
            self.changed.emit()

    def set_scan_status(self, text: str, busy: bool = False) -> None:
        new_text = str(text or "")
        new_busy = bool(busy)
        if new_text != self._scan_text or new_busy != self._busy:
            self._scan_text = new_text
            self._busy = new_busy
            self.changed.emit()

    def retranslate(self) -> None:
        self.changed.emit()

    @Slot()
    def continueWithoutPhone(self) -> None:
        self._window.continue_without_phone()

    @Slot()
    def refresh(self) -> None:
        try:
            self._window.refresh_devices()
        except Exception:
            pass


class ConnectDevicePlaceholder(QmlView):
    """Full-screen placeholder shown while no supported iPhone is connected.

    Users can refresh the device list or browse without a connected phone.
    Occupies the iOS content stack on its own (outside the nav-bar root), so it
    renders edge-to-edge with no back button.
    """

    ICON_PX = 120

    def __init__(self, window, parent=None):
        self._connection_action = None
        self._controller = _ConnectController(window)
        super().__init__(
            "connect_placeholder.qml",
            {"connectController": self._controller},
            parent=parent,
            clear_color="bg_primary",
        )
        self.window = window
        self.setObjectName("iosContainer")

    def set_connection_action(self, action):
        """Reflect lock / trust / denied states from the device refresh flow."""
        self._connection_action = action
        self._controller.set_action(action)

    def set_scan_status(self, text, busy=False):
        """Update live scan status, diagnostic details and busy state."""
        self._controller.set_scan_status(text, busy=busy)

    def retranslate(self) -> None:
        self._controller.retranslate()

    def _retheme(self) -> None:
        self.apply_theme()

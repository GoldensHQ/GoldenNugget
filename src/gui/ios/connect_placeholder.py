# QML-MIGRATION (host to be rewritten): content is QML; the QtWidgets host/chrome -> QtQuick/QML. See docs/QML_MIGRATION.md.

from PySide6.QtCore import Property, QCoreApplication, QLocale, QObject, Signal, Slot

from src.gui.qml_support import QmlView


class _ConnectController(QObject):
    changed = Signal()

    def __init__(self, window, parent=None):
        super().__init__(parent)
        self._window = window
        self._busy = False
        self._title = QCoreApplication.translate("Nugget", "No device connected")
        self._message = QCoreApplication.translate(
            "Nugget", "Connect an Apple device with iOS 26.2+")
        self._refresh_label = QCoreApplication.translate("Nugget", "Refresh")

    @Property(str, notify=changed)
    def title(self):
        return self._title

    @Property(str, notify=changed)
    def message(self):
        return self._message

    @Property(str, notify=changed)
    def refreshLabel(self):
        return self._refresh_label

    @Property(str, constant=True)
    def continueLabel(self):
        if QLocale().language() == QLocale.Language.Russian:
            return "Продолжить без телефона"
        return QCoreApplication.translate("Nugget", "Continue without a phone")

    @Slot()
    def continueWithoutPhone(self) -> None:
        self._window.continue_without_phone()

    @Property(bool, notify=changed)
    def busy(self):
        return self._busy

    def set_busy(self, busy: bool) -> None:
        self._busy = bool(busy)
        self.changed.emit()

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
        """Kept for the device-refresh caller; the view never changes."""
        self._connection_action = action

    def set_scan_status(self, text, busy=False):
        """Keep the button honest while a scan runs; the text is not drawn."""
        self._controller.set_busy(busy)

    def _retheme(self) -> None:
        self.apply_theme()

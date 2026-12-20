# QML-MIGRATION (to be rewritten): QtWidgets UI -> QtQuick/QML. See docs/QML_MIGRATION.md.

from PySide6.QtCore import QCoreApplication, Qt
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from awesomeui.liquid.controls import LiquidActionButton
from src.gui.theme import ColorThemeManager, t, theme_pixmap


class ConnectDevicePlaceholder(QWidget):
    """Full-screen placeholder shown while no supported iPhone is connected.

    Deliberately minimal: one icon, a title, a subtitle and a refresh button.
    Occupies the iOS content stack on its own (outside the nav-bar root), so it
    renders edge-to-edge with no back button. Self-connects to the color theme
    signal and repaints via :meth:`_retheme`.
    """

    ICON_PX = 120

    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.window = window
        self._connection_action = None
        self.setObjectName("iosContainer")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(18)
        layout.setAlignment(Qt.AlignCenter)

        self._icon_lbl = QLabel(self)
        self._icon_lbl.setFixedSize(self.ICON_PX, self.ICON_PX)
        self._icon_lbl.setAlignment(Qt.AlignCenter)
        self._icon_lbl.setStyleSheet("background-color: transparent;")
        layout.addWidget(self._icon_lbl, 0, Qt.AlignHCenter)

        self._title = QLabel(
            QCoreApplication.translate("Nugget", "No device connected"), self)
        self._title.setAlignment(Qt.AlignCenter)
        layout.addWidget(self._title)

        self._message = QLabel(
            QCoreApplication.translate(
                "Nugget", "Connect an Apple device with iOS 26.2+"), self)
        self._message.setAlignment(Qt.AlignCenter)
        self._message.setWordWrap(True)
        layout.addWidget(self._message)

        self._refresh_btn = LiquidActionButton(
            QCoreApplication.translate("Nugget", "Refresh"), self)
        self._refresh_btn.setFixedWidth(200)
        self._refresh_btn.clicked.connect(self._refresh)
        layout.addWidget(self._refresh_btn, 0, Qt.AlignHCenter)

        self._retheme()
        ColorThemeManager.instance().theme_changed.connect(self._retheme)

    def _refresh(self):
        try:
            self.window.refresh_devices()
        except Exception:
            pass

    def set_connection_action(self, action):
        """Kept for the device-refresh caller; the classic view never changes."""
        self._connection_action = action

    def set_scan_status(self, text, busy=False):
        """Keep the button honest while a scan runs; nothing is drawn."""
        self._refresh_btn.setEnabled(not busy)

    def _retheme(self):
        c = ColorThemeManager.instance().colors
        self.setStyleSheet(t("page_bg"))
        self._icon_lbl.setPixmap(theme_pixmap(
            ":/icon/phone.svg", c.text_secondary, self.ICON_PX,
            self.devicePixelRatioF()))
        self._title.setStyleSheet(t("home_title"))
        self._message.setStyleSheet(t("home_subtitle"))

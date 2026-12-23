"""PosterBoard help and About GoldenNugget dialogs (QML views)."""


from PySide6.QtCore import Property, QCoreApplication, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

from src.gui.qml_support import QmlWindow
from src.gui.theme import ColorThemeManager
from src.gui.theme.theme_manager import connect_visible_theme
from src.gui.version import display_version


def _pb_tr(text: str) -> str:
    return QCoreApplication.translate("PBHelpDialog", text)


def _about_tr(text: str) -> str:
    return QCoreApplication.translate("AboutProgramDialog", text)


class _PBHelpController(QObject):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._title = _pb_tr("PosterBoard Info")
        self._message = _pb_tr(
            "Descriptors will be under the Collections section when adding a new wallpaper.\n\n"
            "If the wallpapers don't appear in the menu, you either have to wait a bit for them to load,\n"
            "or you've reached the maximum amount of wallpapers (15) and have to wipe them.")
        self._ok_text = QCoreApplication.translate("Nugget", "OK")

    @Property(str, notify=changed)
    def titleText(self) -> str:
        return self._title

    @Property(str, notify=changed)
    def messageText(self) -> str:
        return self._message

    @Property(str, notify=changed)
    def okText(self) -> str:
        return self._ok_text

    @Slot()
    def accept(self) -> None:
        if self._dialog is not None:
            self._dialog.accept()

    @Slot()
    def reject(self) -> None:
        if self._dialog is not None:
            self._dialog.reject()

    _dialog = None


class _AboutController(QObject):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._app_name = "GoldenNugget"
        self._version = display_version()
        self._description = _about_tr(
            "Customize your iOS device with animated wallpapers, system tweaks, "
            "and more. Built for iOS 26.2+.")
        self._credits_title = _about_tr("Credits")
        from src.gui.credits import CREDITS, TELEGRAM_LABEL, TELEGRAM_URL
        self._credits = [
            {
                "title": QCoreApplication.translate("SupportPanel", title),
                "name": QCoreApplication.translate("SupportPanel", name),
                "url": url,
            }
            for title, name, url in CREDITS
        ]
        self._links = [
            {"label": "GitHub", "url": "https://github.com/GoldensHQ/GoldenNugget"},
            {"label": _about_tr("Wallpapers"), "url": "https://cowabun.ga/wallpapers"},
            {"label": "Discord", "url": "https://discord.gg/Rm6r4zeE3y"},
            {"label": TELEGRAM_LABEL, "url": TELEGRAM_URL},
        ]
        self._ok_text = QCoreApplication.translate("Nugget", "OK")

    @Property(str, notify=changed)
    def appName(self) -> str:
        return self._app_name

    @Property(str, notify=changed)
    def versionText(self) -> str:
        return self._version

    @Property(str, notify=changed)
    def descriptionText(self) -> str:
        return self._description

    @Property(str, notify=changed)
    def creditsTitle(self) -> str:
        return self._credits_title

    @Property("QVariantList", notify=changed)
    def credits(self) -> list:
        return self._credits

    @Property("QVariantList", notify=changed)
    def links(self) -> list:
        return self._links

    @Property(str, notify=changed)
    def okText(self) -> str:
        return self._ok_text

    @Slot(str)
    def openUrl(self, url: str) -> None:
        QDesktopServices.openUrl(QUrl(url))

    @Slot()
    def accept(self) -> None:
        if self._dialog is not None:
            self._dialog.accept()

    @Slot()
    def reject(self) -> None:
        if self._dialog is not None:
            self._dialog.reject()

    _dialog = None


class _OkButtonProxy:
    def __init__(self, dialog):
        self._dialog = dialog

    def setEnabled(self, enabled: bool) -> None:
        pass

    def isEnabled(self) -> bool:
        return True

    def setText(self, text: str) -> None:
        pass

    def text(self) -> str:
        return "OK"

    def click(self) -> None:
        self._dialog.accept()


class _OkButtonBoxProxy:
    def __init__(self, dialog):
        self._button = _OkButtonProxy(dialog)

    def button(self, role):
        return self._button


class PBHelpDialog(QmlWindow):
    def __init__(self, parent=None):
        self._controller = _PBHelpController()
        super().__init__(
            "pb_help.qml",
            {"pbHelpController": self._controller},
            parent=parent,
            title=_pb_tr("PosterBoard Info"),
            size=(760, 620),
            clear_color="bg_elevated",
        )
        self._controller.setParent(self)
        self._controller._dialog = self
        self.buttonBox = _OkButtonBoxProxy(self)
        self._retheme()
        connect_visible_theme(self)

    def _retheme(self):
        self.apply_theme()


class AboutProgramDialog(QmlWindow):
    def __init__(self, parent=None):
        self._controller = _AboutController()
        super().__init__(
            "about_dialog.qml",
            {"aboutController": self._controller},
            parent=parent,
            title=_about_tr("About GoldenNugget"),
            size=(520, 640),
            clear_color="bg_elevated",
        )
        self._controller.setParent(self)
        self._controller._dialog = self
        self.setMinimumSize(500, 600)
        self.setModal(True)
        self.buttonBox = _OkButtonBoxProxy(self)
        self._retheme()
        connect_visible_theme(self)

    def _retheme(self):
        self.apply_theme()


from src.gui.dialogs.update_dialog import UpdateDialog as UpdateAppDialog

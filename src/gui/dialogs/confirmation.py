"""Themed confirmation dialog (QML view)."""

from PySide6.QtCore import Property, QCoreApplication, QObject, Signal, Slot

from src.gui.qml_support import QmlIcons, QmlWindow
from src.gui.theme import ColorThemeManager
from src.gui.theme.theme_manager import connect_visible_theme


class _ButtonProxy:
    """Compatibility wrapper for callers that tweak the QML dialog buttons."""

    def __init__(self, dialog: "ConfirmationDialog", which: str):
        self._dialog = dialog
        self._which = which

    def setText(self, text: str) -> None:
        self._dialog._controller.set_text(self._which, text)

    def text(self) -> str:
        return self._dialog._controller.text(self._which)

    def hide(self) -> None:
        self._dialog._controller.set_visible(self._which, False)

    def show(self) -> None:
        self._dialog._controller.set_visible(self._which, True)

    def setVisible(self, visible: bool) -> None:
        self._dialog._controller.set_visible(self._which, bool(visible))

    def isVisible(self) -> bool:
        return self._dialog._controller.visible(self._which)

    def setEnabled(self, enabled: bool) -> None:
        self._dialog._controller.set_enabled(self._which, bool(enabled))

    def setDefault(self, default: bool) -> None:
        self._dialog._controller.set_default(self._which, bool(default))

    def setFocus(self) -> None:
        pass


class _ConfirmationController(QObject):
    changed = Signal()

    def __init__(self, dialog: "ConfirmationDialog", parent=None):
        super().__init__(parent)
        self._dialog = dialog
        self._title = ""
        self._message = ""
        self._subject = ""
        self._confirm_text = ""
        self._cancel_text = QCoreApplication.translate("Nugget", "Cancel")
        self._destructive = False
        self._cancel_visible = True
        self._confirm_visible = True
        self._cancel_default = True
        self._confirm_default = False
        self._icon_url = ""

    @Property(str, notify=changed)
    def title(self):
        return self._title

    @Property(str, notify=changed)
    def messageText(self):
        return self._message

    @Property(str, notify=changed)
    def subject(self):
        return self._subject

    @Property(str, notify=changed)
    def confirmText(self):
        return self._confirm_text

    @Property(str, notify=changed)
    def cancelText(self):
        return self._cancel_text

    @Property(bool, notify=changed)
    def destructive(self):
        return self._destructive

    @Property(bool, notify=changed)
    def cancelVisible(self):
        return self._cancel_visible

    @Property(bool, notify=changed)
    def confirmVisible(self):
        return self._confirm_visible

    @Property(bool, notify=changed)
    def cancelIsDefault(self):
        return self._cancel_default

    @Property(bool, notify=changed)
    def confirmIsDefault(self):
        return self._confirm_default

    @Property(str, notify=changed)
    def iconUrl(self):
        return self._icon_url

    def set_text(self, which: str, text: str) -> None:
        if which == "cancel":
            self._cancel_text = text or ""
        else:
            self._confirm_text = text or ""
        self.changed.emit()

    def text(self, which: str) -> str:
        return self._cancel_text if which == "cancel" else self._confirm_text

    def set_visible(self, which: str, visible: bool) -> None:
        if which == "cancel":
            self._cancel_visible = visible
        else:
            self._confirm_visible = visible
        self.changed.emit()

    def visible(self, which: str) -> bool:
        return self._cancel_visible if which == "cancel" else self._confirm_visible

    def set_enabled(self, which: str, enabled: bool) -> None:
        # The buttons are always enabled in the QML view; keep the API.
        self.changed.emit()

    def set_default(self, which: str, default: bool) -> None:
        if which == "cancel":
            self._cancel_default = default
        else:
            self._confirm_default = default
        self.changed.emit()

    @Slot()
    def accept(self) -> None:
        self._dialog.accept()

    @Slot()
    def cancel(self) -> None:
        self._dialog.reject()

    def update_icon(self, path: str, color: str) -> None:
        self._icon_url = QmlIcons().url(path, color, 28) if path else ""


class ConfirmationDialog(QmlWindow):
    def __init__(self, parent, title, message, confirm_text, *, destructive=False,
                 icon=":/icon/questionmark.circle.svg", subject=None):
        self._controller = _ConfirmationController(self)
        self._controller._title = title or ""
        self._controller._message = message or ""
        self._controller._subject = subject or ""
        self._controller._confirm_text = confirm_text or ""
        self._controller._destructive = bool(destructive)
        super().__init__(
            "confirmation_dialog.qml",
            {"dialogController": self._controller},
            parent=parent,
            title=title,
            size=(520, 300),
            clear_color="bg",
        )
        self.setObjectName("themedConfirmation")
        self.setMinimumWidth(460)
        self._icon_path = icon
        self._controller.update_icon(icon, ColorThemeManager.instance().colors.text_primary)
        self.cancel_btn = _ButtonProxy(self, "cancel")
        self.confirm_btn = _ButtonProxy(self, "confirm")
        self._retheme()
        connect_visible_theme(self)

    def _retheme(self):
        self.apply_theme()
        self._controller.update_icon(
            self._icon_path, ColorThemeManager.instance().colors.text_primary)


def ask_confirmation(parent, title, message, confirm_text, *, destructive=False,
                     icon=":/icon/questionmark.circle.svg", subject=None):
    if ColorThemeManager.instance().native_windows:
        from src.gui.theme.windows_native import confirm
        result = confirm(parent, title, message, confirm_text,
                         QCoreApplication.translate("Nugget", "Cancel"), destructive, subject)
        if result is not None:
            return result
    dialog = ConfirmationDialog(parent, title, message, confirm_text,
                                destructive=destructive, icon=icon, subject=subject)
    accepted = dialog.exec() == 1  # QDialog.Accepted
    dialog.deleteLater()
    return accepted

"""Restore Defaults section picker dialog (QML view)."""


from PySide6.QtCore import Property, QCoreApplication, QObject, Signal, Slot

from src.gui.pages.pages_list import Page, get_resettable_pages
from src.gui.qml_support import QmlWindow
from src.gui.theme.theme_manager import connect_visible_theme


def _tr(text: str) -> str:
    return QCoreApplication.translate('Nugget', text)


class _ResetController(QObject):
    changed = Signal()

    def __init__(self, dialog, pages: list[Page], parent=None):
        super().__init__(parent)
        self._dialog = dialog
        self._pages = list(pages)
        self._names = []
        for page in self._pages:
            name = ("Community Tweaks" if page == Page.Templates
                    else page.getPageName())
            self._names.append(_tr(name))
        self._title = _tr('Restore Defaults')
        self._message = _tr(
            'Select the sections whose original values you want to restore. '
            'Turning off a tweak only excludes it from the next apply.')
        self._shared_warning = _tr(
            'Some sections share preference files. Restoring one may also reset '
            'tweaks in another section.')
        self._restore_text = _tr('Restore Defaults')
        self._cancel_text = _tr('Cancel')

    @Property(str, notify=changed)
    def titleText(self) -> str:
        return self._title

    @Property(str, notify=changed)
    def messageText(self) -> str:
        return self._message

    @Property(str, notify=changed)
    def sharedWarningText(self) -> str:
        return self._shared_warning

    @Property(str, notify=changed)
    def restoreText(self) -> str:
        return self._restore_text

    @Property(str, notify=changed)
    def cancelText(self) -> str:
        return self._cancel_text

    @Property("QVariantList", notify=changed)
    def pages(self) -> list:
        selected = self._dialog.selected_pages
        rows = []
        for index, (page, name) in enumerate(zip(self._pages, self._names)):
            is_selected = page in selected
            rows.append({
                "index": index,
                "name": name,
                "label": ('✓  ' if is_selected else '') + name,
                "selected": is_selected,
            })
        return rows

    @Property(bool, notify=changed)
    def canRestore(self) -> bool:
        return bool(self._dialog.selected_pages)

    def notify(self) -> None:
        self.changed.emit()

    @Slot(int, bool)
    def togglePage(self, index: int, checked: bool) -> None:
        if 0 <= index < len(self._pages):
            self._dialog.toggle_page(bool(checked), self._pages[index])

    @Slot()
    def restore(self) -> None:
        if self._dialog.selected_pages:
            self._dialog.accept()

    @Slot()
    def cancel(self) -> None:
        self._dialog.reject()


class _ResetButtonProxy:
    """Minimal QPushButton-compatible proxy for the two dialog actions."""

    def __init__(self, dialog: "ResetDialog", which: str):
        self._dialog = dialog
        self._which = which

    def _controller(self):
        return self._dialog._controller

    def setEnabled(self, enabled: bool) -> None:
        if self._which == "ok":
            if not enabled and self._dialog.selected_pages:
                self._dialog.selected_pages.clear()
                self._controller().notify()
            elif enabled:
                pass

    def isEnabled(self) -> bool:
        if self._which == "ok":
            return bool(self._dialog.selected_pages)
        return True

    def setText(self, text: str) -> None:
        if self._which == "ok":
            self._controller()._restore_text = text or ""
        else:
            self._controller()._cancel_text = text or ""
        self._controller().notify()

    def text(self) -> str:
        if self._which == "ok":
            return self._controller().restoreText
        return self._controller().cancelText

    def click(self) -> None:
        if self._which == "ok":
            if self.isEnabled():
                self._dialog.accept()
        else:
            self._dialog.reject()

    def setObjectName(self, name: str) -> None:
        pass

    def setMinimumHeight(self, height: int) -> None:
        pass

    def setCursor(self, cursor) -> None:
        pass


class _ResetButtonBoxProxy:
    """Compatibility shim for callers that poked the old ``buttonBox``."""

    def __init__(self, dialog: "ResetDialog"):
        self._dialog = dialog
        self._ok = _ResetButtonProxy(dialog, "ok")
        self._cancel = _ResetButtonProxy(dialog, "cancel")

    @staticmethod
    def _role_value(role) -> int:
        value = getattr(role, "value", role)
        try:
            return int(value)
        except (TypeError, ValueError):
            return 0

    def button(self, role):
        value = self._role_value(role)
        # QDialogButtonBox.StandardButton.Ok == 0x400, Cancel == 0x400000.
        if value == 0x400:
            return self._ok
        return self._cancel

    def buttons(self):
        return [self._ok, self._cancel]


class ResetDialog(QmlWindow):
    def __init__(self, device_manager, apply_reset=lambda x: None, parent=None):
        self.device_manager = device_manager
        self.apply_reset = apply_reset
        self.selected_pages: list[Page] = []
        pages = get_resettable_pages(self.device_manager)
        self._controller = _ResetController(self, pages)
        super().__init__(
            "reset_dialog.qml",
            {"resetController": self._controller},
            parent=parent,
            title=_tr('Restore Defaults'),
            size=(560, 540),
            clear_color="bg_elevated",
        )
        self._controller.setParent(self)
        self.setMinimumWidth(520)
        self.buttonBox = _ResetButtonBoxProxy(self)
        self._retheme()
        connect_visible_theme(self)

    def _retheme(self):
        self.apply_theme()

    def toggle_page(self, checked: bool, page: Page):
        if checked:
            self.selected_pages.append(page)
        else:
            try:
                self.selected_pages.remove(page)
            except ValueError:
                print("Page not found in list, ignoring error.")
        if hasattr(self, "_controller"):
            self._controller.notify()

    def accept(self):
        super().accept()
        if self.selected_pages:
            self.apply_reset(self.selected_pages)

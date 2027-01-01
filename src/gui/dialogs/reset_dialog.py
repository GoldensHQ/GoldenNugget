"""Restore Defaults section picker shown inside the bottom card."""

from PySide6.QtCore import Property, QCoreApplication, QObject, Signal, Slot

from src.gui.ios.feature_icons import FEATURE_ICONS
from src.utils.pages import Page, get_resettable_pages
from src.gui.qml_support import QmlPage
from src.gui.theme.theme_manager import connect_visible_theme

_PAGE_ICONS = {
    Page.Daemons: FEATURE_ICONS['Daemons'],
    Page.StatusBar: FEATURE_ICONS['Status Bar'],
    Page.Springboard: FEATURE_ICONS['Tweaks'],
    Page.LiquidGlass: FEATURE_ICONS['Icon Themes'],
    Page.InternalOptions: FEATURE_ICONS['Community Catalog'],
    Page.Templates: FEATURE_ICONS['Templates'],
}


def _tr(text: str) -> str:
    return QCoreApplication.translate('Nugget', text)


class _ResetController(QObject):
    changed = Signal()

    def __init__(self, dialog, pages: list[Page], parent=None):
        super().__init__(parent)
        self._dialog = dialog
        # Daemons first, matching the old sheet's ordering.
        self._pages = sorted(pages, key=lambda page: page != Page.Daemons)
        self._names = []
        for page in self._pages:
            name = ("Community Tweaks" if page == Page.Templates
                    else page.getPageName())
            self._names.append(_tr(name))
        self._restore_text = _tr('Restore Defaults')
        self._cancel_text = _tr('Cancel')
        self._select_all_text = _tr('Select all sections')
        self._warning_text = _tr(
            "Don't unplug your phone during restore. Keep it connected, "
            "unlocked and awake.")

    @Property(str, notify=changed)
    def restoreText(self) -> str:
        return self._restore_text

    @Property(str, notify=changed)
    def cancelText(self) -> str:
        return self._cancel_text

    @Property(str, notify=changed)
    def selectAllText(self) -> str:
        return self._select_all_text

    @Property(str, notify=changed)
    def warningText(self) -> str:
        return self._warning_text

    @Property(str, notify=changed)
    def summaryText(self) -> str:
        count = len(self._dialog.selected_pages)
        if not count:
            return _tr('Choose at least one section to continue.')
        noun = 'section' if count == 1 else 'sections'
        return _tr('{0} {1} selected').format(count, _tr(noun))

    @Property("QVariantList", notify=changed)
    def pages(self) -> list:
        selected = self._dialog.selected_pages
        rows = []
        for index, (page, name) in enumerate(zip(self._pages, self._names)):
            is_selected = page in selected
            rows.append({
                "index": index,
                "name": name,
                "label": name,
                "icon": _PAGE_ICONS.get(page, FEATURE_ICONS['Tweaks']),
                "selected": is_selected,
            })
        return rows

    @Property(bool, notify=changed)
    def canRestore(self) -> bool:
        return bool(self._dialog.selected_pages)

    @Property(bool, notify=changed)
    def allSelected(self) -> bool:
        return bool(self._pages) and len(self._dialog.selected_pages) == len(self._pages)

    @Slot()
    def toggleAll(self) -> None:
        if self.allSelected:
            self._dialog.selected_pages.clear()
        else:
            self._dialog.selected_pages[:] = list(self._pages)
        self.notify()

    def notify(self) -> None:
        self.changed.emit()

    @Slot(int, bool)
    def togglePage(self, index: int, checked: bool) -> None:
        if 0 <= index < len(self._pages):
            self._dialog.toggle_page(bool(checked), self._pages[index])

    @Slot()
    def restore(self) -> None:
        # Kept for compatibility: the QML emits done(1) directly on click.
        pass

    @Slot()
    def cancel(self) -> None:
        # Kept for compatibility: the QML emits done(0) directly on click.
        pass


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


class ResetDialog:
    """Restore Defaults section picker shown inside the bottom card.

    ``exec()`` shows the picker in the shared bottom card (modal, via a local
    event loop) and returns 1 when the user restores, 0 when cancelled, or -1
    when closed without a choice. The caller is responsible for calling
    ``apply_reset(selected_pages)`` when the result is 1.
    """

    def __init__(self, device_manager, apply_reset=lambda x: None,
                 window=None, parent=None):
        self.device_manager = device_manager
        self.apply_reset = apply_reset
        self.window = window or parent
        self.selected_pages: list[Page] = []
        pages = get_resettable_pages(self.device_manager)
        self._controller = _ResetController(self, pages)
        engine = self.window.ios_pages.qml_engine() if self.window else None
        self._page = QmlPage(
            engine,
            "reset_dialog.qml",
            {"resetController": self._controller},
            parent=self.window,
        )
        self._controller.setParent(self._page)
        self.buttonBox = _ResetButtonBoxProxy(self)
        self._retheme()
        connect_visible_theme(self._page)

    def _retheme(self):
        self._page.apply_theme()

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
        if self.selected_pages:
            self.apply_reset(self.selected_pages)

    def reject(self):
        pass

    def exec(self) -> int:
        dock = getattr(self.window, "bottom_navigation", None) if self.window else None
        card = getattr(dock, "bottom_card", None) if dock else None
        if card is None:
            return -1
        return card.show_content_modal(
            _tr('Restore Defaults'), self._page.item)

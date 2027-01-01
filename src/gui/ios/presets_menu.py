"""Presets menu shown in the shared bottom card (opened from the dock)."""

from PySide6.QtCore import (
    Property,
    QCoreApplication,
    QObject,
    Signal,
    Slot,
)

from src.controllers.preset_manager import PresetManager
from src.gui.ios.preset_menu import delete_preset_flow, preset_subtitle
from src.gui.qml_support import QmlPage


def _tr(text):
    return QCoreApplication.translate("Nugget", text)


class _PresetsMenuController(QObject):
    changed = Signal()

    def __init__(self, page, parent=None):
        super().__init__(parent)
        self._page = page
        self._rows: list = []

    @Property("QVariantList", notify=changed)
    def rows(self):
        return self._rows

    def refresh(self):
        window = self._page.window
        active_name = window.settings.value("last_loaded_preset", "", type=str) or ""
        rows = []
        for meta in PresetManager().list_presets_with_metadata():
            name = meta["name"]
            if name.startswith("__"):
                continue
            rows.append({
                "name": name,
                "subtitle": preset_subtitle(meta),
                "active": name == active_name,
            })
        self._rows = rows
        self.changed.emit()

    @Slot(str)
    def load(self, name):
        if not name:
            return
        self._page.dock.bottom_card.hide_card()
        self._page.window.liquid.load_preset(name)

    @Slot(str)
    def remove(self, name):
        if not name:
            return
        if delete_preset_flow(self._page.window, PresetManager(), name):
            self.refresh()

    @Slot()
    def manage(self):
        self._page.dock.bottom_card.hide_card()
        self._page.dock.navigate(12)


class PresetsMenuCard(QmlPage):
    """Bottom-card content: preset list with load / delete / manage."""

    def __init__(self, window, dock, parent=None, *, engine=None):
        self.window = window
        self.dock = dock
        self._controller = _PresetsMenuController(self)
        super().__init__(
            engine,
            "presets_menu.qml",
            {"presetsMenuController": self._controller},
            parent=parent,
        )

    def refresh(self):
        self._controller.refresh()

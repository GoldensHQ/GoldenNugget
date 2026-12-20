"""``QQuickWidget`` host and QML adapter for the Settings page.

The page keeps every decision (what a switch does, which dialogs open, which
values persist) in ``src/gui/ios/settings.py``. This module only owns the
plumbing: the QML view with its theme palette, and a controller object whose
slots the QML delegates call.
"""
# QML-MIGRATION (host to be rewritten): content is QML; the QtWidgets host/chrome -> QtQuick/QML. See docs/QML_MIGRATION.md.


from __future__ import annotations

import os
import sys

from PySide6.QtCore import QObject, QUrl, Slot
from PySide6.QtGui import QColor
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import QVBoxLayout, QWidget

from src.gui.ios.settings_model import SettingsListModel
from src.gui.theme import ColorThemeManager


def _qml_path() -> str:
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return os.path.join(base, "src", "gui", "qml", "settings_list.qml")
    return os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "qml", "settings_list.qml")


class SettingsController(QObject):
    """QML-facing adapter: forwards row actions to the Settings page."""

    def __init__(self, page, parent=None):
        super().__init__(parent)
        self._page = page

    @Slot(str, bool)
    def toggle(self, key: str, checked: bool) -> None:
        self._page._on_row_toggled(key, checked)

    @Slot(str)
    def activate(self, key: str) -> None:
        self._page._on_row_activated(key)

    @Slot(str, int)
    def button(self, key: str, index: int) -> None:
        self._page._on_row_button(key, index)

    @Slot(str, int)
    def selectOption(self, key: str, index: int) -> None:
        self._page._on_option_selected(key, index)

    @Slot(str, int)
    def selectItem(self, key: str, index: int) -> None:
        self._page._on_list_item_selected(key, index)

    @Slot(str, str)
    def textChanged(self, key: str, text: str) -> None:
        self._page._on_row_text(key, text)

    @Slot(str, bool)
    def setExpanded(self, key: str, expanded: bool) -> None:
        self._page._on_section_expanded(key, expanded)


class SettingsListView(QWidget):
    """``QQuickWidget`` host: settings model, controller and theme palette."""

    def __init__(self, model: SettingsListModel, controller: SettingsController,
                 parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._model = model
        self._quick = QQuickWidget(self)
        self._quick.setResizeMode(QQuickWidget.ResizeMode.SizeRootObjectToView)
        context = self._quick.engine().rootContext()
        context.setContextProperty("settingsModel", model)
        context.setContextProperty("settingsController", controller)
        context.setContextProperty("emptyHint", "")
        context.setContextProperty("themePalette", self._palette())
        # Space reserved at the end of the list so the last row can scroll
        # clear of the floating dock (same inset every scrollable page uses).
        from awesomeui.liquid.controls import PAGE_BOTTOM_INSET

        context.setContextProperty("bottomInset", PAGE_BOTTOM_INSET)
        context.setContextProperty("wholeCardToggle", False)
        self._quick.setSource(QUrl.fromLocalFile(_qml_path()))
        layout.addWidget(self._quick)
        self._apply_clear_color()

    def _palette(self) -> dict:
        colors = ColorThemeManager.instance().colors
        return {
            "bg": colors.bg_primary,
            "card": colors.bg_secondary,
            "chip": colors.bg_tertiary,
            "text": colors.text_primary,
            "muted": colors.text_secondary,
            "border": colors.border,
            "surfaceHover": colors.surface_hover,
            "error": colors.error,
            "success": colors.success,
            "accent": colors.accent,
            "track": colors.bg_tertiary,
        }

    def _apply_clear_color(self) -> None:
        self._quick.setClearColor(QColor(ColorThemeManager.instance().colors.bg_primary))

    def apply_theme(self) -> None:
        self._quick.engine().rootContext().setContextProperty(
            "themePalette", self._palette())
        self._apply_clear_color()

    def set_empty_hint(self, text: str) -> None:
        self._quick.engine().rootContext().setContextProperty("emptyHint", text)

    def set_whole_card_toggle(self, enabled: bool) -> None:
        self._quick.engine().rootContext().setContextProperty(
            "wholeCardToggle", bool(enabled))

    def jump_to_row(self, row: int) -> None:
        root = self._quick.rootObject()
        if root is None:
            return
        root.setProperty("jumpTarget", int(row))

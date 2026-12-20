"""``QQuickWidget`` host and QML adapter for the Templates page.

The page keeps every decision (importing, deleting, option values, previews,
community tweak state) in ``src/gui/ios/templates.py``. This module only owns
the plumbing: the QML view with its theme palette, and a controller object
whose slots the QML delegates call.
"""
# QML-MIGRATION (host to be rewritten): content is QML; the QtWidgets host/chrome -> QtQuick/QML. See docs/QML_MIGRATION.md.


from __future__ import annotations

import os
import sys

from PySide6.QtCore import QObject, QUrl, Slot
from PySide6.QtGui import QColor
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import QVBoxLayout, QWidget

from src.gui.ios.templates_model import TemplateListModel
from src.gui.theme import ColorThemeManager


def _qml_path() -> str:
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return os.path.join(base, "src", "gui", "qml", "template_list.qml")
    return os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "qml", "template_list.qml")


class TemplatesController(QObject):
    """QML-facing adapter: forwards row actions to the Templates page."""

    def __init__(self, page, parent=None):
        super().__init__(parent)
        self._page = page

    @Slot(str)
    def activate(self, key: str) -> None:
        self._page._activate_row(key)

    @Slot(str)
    def toggleTemplate(self, key: str) -> None:
        self._page._toggle_template(key)

    @Slot(str)
    def removeTemplate(self, key: str) -> None:
        self._page._remove_template(key)

    @Slot(str, bool)
    def switchToggled(self, key: str, checked: bool) -> None:
        self._page._switch_toggled(key, checked)

    @Slot(str, str)
    def textChanged(self, key: str, text: str) -> None:
        self._page._text_changed(key, text)

    @Slot(str, int)
    def comboSelected(self, key: str, index: int) -> None:
        self._page._combo_selected(key, index)

    @Slot(str, int)
    def multiToggled(self, key: str, index: int) -> None:
        self._page._multi_toggled(key, index)

    @Slot(str, int, float)
    def sliderMoved(self, key: str, index: int, value: float) -> None:
        self._page._slider_moved(key, index, value)

    @Slot(str)
    def colorPicked(self, key: str) -> None:
        self._page._color_picked(key)

    @Slot(str)
    def filePicked(self, key: str) -> None:
        self._page._file_picked(key)


class TemplateListView(QWidget):
    """``QQuickWidget`` host: row model, controller and theme palette."""

    def __init__(self, model: TemplateListModel, controller: TemplatesController,
                 parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._model = model
        self._quick = QQuickWidget(self)
        self._quick.setResizeMode(QQuickWidget.ResizeMode.SizeRootObjectToView)
        context = self._quick.engine().rootContext()
        context.setContextProperty("templateModel", model)
        context.setContextProperty("templateController", controller)
        context.setContextProperty("themePalette", self._palette())
        # Room at the end of the list so the last row clears the floating dock.
        from awesomeui.liquid.controls import PAGE_BOTTOM_INSET

        context.setContextProperty("bottomInset", PAGE_BOTTOM_INSET)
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

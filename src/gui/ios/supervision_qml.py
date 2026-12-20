"""``QQuickWidget`` host and QML adapter for the Supervision page.

The page keeps every decision (persisting the switch, the organization name,
the Skip Setup dependency) in ``src/gui/ios/supervision.py``. This module only
owns the plumbing: the QML view with its theme palette, and a controller
object whose slots the QML delegates call.
"""
# QML-MIGRATION (host to be rewritten): content is QML; the QtWidgets host/chrome -> QtQuick/QML. See docs/QML_MIGRATION.md.


from __future__ import annotations

import os
import sys

from PySide6.QtCore import QObject, QUrl, Slot
from PySide6.QtGui import QColor
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import QVBoxLayout, QWidget

from src.gui.ios.supervision_model import SupervisionListModel
from src.gui.theme import ColorThemeManager


def _qml_path() -> str:
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return os.path.join(base, "src", "gui", "qml", "supervision_list.qml")
    return os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "qml", "supervision_list.qml")


class SupervisionController(QObject):
    """QML-facing adapter: forwards row actions to the Supervision page."""

    def __init__(self, page, parent=None):
        super().__init__(parent)
        self._page = page

    @Slot(str, bool)
    def toggle(self, key: str, checked: bool) -> None:
        self._page._on_switch_toggled(key, checked)

    @Slot(str, int)
    def button(self, key: str, index: int) -> None:
        self._page._on_row_button(key, index)


class SupervisionListView(QWidget):
    """``QQuickWidget`` host: row model, controller and theme palette."""

    def __init__(self, model: SupervisionListModel,
                 controller: SupervisionController, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._model = model
        self._quick = QQuickWidget(self)
        self._quick.setResizeMode(QQuickWidget.ResizeMode.SizeRootObjectToView)
        context = self._quick.engine().rootContext()
        context.setContextProperty("supervisionModel", model)
        context.setContextProperty("supervisionController", controller)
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
            "accent": colors.accent,
            "track": colors.bg_tertiary,
        }

    def _apply_clear_color(self) -> None:
        self._quick.setClearColor(QColor(ColorThemeManager.instance().colors.bg_primary))

    def apply_theme(self) -> None:
        self._quick.engine().rootContext().setContextProperty(
            "themePalette", self._palette())
        self._apply_clear_color()

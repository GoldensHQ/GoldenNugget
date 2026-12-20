"""``QQuickWidget`` host for the shared QML control list.

The Daemons and Status Bar pages feed a :class:`ControlListModel` into
``src/gui/qml/control_list.qml``. This widget owns the QML engine setup:
the model, the theme palette, the guide card text and the empty hint — the
same contract ``TweakListView`` gives the Tweaks list.
"""
# QML-MIGRATION (host to be rewritten): content is QML; the QtWidgets host/chrome -> QtQuick/QML. See docs/QML_MIGRATION.md.


from __future__ import annotations

import os
import sys

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtGui import QColor
from PySide6.QtQuick import QQuickItem
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import QVBoxLayout, QWidget

from src.gui.ios.control_model import ControlIconProvider, ControlListModel
from src.gui.theme import ColorThemeManager


def _qml_path() -> str:
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return os.path.join(base, "src", "gui", "qml", "control_list.qml")
    return os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "qml", "control_list.qml")


class ControlListView(QWidget):
    """QML list of control cards (headers, switches, value chips)."""

    def __init__(self, model: ControlListModel, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._model = model
        self._quick = QQuickWidget(self)
        self._quick.setResizeMode(QQuickWidget.ResizeMode.SizeRootObjectToView)
        engine = self._quick.engine()
        engine.addImageProvider("tweakicon", ControlIconProvider())
        context = engine.rootContext()
        context.setContextProperty("controlModel", model)
        self._icon_version = 0
        context.setContextProperty("iconVersion", self._icon_version)
        context.setContextProperty("emptyHint", "")
        context.setContextProperty("themePalette", self._palette())
        self._guide_counts = (0, 0)
        for key in ("guideTitle", "guideDescription", "guideFavorite",
                    "guideCautions", "guideEnabled", "guideDisabled"):
            context.setContextProperty(key, "")
        self._quick.setSource(QUrl.fromLocalFile(_qml_path()))
        layout.addWidget(self._quick)
        self._qml_list = None
        root = self._quick.rootObject()
        if root is not None:
            self._qml_list = root.findChild(QQuickItem, "controlList")
        self._apply_clear_color()

    def _list(self):
        if self._qml_list is None:
            root = self._quick.rootObject()
            if root is not None:
                self._qml_list = root.findChild(QQuickItem, "controlList")
        return self._qml_list

    def save_scroll(self) -> float:
        lst = self._list()
        if lst is None:
            return 0.0
        try:
            return float(lst.property("contentY"))
        except (TypeError, ValueError):
            return 0.0

    def restore_scroll(self, y: float) -> None:
        lst = self._list()
        if lst is None:
            return
        saved = float(y)

        def _do():
            target = self._list()
            if target is None:
                return
            try:
                max_y = max(0.0, float(target.property("contentHeight"))
                            - float(target.property("height")))
            except (TypeError, ValueError):
                max_y = 0.0
            target.setProperty("contentY", max(0.0, min(saved, max_y)))

        QTimer.singleShot(0, _do)

    def _palette(self) -> dict:
        colors = ColorThemeManager.instance().colors
        return {
            "bg": colors.bg_primary,
            "card": colors.bg_secondary,
            "chip": colors.bg_tertiary,
            "text": colors.text_primary,
            "muted": colors.text_secondary,
            "border": colors.border,
            "success": colors.success,
            "error": colors.error,
            "accent": colors.accent,
            "track": colors.bg_tertiary,
            "badge": "#c62828",
        }

    def _apply_clear_color(self) -> None:
        self._quick.setClearColor(QColor(ColorThemeManager.instance().colors.bg_primary))

    def apply_theme(self) -> None:
        context = self._quick.engine().rootContext()
        context.setContextProperty("themePalette", self._palette())
        self._icon_version += 1
        context.setContextProperty("iconVersion", self._icon_version)
        self._apply_clear_color()

    def set_empty_hint(self, text: str) -> None:
        self._quick.engine().rootContext().setContextProperty("emptyHint", text)

    def set_whole_card_toggle(self, enabled: bool) -> None:
        self._model._set_whole_card_toggle(bool(enabled))

    def set_guide(self, title: str, description: str, favorite: str,
                  cautions: str) -> None:
        """Text of the information card in the list header."""
        context = self._quick.engine().rootContext()
        context.setContextProperty("guideTitle", title)
        context.setContextProperty("guideDescription", description)
        context.setContextProperty("guideFavorite", favorite)
        context.setContextProperty("guideCautions", cautions)
        self.set_guide_counts(*self._guide_counts)

    def set_guide_counts(self, enabled: int, total: int) -> None:
        self._guide_counts = (enabled, total)
        context = self._quick.engine().rootContext()
        context.setContextProperty("guideEnabled", str(self.tr("Enabled: {0}")).format(enabled))
        context.setContextProperty("guideDisabled", str(self.tr("Disabled: {0}")).format(total - enabled))

    def jump_to_row(self, row: int) -> None:
        root = self._quick.rootObject()
        if root is None:
            return
        root.setProperty("jumpTarget", int(row))

"""QML-rendered Icon Themes list.

The page used to build one Qt card (icon box, bundle id, label, delete
button) per themed app. It now feeds an :class:`IconThemeListModel` into
``src/gui/qml/icon_theme_list.qml``, so only the cards on screen exist.
Every behavior (add dialog, icon pack downloader, app list export, delete,
reset) stays in Python in ``src/gui/ios/icon_themes.py``.
"""
# QML-MIGRATION (host to be rewritten): content is QML; the QtWidgets host/chrome -> QtQuick/QML. See docs/QML_MIGRATION.md.


from __future__ import annotations

import os
import sys
import urllib.parse

from PySide6.QtCore import (
    QAbstractListModel,
    QCoreApplication,
    QModelIndex,
    QSize,
    Qt,
    QUrl,
    Slot,
)
from PySide6.QtGui import QColor, QImage
from PySide6.QtQuick import QQuickImageProvider
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import QVBoxLayout, QWidget

from src.gui.theme import ColorThemeManager

# Role ids (kept int for PySide6's roleNames()).
ROW_KEY = Qt.ItemDataRole.UserRole + 1
ROW_TITLE = Qt.ItemDataRole.UserRole + 2
ROW_SUBTITLE = Qt.ItemDataRole.UserRole + 3
HAS_ICON = Qt.ItemDataRole.UserRole + 4

_ROLE_NAMES = {
    int(ROW_KEY): b"rowKey",
    int(ROW_TITLE): b"rowTitle",
    int(ROW_SUBTITLE): b"rowSubtitle",
    int(HAS_ICON): b"hasIcon",
}


def _themes_tweak():
    from src.tweaks.tweaks import TweakID, tweaks

    return tweaks[TweakID.IconThemes]


def _theme_has_icon(theme) -> bool:
    try:
        if theme.get_icon_data():
            return True
    except Exception:
        pass
    return bool(theme.icon_path and os.path.isfile(theme.icon_path))


def _qml_path() -> str:
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return os.path.join(base, "src", "gui", "qml", "icon_theme_list.qml")
    return os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "qml", "icon_theme_list.qml")


class IconThemeListModel(QAbstractListModel):
    """One row per themed app; ``remove`` calls back into the page."""

    def __init__(self, owner, parent=None):
        super().__init__(parent)
        self._owner = owner
        self._themes: list = []

    # ---------- Qt model API ----------

    def roleNames(self):
        return _ROLE_NAMES

    def rowCount(self, parent=QModelIndex()):
        if parent.isValid():
            return 0
        return len(self._themes)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or not 0 <= index.row() < len(self._themes):
            return None
        theme = self._themes[index.row()]
        if role == ROW_KEY:
            return theme.bundle_id
        if role == ROW_TITLE:
            return theme.bundle_id
        if role == ROW_SUBTITLE:
            return theme.display_name or QCoreApplication.translate("Nugget", "Hide label")
        if role == HAS_ICON:
            return _theme_has_icon(theme)
        return None

    # ---------- filling ----------

    def set_themes(self, themes) -> None:
        self.beginResetModel()
        self._themes = list(themes)
        self.endResetModel()

    def themes(self) -> list:
        return list(self._themes)

    # ---------- actions called from QML ----------

    @Slot(int)
    def remove(self, index: int) -> None:
        if 0 <= index < len(self._themes):
            self._owner._remove_theme(self._themes[index].bundle_id)


class IconThemeIconProvider(QQuickImageProvider):
    """Theme images (``image://icontheme/<bundle id>``) and the trash icon."""

    def __init__(self):
        super().__init__(QQuickImageProvider.Image)

    def requestImage(self, image_id, size, requested_size=None):
        from src.gui.theme import theme_pixmap

        name = urllib.parse.unquote(str(image_id).split("?")[0])
        colors = ColorThemeManager.instance().colors
        image = QImage()
        if name in ("trash", "trash-hover"):
            color = colors.error if name == "trash-hover" else colors.text_secondary
            try:
                image = theme_pixmap(":/icon/trash.svg", color, 18, 1.0).toImage()
            except Exception:
                image = QImage()
        else:
            for theme in _themes_tweak().themes:
                if theme.bundle_id != name:
                    continue
                try:
                    data = theme.get_icon_data()
                except Exception:
                    data = None
                if data:
                    image = QImage.fromData(data)
                break
        if image.isNull():
            image = QImage(1, 1, QImage.Format.Format_ARGB32)
            image.fill(Qt.GlobalColor.transparent)
        if isinstance(size, QSize):
            size.setWidth(image.width())
            size.setHeight(image.height())
        return image


class IconThemeListView(QWidget):
    """``QQuickWidget`` host: model, theme palette and empty hint."""

    def __init__(self, model: IconThemeListModel, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._quick = QQuickWidget(self)
        self._quick.setResizeMode(QQuickWidget.ResizeMode.SizeRootObjectToView)
        engine = self._quick.engine()
        engine.addImageProvider("icontheme", IconThemeIconProvider())
        context = engine.rootContext()
        context.setContextProperty("iconThemeModel", model)
        self._icon_version = 0
        context.setContextProperty("iconVersion", self._icon_version)
        context.setContextProperty("emptyHint", "")
        context.setContextProperty("themePalette", self._palette())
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
        context = self._quick.engine().rootContext()
        context.setContextProperty("themePalette", self._palette())
        self.bump_icons()
        self._apply_clear_color()

    def bump_icons(self) -> None:
        """Drop the image provider's URL cache after the themes change."""
        self._icon_version += 1
        self._quick.engine().rootContext().setContextProperty(
            "iconVersion", self._icon_version)

    def set_empty_hint(self, text: str) -> None:
        self._quick.engine().rootContext().setContextProperty("emptyHint", text)

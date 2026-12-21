"""QML views for the Icon Themes page.

The page content (hint, action buttons, virtualized theme list) is drawn by
``src/gui/qml/icon_themes_page.qml`` from an :class:`IconThemeListModel`.
Every behavior (theme store, icon-pack import, add dialog, app list export,
delete, reset) stays in Python in ``src/gui/ios/icon_themes.py``; this module
owns the ``QQuickWidget`` plumbing, the shared theme palette and the image
provider.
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
    QObject,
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


def qml_url(name: str) -> QUrl:
    """Resolve a QML file under ``src/gui/qml`` (frozen builds unpack to _MEIPASS)."""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        path = os.path.join(base, "src", "gui", "qml", name)
    else:
        path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "qml", name)
    return QUrl.fromLocalFile(path)


def theme_palette() -> dict:
    """Color slots shared by every Icon Themes QML view."""
    colors = ColorThemeManager.instance().colors
    return {
        "bg": colors.bg_primary,
        "elevated": colors.bg_elevated,
        "card": colors.bg_secondary,
        "chip": colors.bg_tertiary,
        "input": colors.bg_input,
        "text": colors.text_primary,
        "muted": colors.text_secondary,
        "border": colors.border,
        "surfaceHover": colors.surface_hover,
        "error": colors.error,
        "accent": colors.accent,
        "accentHover": colors.accent_hover,
        "onAccent": colors.text_inverse,
        "track": colors.bg_tertiary,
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
    """Theme images (``image://icontheme/<bundle id>``).

    Only QImage work happens here: ``requestImage`` may run on Qt's pixmap
    reader thread, where QPixmap/QPainter-on-QPixmap is not allowed.
    """

    def __init__(self):
        super().__init__(QQuickImageProvider.Image)

    def requestImage(self, image_id, size, requested_size=None):
        name = urllib.parse.unquote(str(image_id).split("?")[0])
        image = QImage()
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


class IconThemesController(QObject):
    """QML-facing actions of the Icon Themes page."""

    def __init__(self, page, parent=None):
        super().__init__(parent)
        self._page = page

    @Slot()
    def addIcon(self) -> None:
        self._page.show_add_icon_dialog()

    @Slot()
    def downloadPacks(self) -> None:
        self._page.show_download_packs()

    @Slot()
    def appsOnIphone(self) -> None:
        self._page.show_app_list_export()


class IconThemesView(QWidget):
    """``QQuickWidget`` host: theme list model, controller and page texts."""

    def __init__(self, model: IconThemeListModel,
                 controller: IconThemesController, texts: dict, parent=None):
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
        context.setContextProperty("iconThemesController", controller)
        context.setContextProperty("iconVersion", 0)
        context.setContextProperty("emptyHint", "")
        context.setContextProperty("themePalette", theme_palette())
        for key, value in texts.items():
            context.setContextProperty(key, value)
        self._quick.setSource(qml_url("icon_themes_page.qml"))
        layout.addWidget(self._quick)
        self._apply_clear_color()

    def _apply_clear_color(self) -> None:
        self._quick.setClearColor(
            QColor(ColorThemeManager.instance().colors.bg_primary))

    def set_empty_hint(self, text: str) -> None:
        self._quick.engine().rootContext().setContextProperty("emptyHint", text)

    def apply_theme(self) -> None:
        self._quick.engine().rootContext().setContextProperty(
            "themePalette", theme_palette())
        self._apply_clear_color()
        self.bump_icons()

    def bump_icons(self) -> None:
        """Drop the image provider's URL cache after the themes change."""
        self._icon_version = getattr(self, "_icon_version", 0) + 1
        self._quick.engine().rootContext().setContextProperty(
            "iconVersion", self._icon_version)

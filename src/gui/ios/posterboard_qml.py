"""QML-rendered Tendies list of the PosterBoard page.

The page used to build one Qt card (thumbnail, name, caption, Convert switch,
Check/preview/delete buttons) per installed ``.tendies`` wallpaper. It now
feeds a :class:`TendieListModel` into ``src/gui/qml/posterboard_tendies.qml``,
so only the rows on screen exist. Every behavior (conversion preference,
package validation, lock-screen preview, delete, import, download) stays in
Python in ``src/gui/ios/posterboard.py``.
"""
# QML-MIGRATION (host to be rewritten): content is QML; the QtWidgets host/chrome -> QtQuick/QML. See docs/QML_MIGRATION.md.


from __future__ import annotations

import os
import sys
import urllib.parse

from PySide6.QtCore import (
    QAbstractListModel,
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
ROW_FILE = Qt.ItemDataRole.UserRole + 1
ROW_NAME = Qt.ItemDataRole.UserRole + 2
ROW_CAPTION = Qt.ItemDataRole.UserRole + 3
ROW_CONVERT_VISIBLE = Qt.ItemDataRole.UserRole + 4
ROW_CONVERT_CHECKED = Qt.ItemDataRole.UserRole + 5

_ROLE_NAMES = {
    int(ROW_FILE): b"rowFile",
    int(ROW_NAME): b"rowName",
    int(ROW_CAPTION): b"rowCaption",
    int(ROW_CONVERT_VISIBLE): b"rowConvertVisible",
    int(ROW_CONVERT_CHECKED): b"rowConvertChecked",
}


class TendieItem:
    """One row of the Tendies list."""

    __slots__ = ("tendie", "name", "caption", "convert_visible", "convert_checked")

    def __init__(self, tendie, name="", caption="", convert_visible=False,
                 convert_checked=True):
        self.tendie = tendie
        self.name = name
        self.caption = caption
        self.convert_visible = convert_visible
        self.convert_checked = convert_checked

    def value_for(self, role: int):
        if role == ROW_FILE:
            return self.name
        if role == ROW_NAME:
            return self.name
        if role == ROW_CAPTION:
            return self.caption
        if role == ROW_CONVERT_VISIBLE:
            return self.convert_visible
        if role == ROW_CONVERT_CHECKED:
            return self.convert_checked
        return None


def _qml_path() -> str:
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return os.path.join(base, "src", "gui", "qml", "posterboard_tendies.qml")
    return os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "qml", "posterboard_tendies.qml")


class TendieListModel(QAbstractListModel):
    """One row per installed wallpaper; actions call back into the page."""

    def __init__(self, owner, parent=None):
        super().__init__(parent)
        self._owner = owner
        self._items: list[TendieItem] = []

    # ---------- Qt model API ----------

    def roleNames(self):
        return _ROLE_NAMES

    def rowCount(self, parent=QModelIndex()):
        if parent.isValid():
            return 0
        return len(self._items)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or not 0 <= index.row() < len(self._items):
            return None
        return self._items[index.row()].value_for(int(role))

    # ---------- filling ----------

    def set_items(self, items: list[TendieItem]) -> None:
        self.beginResetModel()
        self._items = list(items)
        self.endResetModel()

    def refresh_all(self) -> None:
        if self._items:
            self.dataChanged.emit(self.index(0, 0),
                                  self.index(len(self._items) - 1, 0))

    def item_at(self, index: int):
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    # ---------- actions called from QML ----------

    @Slot(int, bool)
    def convert(self, index: int, checked: bool) -> None:
        item = self.item_at(index)
        if item is None:
            return
        self._owner.on_tendie_convert(item, checked)
        item.convert_checked = checked
        item.caption = self._owner.tendie_caption(item.tendie)
        row = self.index(index, 0)
        self.dataChanged.emit(row, row)

    @Slot(int)
    def preview(self, index: int) -> None:
        item = self.item_at(index)
        if item is not None:
            self._owner._show_tendie_preview(item.tendie)

    @Slot(int)
    def check(self, index: int) -> None:
        item = self.item_at(index)
        if item is not None:
            self._owner._validate_package(item.tendie.path)

    @Slot(int)
    def remove(self, index: int) -> None:
        item = self.item_at(index)
        if item is not None:
            self._owner._delete_tendie(item.tendie)

    @Slot()
    def downloadWallpapers(self) -> None:
        self._owner.open_wallpaper_downloader()

    @Slot()
    def importFiles(self) -> None:
        self._owner.show_add_tendies_dialog()


class TendieIconProvider(QQuickImageProvider):
    """Tinted action icons and the cached preview of each wallpaper."""

    def __init__(self):
        super().__init__(QQuickImageProvider.Image)

    def requestImage(self, image_id, size, requested_size=None):
        from src.gui.theme import theme_pixmap

        name = urllib.parse.unquote(str(image_id).split("?")[0])
        colors = ColorThemeManager.instance().colors
        image = QImage()
        if name in ("wallpaper", "trash"):
            path = ":/icon/wallpaper.svg" if name == "wallpaper" else ":/icon/trash.svg"
            color = colors.accent if name == "wallpaper" else colors.error
            try:
                image = theme_pixmap(path, color, 18, 1.0).toImage()
            except Exception:
                image = QImage()
        else:
            image = self._preview(name)
        if image.isNull():
            image = QImage(1, 1, QImage.Format.Format_ARGB32)
            image.fill(Qt.GlobalColor.transparent)
        if isinstance(size, QSize):
            size.setWidth(image.width())
            size.setHeight(image.height())
        return image

    def _preview(self, name: str) -> QImage:
        try:
            from src.controllers.wallpaper_api import (
                cached_preview_path,
                find_wallpaper_by_name,
            )
            wallpaper = find_wallpaper_by_name(name)
            if wallpaper is None:
                return QImage()
            path = cached_preview_path(wallpaper.preview_url)
        except Exception:
            return QImage()
        if not os.path.isfile(path):
            return QImage()
        return QImage(path)


class TendieListView(QWidget):
    """``QQuickWidget`` host: model, theme palette and the card texts."""

    def __init__(self, model: TendieListModel, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.model = model
        self._quick = QQuickWidget(self)
        self._quick.setResizeMode(QQuickWidget.ResizeMode.SizeRootObjectToView)
        engine = self._quick.engine()
        engine.addImageProvider("pbwall", TendieIconProvider())
        context = engine.rootContext()
        context.setContextProperty("tendieModel", model)
        self._icon_version = 0
        context.setContextProperty("iconVersion", self._icon_version)
        context.setContextProperty("themePalette", self._palette())
        for key in ("downloadTitle", "downloadSubtitle", "importTitle",
                    "importSubtitle", "convertLabel", "checkLabel"):
            context.setContextProperty(key, "")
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
            "onAccent": colors.text_inverse,
        }

    def _apply_clear_color(self) -> None:
        self._quick.setClearColor(QColor(ColorThemeManager.instance().colors.bg_primary))

    def apply_theme(self) -> None:
        context = self._quick.engine().rootContext()
        context.setContextProperty("themePalette", self._palette())
        self.bump_icons()
        self._apply_clear_color()

    def bump_icons(self) -> None:
        """Drop the image provider's URL cache after previews or theme change."""
        self._icon_version += 1
        self._quick.engine().rootContext().setContextProperty(
            "iconVersion", self._icon_version)

    def set_texts(self, *, download_title, download_subtitle, import_title,
                  import_subtitle, convert_label, check_label) -> None:
        context = self._quick.engine().rootContext()
        context.setContextProperty("downloadTitle", download_title)
        context.setContextProperty("downloadSubtitle", download_subtitle)
        context.setContextProperty("importTitle", import_title)
        context.setContextProperty("importSubtitle", import_subtitle)
        context.setContextProperty("convertLabel", convert_label)
        context.setContextProperty("checkLabel", check_label)

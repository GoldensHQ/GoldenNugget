"""Row model for the QML tweaks list.

The Tweaks page renders ~350 rows. Building one QWidget card per row made the
page slow to open and to filter; this model feeds a QML ``ListView`` that
reuses its delegates, so only the rows on screen exist.

Every row is a plain object with the small set of values the delegate needs.
The row objects are shared with :class:`QmlTweaksContent`, which owns the
behavior (saving the switch, dialogs, favorites) and updates the row here.
"""

from __future__ import annotations

from PySide6.QtCore import (
    Property,
    QAbstractListModel,
    QModelIndex,
    QSize,
    Qt,
    Signal,
    Slot,
)
from PySide6.QtQuick import QQuickImageProvider

HEADER = 0
TWEAK = 1

# Role ids (kept int for PySide6's roleNames()).
ROW_TYPE = Qt.ItemDataRole.UserRole + 1
TITLE = Qt.ItemDataRole.UserRole + 2
SUBTITLE = Qt.ItemDataRole.UserRole + 3
VALUE = Qt.ItemDataRole.UserRole + 4
CHECKED = Qt.ItemDataRole.UserRole + 5
ROW_ENABLED = Qt.ItemDataRole.UserRole + 6
FAVORITE = Qt.ItemDataRole.UserRole + 7
ROW_NEW = Qt.ItemDataRole.UserRole + 8
EDITABLE = Qt.ItemDataRole.UserRole + 9

_ROLE_NAMES = {
    int(ROW_TYPE): b"rowType",
    int(TITLE): b"rowTitle",
    int(SUBTITLE): b"rowSubtitle",
    int(VALUE): b"rowValue",
    int(CHECKED): b"rowChecked",
    int(ROW_ENABLED): b"rowEnabled",
    int(FAVORITE): b"rowFavorite",
    int(ROW_NEW): b"rowNew",
    int(EDITABLE): b"rowEditable",
}


class TweakRow:
    """One list row: a category header or a tweak card."""

    __slots__ = ("kind", "category", "tweak_id", "title", "subtitle", "value",
                 "checked", "enabled", "available", "favorite", "new",
                 "editable", "search")

    def __init__(self, kind, category="", tweak_id=None, title="", subtitle="",
                 value="", checked=False, enabled=True, available=True,
                 favorite=False, new=False, editable=False, search=""):
        self.kind = kind
        self.category = category
        self.tweak_id = tweak_id
        self.title = title
        self.subtitle = subtitle
        self.value = value
        self.checked = checked
        self.enabled = enabled
        self.available = available
        self.favorite = favorite
        self.new = new
        self.editable = editable
        self.search = search

    def value_for(self, role: int):
        if role == ROW_TYPE:
            return self.kind
        if role == TITLE:
            return self.title
        if role == SUBTITLE:
            return self.subtitle
        if role == VALUE:
            return self.value
        if role == CHECKED:
            return self.checked
        if role == ROW_ENABLED:
            return self.enabled
        if role == FAVORITE:
            return self.favorite
        if role == ROW_NEW:
            return self.new
        if role == EDITABLE:
            return self.editable
        return None


class TweakListModel(QAbstractListModel):
    """Visible rows only; filtering rebuilds this list, not the widgets."""

    wholeCardToggleChanged = Signal()

    def __init__(self, owner, parent=None):
        super().__init__(parent)
        self._owner = owner
        self._all: list[TweakRow] = []
        self._visible: list[TweakRow] = []
        self._query = ""
        self._mode = "all"
        self._whole_card_toggle = False

    def _get_whole_card_toggle(self):
        return self._whole_card_toggle

    def _set_whole_card_toggle(self, value):
        value = bool(value)
        if value != self._whole_card_toggle:
            self._whole_card_toggle = value
            self.wholeCardToggleChanged.emit()

    wholeCardToggle = Property(bool, _get_whole_card_toggle, _set_whole_card_toggle,
                               notify=wholeCardToggleChanged)

    # ---------- Qt model API ----------

    def roleNames(self):
        return _ROLE_NAMES

    def rowCount(self, parent=QModelIndex()):
        if parent.isValid():
            return 0
        return len(self._visible)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or not 0 <= index.row() < len(self._visible):
            return None
        return self._visible[index.row()].value_for(int(role))

    # ---------- filling ----------

    def set_rows(self, rows: list[TweakRow]) -> None:
        self._all = rows
        self._rebuild_visible()

    def set_filter(self, query: str, mode: str) -> None:
        query = (query or "").casefold().strip()
        mode = mode or "all"
        if query == self._query and mode == self._mode:
            # Same filter: a reset model would tear down every delegate for
            # nothing (a favourite toggle re-applies an unchanged filter).
            return
        self._query = query
        self._mode = mode
        self._rebuild_visible()

    def _row_visible(self, row: TweakRow) -> bool:
        if row.kind != TWEAK:
            return True
        if not row.available:
            return False
        allowed = getattr(self._owner, "row_allowed", None)
        if allowed is not None and not allowed(row):
            return False
        if self._mode == "enabled" and not row.checked:
            return False
        if self._mode == "disabled" and row.checked:
            return False
        if self._mode == "favorites" and not row.favorite:
            return False
        if self._query:
            for word in self._query.split():
                if word not in row.search:
                    return False
        return True

    def _rebuild_visible(self) -> None:
        self.beginResetModel()
        visible = []
        pending = None
        for row in self._all:
            if row.kind == HEADER:
                pending = row
                continue
            if not self._row_visible(row):
                continue
            if pending is not None:
                visible.append(pending)
                pending = None
            visible.append(row)
        self._visible = visible
        self.endResetModel()

    # ---------- updates after an action ----------

    def refresh_row(self, row: TweakRow) -> None:
        for position, candidate in enumerate(self._visible):
            if candidate is row:
                index = self.index(position, 0)
                self.dataChanged.emit(index, index)
                return

    def refresh_all(self) -> None:
        if self._visible:
            self.dataChanged.emit(self.index(0, 0),
                                  self.index(len(self._visible) - 1, 0))

    def rows(self) -> list[TweakRow]:
        return self._visible

    def row_at(self, index: int):
        if 0 <= index < len(self._visible):
            return self._visible[index]
        return None

    # ---------- actions called from QML ----------

    @Slot(int, bool)
    def toggle(self, index: int, checked: bool) -> None:
        row = self.row_at(index)
        if row is not None and row.kind == TWEAK:
            self._owner.on_row_toggled(row, checked)

    @Slot(int)
    def favorite(self, index: int) -> None:
        row = self.row_at(index)
        if row is not None and row.kind == TWEAK:
            self._owner.on_row_favorite(row)

    @Slot(int)
    def info(self, index: int) -> None:
        row = self.row_at(index)
        if row is not None and row.kind == TWEAK:
            self._owner.on_row_info(row)

    @Slot(int)
    def edit(self, index: int) -> None:
        row = self.row_at(index)
        if row is not None and row.kind == TWEAK:
            self._owner.on_row_edit(row)


class TweakIconProvider(QQuickImageProvider):
    """Theme-tinted icons for the QML rows (star, favourite star, info)."""

    def __init__(self):
        super().__init__(QQuickImageProvider.Image)

    def requestImage(self, image_id, size, requested_size=None):
        from src.gui.theme import ColorThemeManager, theme_pixmap

        name = str(image_id).split("?")[0]
        colors = ColorThemeManager.instance().colors
        icons = {
            "star": (":/icon/star.svg", colors.text_secondary),
            "star-fill": (":/icon/star-fill.svg", "#d6b967"),
            "info": (":/icon/questionmark.circle.svg", colors.text_secondary),
        }
        path, color = icons.get(name, icons["info"])
        try:
            image = theme_pixmap(path, color, 20, 1.0).toImage()
        except Exception:
            image = theme_pixmap(":/icon/star.svg", color, 20, 1.0).toImage()
        if isinstance(size, QSize):
            size.setWidth(image.width())
            size.setHeight(image.height())
        return image

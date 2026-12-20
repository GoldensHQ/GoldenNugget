"""Row model for the QML-drawn control pages (Daemons, Status Bar).

The Tweaks page renders its ~350 rows with a QML ``ListView`` that recycles a
dozen delegates (see ``tweaks_model``/``tweak_list.qml``). The Daemons and
Status Bar pages use the same idea with their own, smaller model: one row is
either a category header, a control card (title, description, optional value
chip, favorite/info actions and a switch) or a plain note.

Behaviour stays in Python: the page answers the QML ``toggle``/``favorite``/
``info``/``edit`` calls through :class:`ControlListModel`, then updates the row
and asks the model to repaint it.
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
CONTROL = 1
NOTE = 2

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
SHOW_FAVORITE = Qt.ItemDataRole.UserRole + 10
SHOW_INFO = Qt.ItemDataRole.UserRole + 11
SHOW_EDIT = Qt.ItemDataRole.UserRole + 12
SHOW_TOGGLE = Qt.ItemDataRole.UserRole + 13
NOTE_TEXT = Qt.ItemDataRole.UserRole + 14
NOTE_ERROR = Qt.ItemDataRole.UserRole + 15
ROW_KEY = Qt.ItemDataRole.UserRole + 16
CATEGORY = Qt.ItemDataRole.UserRole + 17
CHIP_ENABLED = Qt.ItemDataRole.UserRole + 18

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
    int(SHOW_FAVORITE): b"showFavorite",
    int(SHOW_INFO): b"showInfo",
    int(SHOW_EDIT): b"showEdit",
    int(SHOW_TOGGLE): b"showToggle",
    int(NOTE_TEXT): b"rowNote",
    int(NOTE_ERROR): b"noteError",
    int(ROW_KEY): b"rowKey",
    int(CATEGORY): b"rowCategory",
    int(CHIP_ENABLED): b"chipEnabled",
}


class ControlRow:
    """One list row: a category header, a control card or a note."""

    __slots__ = ("kind", "category", "title", "subtitle", "value", "checked",
                 "enabled", "available", "favorite", "new", "editable",
                 "show_favorite", "show_info", "show_edit", "show_toggle",
                 "note", "note_error", "key", "search", "payload",
                 "chip_enabled")

    def __init__(self, kind, category="", title="", subtitle="", value="",
                 checked=False, enabled=True, available=True, favorite=False,
                 new=False, editable=False, show_favorite=False,
                 show_info=False, show_edit=False, show_toggle=False,
                 note="", note_error=False, key="", search="", payload=None,
                 chip_enabled=True):
        self.kind = kind
        self.category = category
        self.title = title
        self.subtitle = subtitle
        self.value = value
        self.checked = checked
        self.enabled = enabled
        self.available = available
        self.favorite = favorite
        self.new = new
        self.editable = editable
        self.show_favorite = show_favorite
        self.show_info = show_info
        self.show_edit = show_edit
        self.show_toggle = show_toggle
        self.note = note
        self.note_error = note_error
        self.key = key
        self.search = search
        self.payload = payload
        self.chip_enabled = chip_enabled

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
        if role == SHOW_FAVORITE:
            return self.show_favorite
        if role == SHOW_INFO:
            return self.show_info
        if role == SHOW_EDIT:
            return self.show_edit
        if role == SHOW_TOGGLE:
            return self.show_toggle
        if role == NOTE_TEXT:
            return self.note
        if role == NOTE_ERROR:
            return self.note_error
        if role == ROW_KEY:
            return self.key
        if role == CATEGORY:
            return self.category
        if role == CHIP_ENABLED:
            return self.chip_enabled
        return None


class ControlListModel(QAbstractListModel):
    """Visible rows only; filtering rebuilds this list, not the widgets."""

    wholeCardToggleChanged = Signal()

    def __init__(self, owner, parent=None):
        super().__init__(parent)
        self._owner = owner
        self._all: list[ControlRow] = []
        self._visible: list[ControlRow] = []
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

    def set_rows(self, rows: list[ControlRow]) -> None:
        self._all = rows
        self._rebuild_visible()

    def set_filter(self, query: str, mode: str) -> None:
        query = (query or "").casefold().strip()
        mode = mode or "all"
        if query == self._query and mode == self._mode:
            return
        self._query = query
        self._mode = mode
        self._rebuild_visible()

    def _row_visible(self, row: ControlRow) -> bool:
        if row.kind != CONTROL:
            return True
        if not row.available:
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
        pending_note = None
        for row in self._all:
            if row.kind == HEADER:
                pending = row
                pending_note = None
                continue
            if row.kind == NOTE:
                pending_note = row
                continue
            if not self._row_visible(row):
                continue
            if pending is not None:
                visible.append(pending)
                pending = None
            if pending_note is not None:
                visible.append(pending_note)
                pending_note = None
            visible.append(row)
        if pending_note is not None and visible:
            visible.append(pending_note)
        self._visible = visible
        self.endResetModel()

    # ---------- updates after an action ----------

    def refresh_row(self, row: ControlRow) -> None:
        for position, candidate in enumerate(self._visible):
            if candidate is row:
                index = self.index(position, 0)
                self.dataChanged.emit(index, index)
                return

    def refresh_all(self) -> None:
        if self._visible:
            self.dataChanged.emit(self.index(0, 0),
                                  self.index(len(self._visible) - 1, 0))

    def rows(self) -> list[ControlRow]:
        return self._visible

    def row_at(self, index: int):
        if 0 <= index < len(self._visible):
            return self._visible[index]
        return None

    def row_for_key(self, key: str):
        for row in self._visible:
            if row.key == key:
                return row
        return None

    # ---------- actions called from QML ----------

    @Slot(int, bool)
    def toggle(self, index: int, checked: bool) -> None:
        row = self.row_at(index)
        if row is not None and row.kind == CONTROL:
            self._owner.on_row_toggled(row, checked)

    @Slot(int)
    def favorite(self, index: int) -> None:
        row = self.row_at(index)
        if row is not None and row.kind == CONTROL:
            self._owner.on_row_favorite(row)

    @Slot(int)
    def info(self, index: int) -> None:
        row = self.row_at(index)
        if row is not None and row.kind == CONTROL:
            self._owner.on_row_info(row)

    @Slot(int)
    def edit(self, index: int) -> None:
        row = self.row_at(index)
        if row is not None and row.kind == CONTROL:
            self._owner.on_row_edit(row)


class ControlIconProvider(QQuickImageProvider):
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

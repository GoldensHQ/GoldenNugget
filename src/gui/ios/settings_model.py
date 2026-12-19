"""Row model for the QML-drawn Settings page.

The Settings page used to build one Qt widget per row (section headers,
switches, action buttons, combo boxes, lists) inside a ``QScrollArea``. It now
feeds this model into ``src/gui/qml/settings_list.qml``, so only the rows on
screen exist and the page can be filtered by the search field.

Behaviour stays in Python: the page answers the QML ``toggle``/``activate``/
``button``/``selectOption``/``selectItem``/``textChanged`` calls, updates the
row and asks the model to repaint it.
"""

from __future__ import annotations

from PySide6.QtCore import Property, QAbstractListModel, QModelIndex, Qt, Signal

# Row kinds.
SECTION = 0     # section header
SWITCH = 1      # title/subtitle + switch
ACTION = 2      # tappable row (opens a page or runs an action)
VALUE = 3       # title + value, optional mini buttons
COMBO = 4       # title + option picker
ACCENT = 5      # title + accent colour circles
BUTTONS = 6     # title/subtitle + mini buttons
LIST = 7        # title + selectable items + mini buttons
COLLAPSE = 8    # expandable section header (Advanced)
NOTE = 9        # plain text
TEXTFIELD = 10  # title + free text input

# Role ids (kept int for PySide6's roleNames()).
ROW_TYPE = Qt.ItemDataRole.UserRole + 1
ROW_KEY = Qt.ItemDataRole.UserRole + 2
ROW_TITLE = Qt.ItemDataRole.UserRole + 3
ROW_SUBTITLE = Qt.ItemDataRole.UserRole + 4
ROW_VALUE = Qt.ItemDataRole.UserRole + 5
ROW_CHECKED = Qt.ItemDataRole.UserRole + 6
ROW_ENABLED = Qt.ItemDataRole.UserRole + 7
ROW_OPTIONS = Qt.ItemDataRole.UserRole + 8
ROW_ITEMS = Qt.ItemDataRole.UserRole + 9
ROW_BUTTONS = Qt.ItemDataRole.UserRole + 10
ROW_COLORS = Qt.ItemDataRole.UserRole + 11
ROW_EXPANDED = Qt.ItemDataRole.UserRole + 12
ROW_OWNER = Qt.ItemDataRole.UserRole + 13
ROW_SELECTED = Qt.ItemDataRole.UserRole + 14

_ROLE_NAMES = {
    int(ROW_TYPE): b"rowType",
    int(ROW_KEY): b"rowKey",
    int(ROW_TITLE): b"rowTitle",
    int(ROW_SUBTITLE): b"rowSubtitle",
    int(ROW_VALUE): b"rowValue",
    int(ROW_CHECKED): b"rowChecked",
    int(ROW_ENABLED): b"rowEnabled",
    int(ROW_OPTIONS): b"rowOptions",
    int(ROW_ITEMS): b"rowItems",
    int(ROW_BUTTONS): b"rowButtons",
    int(ROW_COLORS): b"rowColors",
    int(ROW_EXPANDED): b"rowExpanded",
    int(ROW_OWNER): b"rowOwner",
    int(ROW_SELECTED): b"rowSelected",
}


class SettingsRow:
    """One row of the Settings list."""

    __slots__ = ("kind", "key", "title", "subtitle", "value", "checked",
                 "enabled", "options", "items", "buttons", "colors",
                 "expanded", "owner", "search", "selected", "payload")

    def __init__(self, kind, key="", title="", subtitle="", value="",
                 checked=False, enabled=True, options=None, items=None,
                 buttons=None, colors=None, expanded=False, owner="",
                 search="", selected=-1, payload=None):
        self.kind = kind
        self.key = key
        self.title = title
        self.subtitle = subtitle
        self.value = value
        self.checked = checked
        self.enabled = enabled
        self.options = list(options or [])
        self.items = list(items or [])
        self.buttons = list(buttons or [])
        self.colors = list(colors or [])
        self.expanded = expanded
        self.owner = owner
        self.selected = selected
        self.payload = payload
        self.search = (search or " ".join(
            str(part) for part in (title, subtitle, value,
                                  *self.options, *self.items, *self.buttons)
            if part)).casefold()

    def value_for(self, role: int):
        if role == ROW_TYPE:
            return self.kind
        if role == ROW_KEY:
            return self.key
        if role == ROW_TITLE:
            return self.title
        if role == ROW_SUBTITLE:
            return self.subtitle
        if role == ROW_VALUE:
            return self.value
        if role == ROW_CHECKED:
            return self.checked
        if role == ROW_ENABLED:
            return self.enabled
        if role == ROW_OPTIONS:
            return self.options
        if role == ROW_ITEMS:
            return self.items
        if role == ROW_BUTTONS:
            return self.buttons
        if role == ROW_COLORS:
            return self.colors
        if role == ROW_EXPANDED:
            return self.expanded
        if role == ROW_OWNER:
            return self.owner
        if role == ROW_SELECTED:
            return self.selected
        return None


class SettingsListModel(QAbstractListModel):
    """All Settings rows, filtered by the search field and the Advanced state."""

    searchingChanged = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._all: list[SettingsRow] = []
        self._visible: list[SettingsRow] = []
        self._by_key: dict[str, SettingsRow] = {}
        self._query = ""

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
        row = self._visible[index.row()]
        if role == ROW_EXPANDED and self._query and row.kind == COLLAPSE:
            # While searching the Advanced body is shown regardless of the
            # persisted state (the old page expanded the section for the
            # duration of the search and restored it afterwards).
            return True
        return row.value_for(int(role))

    # ---------- filling ----------

    def set_rows(self, rows: list[SettingsRow]) -> None:
        self._all = list(rows)
        self._by_key = {row.key: row for row in self._all if row.key}
        self._rebuild_visible()

    def append_rows(self, rows: list[SettingsRow]) -> None:
        self._all.extend(rows)
        for row in rows:
            if row.key:
                self._by_key[row.key] = row
        self._rebuild_visible()

    def remove_row(self, key: str) -> None:
        row = self._by_key.pop(key, None)
        if row is None:
            return
        try:
            self._all.remove(row)
        except ValueError:
            return
        self._rebuild_visible()

    def set_filter(self, query: str) -> None:
        query = (query or "").casefold().strip()
        if query == self._query:
            return
        self._query = query
        self._rebuild_visible()
        self.searchingChanged.emit()

    def _get_searching(self) -> bool:
        return bool(self._query)

    searching = Property(bool, _get_searching, notify=searchingChanged)

    def set_expanded(self, key: str, expanded: bool) -> None:
        row = self._by_key.get(key)
        if row is None or row.expanded == bool(expanded):
            return
        row.expanded = bool(expanded)
        if not self._query:
            self._rebuild_visible()
        else:
            self.refresh_row(row)

    def _matches(self, row: SettingsRow) -> bool:
        return all(word in row.search for word in self._query.split())

    def _rebuild_visible(self) -> None:
        self.beginResetModel()
        try:
            self._visible = self._compute_visible()
        finally:
            self.endResetModel()

    def _compute_visible(self) -> list[SettingsRow]:
        if not self._query:
            visible = []
            for row in self._all:
                if row.owner:
                    owner = self._by_key.get(row.owner)
                    if owner is not None and not owner.expanded:
                        continue
                visible.append(row)
            return visible

        own = [self._matches(row) for row in self._all]
        positions = {}
        for index, row in enumerate(self._all):
            if row.key:
                positions[row.key] = index

        # Which section every row belongs to (the header row itself included).
        section_of: list[int] = []
        current = -1
        for row in self._all:
            if row.kind == SECTION:
                current = len(section_of)
            section_of.append(current)

        keep = list(own)
        # A collapse header stays when any row it owns matches.
        for index, row in enumerate(self._all):
            if row.owner and own[index]:
                owner_index = positions.get(row.owner)
                if owner_index is not None:
                    keep[owner_index] = True
        # A section stays when any row in it stays. A collapse header is
        # skipped: it groups rows of its own and would otherwise keep the
        # section it happens to sit in alive for an unrelated match.
        for index, row in enumerate(self._all):
            section = section_of[index]
            if section >= 0 and keep[index] and row.kind != COLLAPSE:
                keep[section] = True
        # A section header matching shows every row below it.
        for index, row in enumerate(self._all):
            section = section_of[index]
            if section >= 0 and own[section]:
                keep[index] = True
        # Rows owned by a matching collapse header are shown too.
        for index, row in enumerate(self._all):
            if not row.owner:
                continue
            owner_index = positions.get(row.owner)
            if owner_index is not None and own[owner_index]:
                keep[index] = True
        return [row for row, shown in zip(self._all, keep) if shown]

    # ---------- updates after an action ----------

    def refresh_row(self, row: SettingsRow) -> None:
        for position, candidate in enumerate(self._visible):
            if candidate is row:
                index = self.index(position, 0)
                self.dataChanged.emit(index, index)
                return

    def refresh_key(self, key: str) -> None:
        row = self._by_key.get(key)
        if row is not None:
            self.refresh_row(row)

    def refresh_all(self) -> None:
        if self._visible:
            self.dataChanged.emit(self.index(0, 0),
                                  self.index(len(self._visible) - 1, 0))

    # ---------- lookup ----------

    def rows(self) -> list[SettingsRow]:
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

    def all_rows(self) -> list[SettingsRow]:
        return list(self._all)

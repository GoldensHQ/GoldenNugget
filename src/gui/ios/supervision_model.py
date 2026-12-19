"""Row model for the QML-drawn Supervision page.

The page is a short list (intro, section header, the supervision switch and
the organization-name row), drawn by ``src/gui/qml/supervision_list.qml``.

Behaviour stays in ``src/gui/ios/supervision.py``: the QML controller calls
back into the page, which persists the preference and refreshes the rows whose
enabled state depends on Skip Setup / Supervision.
"""

from __future__ import annotations

from PySide6.QtCore import QAbstractListModel, QModelIndex, Qt

# Row kinds.
SECTION = 0  # section header
NOTE = 1     # plain caption
SWITCH = 2   # title + switch
VALUE = 3    # title + current value + mini buttons

# Role ids (kept int for PySide6's roleNames()).
ROW_TYPE = Qt.ItemDataRole.UserRole + 1
ROW_KEY = Qt.ItemDataRole.UserRole + 2
ROW_TITLE = Qt.ItemDataRole.UserRole + 3
ROW_VALUE = Qt.ItemDataRole.UserRole + 4
ROW_CHECKED = Qt.ItemDataRole.UserRole + 5
ROW_ENABLED = Qt.ItemDataRole.UserRole + 6
ROW_BUTTONS = Qt.ItemDataRole.UserRole + 7

_ROLE_NAMES = {
    int(ROW_TYPE): b"rowType",
    int(ROW_KEY): b"rowKey",
    int(ROW_TITLE): b"rowTitle",
    int(ROW_VALUE): b"rowValue",
    int(ROW_CHECKED): b"rowChecked",
    int(ROW_ENABLED): b"rowEnabled",
    int(ROW_BUTTONS): b"rowButtons",
}


class SupervisionRow:
    """One row of the Supervision list."""

    __slots__ = ("kind", "key", "title", "value", "checked", "enabled",
                 "buttons")

    def __init__(self, kind, key="", title="", value="", checked=False,
                 enabled=True, buttons=None):
        self.kind = kind
        self.key = key
        self.title = title
        self.value = value
        self.checked = checked
        self.enabled = enabled
        self.buttons = list(buttons or [])

    def value_for(self, role: int):
        if role == ROW_TYPE:
            return self.kind
        if role == ROW_KEY:
            return self.key
        if role == ROW_TITLE:
            return self.title
        if role == ROW_VALUE:
            return self.value
        if role == ROW_CHECKED:
            return self.checked
        if role == ROW_ENABLED:
            return self.enabled
        if role == ROW_BUTTONS:
            return self.buttons
        return None


class SupervisionListModel(QAbstractListModel):
    """The Supervision page rows."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows: list[SupervisionRow] = []
        self._by_key: dict[str, SupervisionRow] = {}

    # ---------- Qt model API ----------

    def roleNames(self):
        return _ROLE_NAMES

    def rowCount(self, parent=QModelIndex()):
        if parent.isValid():
            return 0
        return len(self._rows)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or not 0 <= index.row() < len(self._rows):
            return None
        return self._rows[index.row()].value_for(int(role))

    # ---------- filling ----------

    def set_rows(self, rows: list[SupervisionRow]) -> None:
        self.beginResetModel()
        try:
            self._rows = list(rows)
            self._by_key = {row.key: row for row in self._rows if row.key}
        finally:
            self.endResetModel()

    # ---------- updates after an action ----------

    def refresh_row(self, row: SupervisionRow) -> None:
        for position, candidate in enumerate(self._rows):
            if candidate is row:
                index = self.index(position, 0)
                self.dataChanged.emit(index, index)
                return

    # ---------- lookup ----------

    def row_for_key(self, key: str):
        return self._by_key.get(key)

    def rows(self) -> list[SupervisionRow]:
        return list(self._rows)

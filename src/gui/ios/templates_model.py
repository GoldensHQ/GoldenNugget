"""Row model for the QML-drawn Templates (community tweaks) page.

The page used to build a Qt card per template (header, previews, banner,
option editors, community tweak switches) inside a ``QScrollArea``. It now
feeds this flat model into ``src/gui/qml/template_list.qml``, so only the rows
on screen exist.

Behaviour stays in ``src/gui/ios/templates.py``: the QML controller calls back
into the page, which mutates the template/option/tweak objects and asks this
model to refresh (or rebuild) the affected rows.
"""

from __future__ import annotations

from PySide6.QtCore import QAbstractListModel, QModelIndex, Qt

# Row kinds.
ACTION = 0       # page action (import button)
BUILDER = 1      # "Create Your Own Template" card
TEMPLATE = 2     # template header (expandable)
PREVIEWS = 3     # preview images (horizontal or stacked)
BANNER = 4       # template banner text
NOTE = 5         # plain description text
TEXTFIELD = 6    # label + free text input
SWITCH = 7       # label + switch
COMBO = 8        # label + single-choice picker
MULTI = 9        # label + checkable choices
SLIDER = 10      # label + slider + current value
COLOR = 11       # label + colour swatch
FILE = 12        # label + import/remove button + selected path
SECTION = 13     # section header ("Tweaks")
TWEAK = 14       # community tweak switch + notes
PLACEHOLDER = 15 # centred empty-state text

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
ROW_EXPANDED = Qt.ItemDataRole.UserRole + 10
ROW_OWNER = Qt.ItemDataRole.UserRole + 11
ROW_SELECTED = Qt.ItemDataRole.UserRole + 12
ROW_MIN = Qt.ItemDataRole.UserRole + 13
ROW_MAX = Qt.ItemDataRole.UserRole + 14
ROW_STEP = Qt.ItemDataRole.UserRole + 15
ROW_IMAGES = Qt.ItemDataRole.UserRole + 16
ROW_LAYOUT = Qt.ItemDataRole.UserRole + 17
ROW_INDENT = Qt.ItemDataRole.UserRole + 18
ROW_FORMAT = Qt.ItemDataRole.UserRole + 19
ROW_MAX_LENGTH = Qt.ItemDataRole.UserRole + 20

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
    int(ROW_EXPANDED): b"rowExpanded",
    int(ROW_OWNER): b"rowOwner",
    int(ROW_SELECTED): b"rowSelected",
    int(ROW_MIN): b"rowMin",
    int(ROW_MAX): b"rowMax",
    int(ROW_STEP): b"rowStep",
    int(ROW_IMAGES): b"rowImages",
    int(ROW_LAYOUT): b"rowLayout",
    int(ROW_INDENT): b"rowIndent",
    int(ROW_FORMAT): b"rowFormat",
    int(ROW_MAX_LENGTH): b"rowMaxLength",
}


class TemplateRow:
    """One row of the Templates list.

    ``payload`` is the object the row acts on (a ``TemplateFile``,
    ``TemplateOption`` or ``CommunityTweak``, or an ``(option, index)`` pair
    for sliders); the model never interprets it.
    """

    __slots__ = ("kind", "key", "title", "subtitle", "value", "checked",
                 "enabled", "options", "items", "expanded", "owner",
                 "selected", "minimum", "maximum", "step", "images", "layout",
                 "indent", "format", "max_length", "payload")

    def __init__(self, kind, key="", title="", subtitle="", value="",
                 checked=False, enabled=True, options=None, items=None,
                 expanded=False, owner="", selected=-1, minimum=0.0,
                 maximum=0.0, step=1.0, images=None, layout="horizontal",
                 indent=0, format="int", max_length=0, payload=None):
        self.kind = kind
        self.key = key
        self.title = title
        self.subtitle = subtitle
        self.value = value
        self.checked = checked
        self.enabled = enabled
        self.options = list(options or [])
        self.items = list(items or [])
        self.expanded = expanded
        self.owner = owner
        self.selected = selected
        self.minimum = minimum
        self.maximum = maximum
        self.step = step
        self.images = list(images or [])
        self.layout = layout
        self.indent = indent
        self.format = format
        self.max_length = max_length
        self.payload = payload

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
        if role == ROW_EXPANDED:
            return self.expanded
        if role == ROW_OWNER:
            return self.owner
        if role == ROW_SELECTED:
            return self.selected
        if role == ROW_MIN:
            return self.minimum
        if role == ROW_MAX:
            return self.maximum
        if role == ROW_STEP:
            return self.step
        if role == ROW_IMAGES:
            return self.images
        if role == ROW_LAYOUT:
            return self.layout
        if role == ROW_INDENT:
            return self.indent
        if role == ROW_FORMAT:
            return self.format
        if role == ROW_MAX_LENGTH:
            return self.max_length
        return None


class TemplateListModel(QAbstractListModel):
    """Every row of the Templates page, with children hidden while their
    template header is collapsed."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._all: list[TemplateRow] = []
        self._visible: list[TemplateRow] = []
        self._by_key: dict[str, TemplateRow] = {}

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

    def set_rows(self, rows: list[TemplateRow]) -> None:
        self._all = list(rows)
        self._by_key = {row.key: row for row in self._all if row.key}
        self.beginResetModel()
        try:
            self._visible = self._compute_visible()
        finally:
            self.endResetModel()

    def _compute_visible(self) -> list[TemplateRow]:
        visible = []
        for row in self._all:
            if row.owner:
                owner = self._by_key.get(row.owner)
                if owner is not None and not owner.expanded:
                    continue
            visible.append(row)
        return visible

    # ---------- updates after an action ----------

    def refresh_row(self, row: TemplateRow) -> None:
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

    def rows(self) -> list[TemplateRow]:
        return self._visible

    def row_for_key(self, key: str):
        return self._by_key.get(key)

    def all_rows(self) -> list[TemplateRow]:
        return list(self._all)

"""Dialog for partial preset export.

Lets the user choose a subset of tweaks to include in an exported preset.
Tweaks are grouped by category. Groups start collapsed with a select-all
checkbox and a selected/total counter so a whole category can be toggled in
one click; expanding shows the individual tweaks. A search field filters the
list and opens the matching groups.
"""


from PySide6.QtCore import (
    Property,
    QAbstractListModel,
    QCoreApplication,
    QModelIndex,
    QObject,
    Qt,
    Signal,
    Slot,
)

from src.gui.qml_support import QmlWindow
from src.gui.theme.theme_manager import connect_visible_theme
from src.tweaks.registry import SPECS_BY_ID, Section
from src.tweaks.tweak_names import TweakID


def _label_for(tweak_id: TweakID) -> str:
    """Human-readable (translated where possible) label for a tweak."""
    spec = SPECS_BY_ID.get(tweak_id)
    if spec is not None:
        return QCoreApplication.translate("Nugget", spec.title)
    labels = {
        TweakID.StatusBar: QCoreApplication.translate("Nugget", "Status Bar"),
        TweakID.Templates: QCoreApplication.translate("Nugget", "Templates"),
        TweakID.Daemons: QCoreApplication.translate("Nugget", "Daemons"),
        TweakID.ClearScreenTimeAgentPlist: QCoreApplication.translate(
            "Nugget", "Clear ScreenTimeAgent.plist file"),
    }
    return labels.get(tweak_id, tweak_id.name)


def tweaks_by_section() -> list[tuple[str, list[TweakID]]]:
    """Return tweak categories: (section_title, [TweakID, ...])."""
    grouped = []

    # Registry-driven tweaks, grouped by their Section.
    for section in Section:
        spec_ids = [spec.id for spec in SPECS_BY_ID.values()
                    if spec.section == section]
        grouped.append((QCoreApplication.translate("Nugget", section.value),
                        sorted(spec_ids, key=_label_for)))

    # Daemons has its own group instead of hiding under "Other".
    grouped.append((QCoreApplication.translate("Nugget", "Daemons"),
                    [TweakID.Daemons]))

    # The extra, registry-external tweaks.
    extras = [TweakID.StatusBar, TweakID.Templates,
              TweakID.ClearScreenTimeAgentPlist]
    grouped.append((QCoreApplication.translate("Nugget", "Other"), extras))

    return grouped


def _all_tweaks() -> set:
    return {tid for _, ids in tweaks_by_section() for tid in ids}


class _PartialExportModel(QAbstractListModel):
    """Flat list of collapsible group headers and tweak checkbox rows."""

    ROW_GROUP = 0
    ROW_TWEAK = 1

    KIND = Qt.ItemDataRole.UserRole + 1
    LABEL = Qt.ItemDataRole.UserRole + 2
    CHECKED = Qt.ItemDataRole.UserRole + 3
    PARTIAL = Qt.ItemDataRole.UserRole + 4
    GROUP = Qt.ItemDataRole.UserRole + 5
    TWEAK = Qt.ItemDataRole.UserRole + 6
    EXPANDED = Qt.ItemDataRole.UserRole + 7
    COUNT_TEXT = Qt.ItemDataRole.UserRole + 8

    _ROLES = {
        int(KIND): b"rowKind",
        int(LABEL): b"rowLabel",
        int(CHECKED): b"rowChecked",
        int(PARTIAL): b"rowPartial",
        int(GROUP): b"rowGroup",
        int(TWEAK): b"rowTweak",
        int(EXPANDED): b"rowExpanded",
        int(COUNT_TEXT): b"rowCountText",
    }

    changed = Signal()

    def __init__(self, groups, selected, parent=None):
        super().__init__(parent)
        self._groups = [(title, list(ids)) for title, ids in groups]
        self._selected = set(selected)
        self._collapsed = {gi for gi, (_t, ids) in enumerate(self._groups) if ids}
        self._query = ""
        self._rows: list[dict] = []
        self._row_by_group: dict[int, list[int]] = {}
        self._rebuild()

    # ----- structure -----------------------------------------------------

    def _visible_ids(self, group: int) -> list:
        _title, ids = self._groups[group]
        if not self._query:
            return ids
        return [tid for tid in ids if self._query in _label_for(tid).casefold()]

    def _rebuild(self) -> None:
        self.beginResetModel()
        self._rows = []
        self._row_by_group = {}
        for gi, (title, ids) in enumerate(self._groups):
            visible = self._visible_ids(gi)
            if not visible:
                continue
            expanded = bool(self._query) or gi not in self._collapsed
            self._row_by_group[gi] = []
            self._rows.append({
                "kind": self.ROW_GROUP, "label": title, "group": gi,
                "tweak": -1, "tid": None, "expanded": expanded,
            })
            self._row_by_group[gi].append(len(self._rows) - 1)
            if expanded:
                for ti, tid in enumerate(ids):
                    if tid not in visible:
                        continue
                    self._rows.append({
                        "kind": self.ROW_TWEAK, "label": _label_for(tid),
                        "group": gi, "tweak": ti, "tid": tid,
                        "expanded": False,
                    })
                    self._row_by_group[gi].append(len(self._rows) - 1)
        self.endResetModel()
        self.changed.emit()

    def _emit_rows_changed(self, group: int) -> None:
        rows = self._row_by_group.get(group, [])
        if not rows:
            return
        first, last = min(rows), max(rows)
        self.dataChanged.emit(
            self.index(first, 0), self.index(last, 0),
            [int(self.CHECKED), int(self.PARTIAL), int(self.COUNT_TEXT)])
        self.changed.emit()

    # ----- Qt model API --------------------------------------------------

    def roleNames(self):
        return self._ROLES

    def rowCount(self, parent=QModelIndex()):
        if parent.isValid():
            return 0
        return len(self._rows)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or not 0 <= index.row() < len(self._rows):
            return None
        row = self._rows[index.row()]
        kind = row["kind"]
        if role == self.KIND:
            return kind
        if role == self.LABEL:
            return row["label"]
        if role == self.GROUP:
            return row["group"]
        if role == self.TWEAK:
            return row["tweak"]
        if role == self.EXPANDED:
            return row["expanded"]
        if kind == self.ROW_TWEAK:
            if role == self.CHECKED:
                return row["tid"] in self._selected
            if role == self.PARTIAL:
                return False
            if role == self.COUNT_TEXT:
                return ""
            return None
        visible = self._visible_ids(row["group"])
        selected = sum(1 for tid in visible if tid in self._selected)
        if role == self.CHECKED:
            return bool(visible) and selected == len(visible)
        if role == self.PARTIAL:
            return 0 < selected < len(visible)
        if role == self.COUNT_TEXT:
            return f"{selected}/{len(visible)}"
        if role == self.EXPANDED:
            return row["expanded"]
        return None

    # ----- actions -------------------------------------------------------

    def set_tweak(self, group: int, tweak: int, checked: bool) -> None:
        if not 0 <= group < len(self._groups):
            return
        ids = self._groups[group][1]
        if not 0 <= tweak < len(ids):
            return
        tid = ids[tweak]
        if checked:
            self._selected.add(tid)
        else:
            self._selected.discard(tid)
        self._emit_rows_changed(group)

    def toggle_group(self, group: int, checked=None) -> None:
        if not 0 <= group < len(self._groups):
            return
        visible = self._visible_ids(group)
        if checked is None:
            checked = not all(tid in self._selected for tid in visible)
        for tid in visible:
            if checked:
                self._selected.add(tid)
            else:
                self._selected.discard(tid)
        self._emit_rows_changed(group)

    def toggle_expanded(self, group: int) -> None:
        if not 0 <= group < len(self._groups) or self._query:
            return
        if group in self._collapsed:
            self._collapsed.discard(group)
        else:
            self._collapsed.add(group)
        self._rebuild()

    def set_search(self, text: str) -> None:
        query = (text or "").strip().casefold()
        if query == self._query:
            return
        self._query = query
        self._rebuild()

    def set_all(self, checked: bool) -> None:
        if checked:
            self._selected = set(_all_tweaks())
        else:
            self._selected.clear()
        self._rebuild()

    def selection_count(self) -> int:
        return sum(1 for _t, ids in self._groups for tid in ids
                   if tid in self._selected)

    def total_count(self) -> int:
        return sum(len(ids) for _t, ids in self._groups)

    def selected_tweaks(self) -> list:
        out = []
        for _title, ids in self._groups:
            for tid in ids:
                if tid in self._selected:
                    out.append(tid)
        return out


class _PartialExportController(QObject):
    """QML-facing toggle/select/search/accept actions."""

    changed = Signal()

    def __init__(self, dialog: "PartialExportDialog"):
        super().__init__()
        self._dialog = dialog
        dialog._model.changed.connect(self.changed.emit)

    @Property(int, notify=changed)
    def selectedCount(self):
        return self._dialog._model.selection_count()

    @Property(int, notify=changed)
    def totalCount(self):
        return self._dialog._model.total_count()

    @Property(bool, notify=changed)
    def canExport(self):
        return self.selectedCount > 0

    @Property(bool, notify=changed)
    def allSelected(self):
        return self.selectedCount == self.totalCount

    @Property(bool, notify=changed)
    def noneSelected(self):
        return self.selectedCount == 0

    @Slot(int, int, bool)
    def setTweak(self, group: int, tweak: int, checked: bool) -> None:
        self._dialog._model.set_tweak(group, tweak, checked)

    @Slot(int, bool)
    def toggleGroup(self, group: int, checked: bool = None) -> None:
        self._dialog._model.toggle_group(group, checked)

    @Slot(int)
    def toggleExpanded(self, group: int) -> None:
        self._dialog._model.toggle_expanded(group)

    @Slot(str)
    def setSearch(self, text: str) -> None:
        self._dialog._model.set_search(text)

    @Slot()
    def selectAll(self) -> None:
        self._dialog._model.set_all(True)

    @Slot()
    def selectNone(self) -> None:
        self._dialog._model.set_all(False)

    @Slot()
    def accept(self) -> None:
        if self.canExport:
            self._dialog.accept()

    @Slot()
    def cancel(self) -> None:
        self._dialog.reject()


class PartialExportDialog(QmlWindow):
    """Searchable, collapsible checkbox picker; returns the selected TweakIDs."""

    def __init__(self, selected: list = None, parent=None):
        available = _all_tweaks()
        if selected is None:
            selected = list(available)
        selected_set = set(selected) & available

        self._model = _PartialExportModel(tweaks_by_section(), selected_set)
        self._controller = _PartialExportController(self)

        super().__init__(
            "preset_partial_export.qml",
            {
                "exportModel": self._model,
                "exportController": self._controller,
                "hintText": QCoreApplication.translate(
                    "Nugget",
                    "Choose which tweaks to include in the exported preset. "
                    "Unchecked tweaks are left out."),
                "searchPlaceholder": QCoreApplication.translate(
                    "Nugget", "Search tweaks"),
                "selectAllText": QCoreApplication.translate("Nugget", "Select all"),
                "clearText": QCoreApplication.translate("Nugget", "Clear"),
                "exportText": QCoreApplication.translate("Nugget", "Export"),
                "cancelText": QCoreApplication.translate("Nugget", "Cancel"),
            },
            parent=parent,
            title=QCoreApplication.translate("Nugget", "Partial Export"),
            size=(500, 620),
            clear_color="bg_primary",
        )
        self._model.setParent(self)
        self._controller.setParent(self)
        self.setObjectName("partialExport")
        connect_visible_theme(self)

    def _retheme(self):
        self.apply_theme()

    def selected_tweaks(self) -> list:
        """The TweakIDs the user chose to include."""
        return self._model.selected_tweaks()

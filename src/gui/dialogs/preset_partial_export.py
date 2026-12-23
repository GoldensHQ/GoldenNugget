"""Dialog for partial preset export.

Lets the user choose a subset of tweaks to include in an exported preset.
Tweaks are grouped by category so it is easy to, for example, export only the
SpringBoard tweaks, or only the Daemons, from a previously saved preset.
"""


from PySide6.QtCore import (
    QAbstractListModel,
    QCoreApplication,
    QModelIndex,
    QObject,
    Qt,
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

    # The extra, registry-external tweaks.
    extras = [TweakID.StatusBar, TweakID.Templates, TweakID.Daemons,
              TweakID.ClearScreenTimeAgentPlist]
    grouped.append((QCoreApplication.translate("Nugget", "Other"), extras))

    return grouped


def _all_tweaks() -> set:
    return {tid for _, ids in tweaks_by_section() for tid in ids}


class _PartialExportModel(QAbstractListModel):
    """Flat list of group headers, select-all rows and tweak checkbox rows."""

    ROW_GROUP = 0
    ROW_SELECT_ALL = 1
    ROW_TWEAK = 2

    KIND = Qt.ItemDataRole.UserRole + 1
    LABEL = Qt.ItemDataRole.UserRole + 2
    CHECKED = Qt.ItemDataRole.UserRole + 3
    GROUP = Qt.ItemDataRole.UserRole + 4
    TWEAK = Qt.ItemDataRole.UserRole + 5

    _ROLES = {
        int(KIND): b"rowKind",
        int(LABEL): b"rowLabel",
        int(CHECKED): b"rowChecked",
        int(GROUP): b"rowGroup",
        int(TWEAK): b"rowTweak",
    }

    def __init__(self, groups, selected, parent=None):
        super().__init__(parent)
        self._groups = [(title, list(ids)) for title, ids in groups]
        self._selected = set(selected)
        self._rows: list[dict] = []
        self._group_rows: dict[int, list[int]] = {}
        self._rebuild()

    def _rebuild(self) -> None:
        self._rows = []
        self._group_rows = {}
        for gi, (title, ids) in enumerate(self._groups):
            if not ids:
                continue
            rows = []
            rows.append({"kind": self.ROW_GROUP, "label": title,
                         "group": gi, "tweak": -1, "tid": None})
            rows.append({"kind": self.ROW_SELECT_ALL,
                         "label": QCoreApplication.translate("Nugget", "Select all in group"),
                         "group": gi, "tweak": -1, "tid": None})
            for ti, tid in enumerate(ids):
                rows.append({"kind": self.ROW_TWEAK, "label": _label_for(tid),
                             "group": gi, "tweak": ti, "tid": tid})
            self._group_rows[gi] = list(range(len(self._rows), len(self._rows) + len(rows)))
            self._rows.extend(rows)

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
        if role == self.KIND:
            return row["kind"]
        if role == self.LABEL:
            return row["label"]
        if role == self.CHECKED:
            return self._row_checked(row)
        if role == self.GROUP:
            return row["group"]
        if role == self.TWEAK:
            return row["tweak"]
        return None

    def _row_checked(self, row: dict) -> bool:
        if row["kind"] == self.ROW_TWEAK:
            return row["tid"] in self._selected
        if row["kind"] == self.ROW_SELECT_ALL:
            ids = self._groups[row["group"]][1]
            return bool(ids) and all(tid in self._selected for tid in ids)
        return False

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
        for row_index in self._group_rows.get(group, []):
            row = self._rows[row_index]
            if row["kind"] in (self.ROW_TWEAK, self.ROW_SELECT_ALL):
                idx = self.index(row_index, 0)
                self.dataChanged.emit(idx, idx, [int(self.CHECKED)])

    def set_group(self, group: int, checked: bool) -> None:
        if not 0 <= group < len(self._groups):
            return
        ids = self._groups[group][1]
        for tid in ids:
            if checked:
                self._selected.add(tid)
            else:
                self._selected.discard(tid)
        for row_index in self._group_rows.get(group, []):
            row = self._rows[row_index]
            if row["kind"] in (self.ROW_TWEAK, self.ROW_SELECT_ALL):
                idx = self.index(row_index, 0)
                self.dataChanged.emit(idx, idx, [int(self.CHECKED)])

    def selected_tweaks(self) -> list:
        out = []
        for _title, ids in self._groups:
            for tid in ids:
                if tid in self._selected:
                    out.append(tid)
        return out


class _PartialExportController(QObject):
    """QML-facing toggle/accept actions."""

    def __init__(self, dialog: "PartialExportDialog"):
        super().__init__()
        self._dialog = dialog

    @Slot(int, int, bool)
    def setTweak(self, group: int, tweak: int, checked: bool) -> None:
        self._dialog._model.set_tweak(group, tweak, checked)

    @Slot(int, bool)
    def setGroup(self, group: int, checked: bool) -> None:
        self._dialog._model.set_group(group, checked)

    @Slot()
    def accept(self) -> None:
        self._dialog.accept()

    @Slot()
    def cancel(self) -> None:
        self._dialog.reject()


class PartialExportDialog(QmlWindow):
    """Checkbox list of tweak categories; returns the selected TweakIDs."""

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
                "exportText": QCoreApplication.translate("Nugget", "Export"),
                "cancelText": QCoreApplication.translate("Nugget", "Cancel"),
            },
            parent=parent,
            title=QCoreApplication.translate("Nugget", "Partial Export"),
            size=(420, 520),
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

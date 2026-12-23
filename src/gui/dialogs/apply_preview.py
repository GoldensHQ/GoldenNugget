"""Scrollable read-only preview, opened without accepting the apply summary."""


from PySide6.QtCore import Property, QCoreApplication, QObject, Signal, Slot

from src.gui.qml_support import QmlWindow
from src.gui.theme import ColorThemeManager


def _preview_tr(text: str) -> str:
    return QCoreApplication.translate("ApplyPreview", text)


def _nugget_tr(text: str) -> str:
    return QCoreApplication.translate("Nugget", text)


class _ApplyPreviewController(QObject):
    """QML-facing state for the read-only selection preview."""

    changed = Signal()

    def __init__(self, dialog, parent=None):
        super().__init__(parent)
        self._dialog = dialog
        self._note = _preview_tr(
            "Compared with the last successful apply through GoldenNugget. "
            "Current device settings are not read. Deselecting a tweak does not reset it; "
            "use Restore Defaults to restore original values.")
        self._details_text = ""
        self._tree_mode = False
        self._rows: list[dict] = []
        self._setting_label = _preview_tr("Setting")
        self._before_label = _preview_tr("Before")
        self._after_label = _preview_tr("After")
        self._back_text = _preview_tr("Back")
        self._accessible_name = _preview_tr(
            "Changes compared with the last successful apply")

    @Property(str, notify=changed)
    def noteText(self) -> str:
        return self._note

    @Property(str, notify=changed)
    def detailsText(self) -> str:
        return self._details_text

    @Property(bool, notify=changed)
    def treeMode(self) -> bool:
        return self._tree_mode

    @Property("QVariantList", notify=changed)
    def rows(self) -> list:
        return self._rows

    @Property(str, notify=changed)
    def settingLabel(self) -> str:
        return self._setting_label

    @Property(str, notify=changed)
    def beforeLabel(self) -> str:
        return self._before_label

    @Property(str, notify=changed)
    def afterLabel(self) -> str:
        return self._after_label

    @Property(str, notify=changed)
    def backText(self) -> str:
        return self._back_text

    @Property(str, notify=changed)
    def accessibleName(self) -> str:
        return self._accessible_name

    def set_plain_text(self, text: str) -> None:
        self._details_text = text or ""
        self._tree_mode = False
        self._rows = []
        self.changed.emit()

    def set_tree(self, rows: list[dict]) -> None:
        self._rows = list(rows)
        self._tree_mode = True
        self._details_text = ""
        self.changed.emit()

    def set_details_text(self, text: str) -> None:
        self._details_text = text or ""
        self.changed.emit()

    def plain_text(self) -> str:
        if self._tree_mode:
            lines = []
            for row in self._rows:
                if row.get("group"):
                    lines.append(text := row.get("title", ""))
                else:
                    lines.append("  ".join(part for part in (
                        row.get("title", ""), row.get("before", ""),
                        row.get("after", "")) if part))
            return "\n".join(lines)
        return self._details_text

    @Slot()
    def close(self) -> None:
        self._dialog.reject()


class _DetailsProxy:
    """Compatibility wrapper for callers that used ``dialog.details`` as a widget."""

    def __init__(self, dialog: "ApplyPreviewDialog"):
        self._dialog = dialog

    def setPlainText(self, text: str) -> None:
        self._dialog._set_details_text(text)

    def toPlainText(self) -> str:
        return self._dialog._controller.plain_text()

    def setReadOnly(self, read_only: bool) -> None:
        pass

    def isReadOnly(self) -> bool:
        return True

    def setStyleSheet(self, style: str) -> None:
        pass

    def clear(self) -> None:
        self._dialog._set_details_text("")

    def appendPlainText(self, text: str) -> None:
        current = self._dialog._controller.plain_text()
        self._dialog._set_details_text(current + ("\n" if current else "") + text)

    def setToolTip(self, text: str) -> None:
        pass


class ApplyPreviewDialog(QmlWindow):
    def __init__(self, lines=None, parent=None, *, preview=None, previous=None, conflicts=None):
        self._controller = _ApplyPreviewController(self)
        if preview is None:
            self._controller.set_plain_text("\n\n".join(lines or []))
        else:
            self._controller.set_tree(self._build_preview_rows(preview, previous, conflicts or []))
        super().__init__(
            "apply_preview.qml",
            {"applyPreviewController": self._controller},
            parent=parent,
            title=_preview_tr("View changes"),
            size=(940, 600),
            clear_color="bg_elevated",
        )
        self._controller.setParent(self)
        self.details = _DetailsProxy(self)
        self._retheme()
        ColorThemeManager.instance().theme_changed.connect(self._retheme)

    def _set_details_text(self, text: str) -> None:
        self._controller.set_details_text(text)

    def _retheme(self):
        self.apply_theme()

    def _build_preview_rows(self, preview, previous, conflicts):
        from src.controllers.apply_preview import preview_rows, preview_value
        tr = _preview_tr
        q = _nugget_tr
        rows: list[dict] = []

        def group(title):
            rows.append({"group": True, "title": title, "before": "", "after": ""})

        def row(title, before="", after=""):
            rows.append({
                "group": False, "title": title, "before": before, "after": after,
            })

        if previous is None:
            group(tr("No comparable history for this device and iOS version. "
                     "Current selections are shown."))
        if conflicts:
            group(tr("Conflicting tweaks"))
            for conflict in conflicts:
                row(conflict)
        groups = {}
        removed = []
        changes = preview_rows(preview, previous)
        for change in changes:
            if change['removed']:
                removed.append(change)
                continue
            section = change['section']
            if section not in groups:
                group(q(section))
                groups[section] = True
            before = preview_value(change['before']) if change['before'] is not None else (
                tr("Unknown") if previous is None else tr("Not selected"))
            after = preview_value(change['after'])
            if change['before'] is not None and before == after:
                after = tr("Configuration changed ({0})").format(after)
            row(q(change['title']), before, after)
        if removed:
            group(tr("Deselected — not reapplied; original values are not restored"))
            for change in removed:
                row(f"{q(change['section'])} — {q(change['title'])}",
                    preview_value(change['before']), tr("Not reapplied (not a reset)"))
        if not changes:
            group(tr("No selection changes since the last successful apply.")
                  if previous is not None
                  else tr("No plist tweaks or status bar overrides selected."))
        if preview['queued']:
            group(tr("Current queue (processed again on each apply):"))
            for section, name in preview['queued']:
                row(q(section), "", name)
        if preview['blocked']:
            group(tr("Skipped by HotLoad"))
            for name in preview['blocked']:
                row(q(name), "", tr("Will not be applied"))
        if preview['forced']:
            group(tr("Services forced off by HotLoad"))
            for name in preview['forced']:
                row(name, "", tr("Disable service"))
        return rows

    def _build_table(self, preview, previous, conflicts):
        return self._build_preview_rows(preview, previous, conflicts)

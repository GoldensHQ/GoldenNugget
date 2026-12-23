"""Persistent, dismissible result shared by Home and Apply."""

from PySide6.QtCore import Property, QCoreApplication, QObject, Signal, Slot

from src.devicemanagement.device_capabilities import device_text
from src.gui.qml_support import QmlPage


def _tr(text):
    return QCoreApplication.translate("Nugget", text)


def result_text(success, error, reset_pages=None, preview=None):
    tr = _tr
    if not success:
        return (error or tr("Operation stopped before completion.")) + "\n\n" + tr(
            "Completion was not confirmed. Open the application log before retrying; follow any recovery instructions shown for your device.")
    lines = []
    if reset_pages is not None:
        lines.append(tr("Restored defaults for selected pages:"))
        lines.extend(tr(getattr(page, 'name', str(page))) for page in reset_pages)
    elif preview is not None:
        lines.append(tr("Settings included in the completed apply:"))
        entries = preview['entries']
        lines.extend(f"{tr(entry['section'])} — {tr(entry['title'])}" for entry in entries.values())
        if not entries:
            lines.append(tr("No plist settings selected."))
        if preview['queued']:
            lines.extend(["", tr("Packages included in the apply:")])
            lines.extend(f"{tr(section)} — {name}" for section, name in preview['queued'])
        skipped = preview['blocked'] + preview.get('skipped_packages', [])
        lines.extend(["", tr("Skipped: {0}").format(len(skipped))])
        lines.extend(tr(name) for name in preview['blocked'])
        lines.extend(preview.get('skipped_packages', []))
        if preview['forced']:
            lines.extend(["", tr("Services forced off by safety rules:"), *preview['forced']])
    else:
        lines.append(tr("Operation completed. A detailed selection summary is unavailable; see the application log."))
    lines.extend(["", tr("Next: check the result on your device. If you turned off Find My before applying, turn it back on after the operation is complete.")])
    return "\n".join(lines)


def _expand_label(expanded):
    return _tr("Hide details and logs ▴" if expanded else "View details and logs ▾")


class _ResultController(QObject):
    changed = Signal()

    def __init__(self, open_logs, dismiss, parent=None, *, engine=None):
        super().__init__(parent)
        self._open_logs = open_logs
        self._dismiss = dismiss
        self._success = True
        self._title = ""
        self._summary = ""
        self._find_my_visible = False
        self._expanded = False
        self._details = ""
        self._log = ""
        self._expand_label = _expand_label(False)
        self._find_my_title = _tr("Turn Find My back on")
        self._find_my_description = _tr(
            "If you disabled Find My, re-enable it on your iPhone: Settings → your name → Find My → Find My iPhone.")
        self._logs_label = _tr("Open application log")
        self._dismiss_label = _tr("Dismiss")

    @Property(bool, notify=changed)
    def success(self):
        return self._success

    @Property(str, notify=changed)
    def titleText(self):
        return self._title

    @Property(str, notify=changed)
    def summaryText(self):
        return self._summary

    @Property(bool, notify=changed)
    def findMyVisible(self):
        return self._find_my_visible

    @Property(bool, notify=changed)
    def expanded(self):
        return self._expanded

    @Property(str, notify=changed)
    def detailsText(self):
        return self._details

    @Property(str, notify=changed)
    def logText(self):
        return self._log

    @Property(str, notify=changed)
    def expandLabel(self):
        return self._expand_label

    @Property(str, notify=changed)
    def findMyTitle(self):
        return self._find_my_title

    @Property(str, notify=changed)
    def findMyDescription(self):
        return self._find_my_description

    @Property(str, notify=changed)
    def logsLabel(self):
        return self._logs_label

    @Property(str, notify=changed)
    def dismissLabel(self):
        return self._dismiss_label

    def update(self, success, title, summary, find_my_description, details):
        self._success = success
        self._title = title
        self._summary = summary
        self._find_my_description = find_my_description
        self._find_my_visible = success
        self._details = details
        self._expanded = False
        self._log = ""
        self._expand_label = _expand_label(False)
        self.changed.emit()

    @Slot()
    def toggleExpanded(self):
        self._expanded = not self._expanded
        if self._expanded:
            from src.controllers.nugget_logger import get_log_tail
            self._log = get_log_tail() or _tr(
                "No application log is available for this session.")
        self._expand_label = _expand_label(self._expanded)
        self.changed.emit()

    @Slot()
    def openLogs(self):
        self._open_logs()

    @Slot()
    def dismiss(self):
        self._dismiss()


class OperationResultCard(QmlPage):
    def __init__(self, open_logs, dismiss, parent=None, *, engine=None):
        self._controller = _ResultController(open_logs, dismiss)
        super().__init__(
            engine,
            "operation_result.qml",
            {"resultController": self._controller},
            parent=parent,
            clear_color="bg_primary",
        )
        self.hide()

    def show_result(self, success, text, is_reset=False, restart_required=False, device_model=""):
        title = _tr(
            "Defaults restored!" if success and is_reset
            else "Apply complete!" if success else "Operation failed or stopped")
        summary = _tr(
            ("Restart your iPhone to see the changes, then check the result."
             if restart_required
             else "Check the result on your iPhone. You can keep GoldenNugget open.")
            if success else
            "Completion was not confirmed. Expand details and logs before retrying; follow any recovery instructions shown.")
        summary = device_text(summary, device_model)
        find_my = device_text(_tr(
            "If you disabled Find My, re-enable it on your iPhone: Settings → your name → Find My → Find My iPhone."),
            device_model)
        self._controller.update(
            bool(success), title, summary, find_my, text or "")
        self.show()

    def _retheme(self):
        self.apply_theme()
"""Advanced error reporter: describe a problem, capture a screenshot, send to GitHub."""


from __future__ import annotations

import os
import tempfile
import time
from urllib.parse import quote

from PySide6.QtCore import Property, QCoreApplication, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QGuiApplication, QPixmap
from PySide6.QtWidgets import QFileDialog, QMessageBox

from src.controllers.nugget_logger import get_log_path, get_log_tail
from src.exceptions.crash_handler import _diagnostics_text, _truncate
from src.gui.qml_support import QmlWindow
from src.gui.theme.theme_manager import connect_visible_theme

ISSUES_URL = "https://github.com/GoldensHQ/GoldenNugget/issues/new"


def _tr(text: str) -> str:
    return QCoreApplication.translate("BugReportDialog", text)


def _app_version() -> str:
    try:
        from src.version import display_version
        return display_version()
    except Exception:
        return "unknown"


def build_report_body(title: str, description: str, steps: str,
                      screenshot_path: str | None) -> str:
    body = "## Bug report\n\n"
    body += f"**App version:** {_app_version()}\n\n"
    if title.strip():
        body += f"**Summary:** {title.strip()}\n\n"
    if description.strip():
        body += f"**What happened:**\n{description.strip()}\n\n"
    if steps.strip():
        body += f"**Steps to reproduce:**\n{steps.strip()}\n\n"
    if screenshot_path:
        body += (f"**Screenshot:** `{screenshot_path}` "
                 "(attach this file to the issue; it was also copied to the clipboard when captured)\n\n")
    body += ("<details><summary>Environment</summary>\n\n"
             "```\n" + _truncate(_diagnostics_text(), 8 * 1024) + "\n```\n\n</details>\n\n")
    try:
        tail = get_log_tail(48 * 1024).rstrip("\n")
    except Exception:
        tail = ""
    if tail:
        body += ("<details><summary>Session log</summary>\n\n"
                 "```\n" + _truncate(tail, 24 * 1024) + "\n```\n\n</details>\n\n")
    body += "<!-- Please attach the screenshot file if it is not visible above. -->"
    return body


def build_issues_url(title: str, body: str) -> str:
    t = title.strip() or "Bug report"
    return f"{ISSUES_URL}?title={quote(t[:120])}&body={quote(body)}"


class _BugReportController(QObject):
    """QML-facing state and actions of the bug reporter."""

    changed = Signal()

    def __init__(self, dialog: "BugReportDialog"):
        super().__init__()
        self._dialog = dialog
        self._version = 0

    # ---------- properties ----------

    @Property(bool, notify=changed)
    def hasScreenshot(self):
        pix = self._dialog._screenshot
        return pix is not None and not pix.isNull()

    @Property(str, notify=changed)
    def previewSource(self):
        path = self._dialog._screenshot_path
        if not path or not os.path.exists(path):
            return ""
        # Cache-busting token: a second capture can reuse the same file name.
        return QUrl.fromLocalFile(path).toString() + f"?v={self._version}"

    @Property(str, notify=changed)
    def savedPathText(self):
        path = self._dialog._screenshot_path
        return _tr("Saved: {0}").format(path) if path else ""

    def refresh(self) -> None:
        self._version += 1
        self.changed.emit()

    # ---------- actions from QML ----------

    @Slot()
    def capture(self) -> None:
        self._dialog._capture()

    @Slot()
    def saveScreenshot(self) -> None:
        self._dialog._save_screenshot()

    @Slot()
    def copyScreenshot(self) -> None:
        self._dialog._copy_screenshot()

    @Slot(str, str, str)
    def copyReport(self, title: str, description: str, steps: str) -> None:
        self._dialog._copy_report(title, description, steps)

    @Slot(str, str, str)
    def send(self, title: str, description: str, steps: str) -> None:
        self._dialog._send(title, description, steps)

    @Slot()
    def closeDialog(self) -> None:
        self._dialog.reject()


class BugReportDialog(QmlWindow):
    """Collect a user report with optional window screenshot and open GitHub issue."""

    def __init__(self, parent=None):
        self._screenshot: QPixmap | None = None
        self._screenshot_path: str | None = None
        self._controller = _BugReportController(self)
        super().__init__(
            "bug_report_dialog.qml",
            {
                "bugReportController": self._controller,
                "headingText": _tr("Advanced Error Reporter"),
                "hintText": _tr(
                    "Describe the problem, capture a screenshot of the app, then send it to GitHub. "
                    "The report (environment + session log) is copied to the clipboard; attach the saved screenshot to the issue."),
                "titlePlaceholder": _tr("Short summary (issue title)"),
                "descriptionPlaceholder": _tr("What happened? What did you expect?"),
                "stepsPlaceholder": _tr("Steps to reproduce (optional)"),
                "screenshotLabel": _tr("Screenshot:"),
                "captureText": _tr("Capture Window"),
                "saveText": _tr("Save Screenshot…"),
                "copyImageText": _tr("Copy Screenshot"),
                "noScreenshotText": _tr("No screenshot captured."),
                "logText": _tr("Log: {0}").format(get_log_path()),
                "copyReportText": _tr("Copy Report"),
                "copyReportTooltip": _tr("Copy the full report text to the clipboard."),
                "sendText": _tr("Report on GitHub"),
                "sendTooltip": _tr("Copy the report and open a pre-filled GitHub issue in your browser."),
                "closeText": _tr("Close"),
            },
            parent=parent,
            title=_tr("Report a Bug"),
            size=(760, 720),
            clear_color="bg_primary",
        )
        self.setObjectName("bugReport")
        connect_visible_theme(self)

    def _retheme(self):
        self.apply_theme()

    def _target_window(self):
        w = self.parentWidget()
        while w is not None and not w.isWindow():
            w = w.parentWidget()
        if w is not None and w.isWindow() and w is not self:
            return w
        active = QGuiApplication.activeWindow()
        if active is not None and active is not self and active.isWindow():
            return active
        return w if (w is not None and w is not self) else None

    def _capture(self):
        target = self._target_window()
        # Make transparent instead of hide(): hiding/showing a modal exec()
        # dialog is unstable on some platforms. Opacity reveals the app behind
        # while keeping the dialog and its event loop intact.
        prev_opacity = self.windowOpacity()
        self.setWindowOpacity(0.0)
        QCoreApplication.processEvents()
        QCoreApplication.processEvents()
        try:
            pix = QPixmap()
            if target is not None and target is not self:
                try:
                    pix = target.grab()
                except Exception:
                    pix = QPixmap()
            if pix.isNull():
                screen = (target.screen() if target is not None else None) or QGuiApplication.primaryScreen()
                if screen is not None and target is not None and target is not self:
                    try:
                        geo = target.frameGeometry()
                        pix = screen.grabWindow(0, geo.x(), geo.y(), geo.width(), geo.height())
                    except Exception:
                        pix = QPixmap()
        except Exception:
            pix = QPixmap()
        finally:
            self.setWindowOpacity(prev_opacity)
            self.raise_()
            self.activateWindow()
        if pix.isNull():
            QMessageBox.warning(self._widget_parent, self.windowTitle(), _tr("Could not capture the window."))
            return
        self._screenshot = pix
        self._screenshot_path = self._write_temp(pix)
        self._controller.refresh()
        try:
            QGuiApplication.clipboard().setPixmap(pix)
        except Exception:
            pass

    def _write_temp(self, pix: QPixmap) -> str | None:
        try:
            base = os.path.join(tempfile.gettempdir(), "goldennugget_bugreport")
            os.makedirs(base, exist_ok=True)
            path = os.path.join(base, f"screenshot_{int(time.time())}.png")
            if pix.save(path, "PNG"):
                return path
        except Exception:
            return None
        return None

    def _save_screenshot(self):
        if self._screenshot is None or self._screenshot.isNull():
            QMessageBox.information(self._widget_parent, self.windowTitle(), _tr("Capture a screenshot first."))
            return
        path, _ = QFileDialog.getSaveFileName(
            self, _tr("Save Screenshot"), self._screenshot_path or "screenshot.png",
            "PNG Images (*.png)")
        if not path:
            return
        if self._screenshot.save(path, "PNG"):
            self._screenshot_path = path
            self._controller.refresh()
        else:
            QMessageBox.warning(self._widget_parent, self.windowTitle(), _tr("Could not save the screenshot."))

    def _copy_screenshot(self):
        if self._screenshot is None or self._screenshot.isNull():
            QMessageBox.information(self._widget_parent, self.windowTitle(), _tr("Capture a screenshot first."))
            return
        QGuiApplication.clipboard().setPixmap(self._screenshot)

    def _build_body(self, title: str, description: str, steps: str) -> str:
        return build_report_body(title, description, steps, self._screenshot_path)

    def _copy_report(self, title: str, description: str, steps: str):
        QGuiApplication.clipboard().setText(
            self._build_body(title, description, steps))

    def _send(self, title: str, description: str, steps: str):
        body = self._build_body(title, description, steps)
        QGuiApplication.clipboard().setText(body)
        url = build_issues_url(title, body)
        QDesktopServices.openUrl(QUrl(url))

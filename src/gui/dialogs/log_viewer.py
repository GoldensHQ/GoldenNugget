"""Live viewer for the GoldenNugget session log.

Backed by the single rotating session file that
``src/controllers/nugget_logger.py`` owns, so this is the same text a bug
report gets. Two things make it useful while an apply is running:

* it **tails**: a QTimer polls file identity and size every second and only
  changes the view when the text changed, and the scroll position is
  preserved unless the user is already parked at the bottom (then it sticks
  there, like a terminal);
* it **filters**: a level floor (All / Info / Warning / Error) plus a
  free-text search, both applied on the raw lines, so the noisy
  ``pymobiledevice3`` chatter can be dropped out of a restore session.

The file is read with explicit binary offsets and decoded with
``errors="replace"``: a log is written concurrently, so the last line can
be half-written, and a stray byte must never take the dialog down. The
record format comes from ``nugget_logger._make_formatter``
(``asctime | LEVELNAME | thread | name:lineno | message``); the level is
parsed back out of it, so rotated files and hand-edited ones still filter.

Only the newest ``TAIL_BYTES`` are held, which keeps a multi-megabyte
verbose session cheap to re-render every second.
"""


import os

from PySide6.QtCore import (
    QT_TRANSLATE_NOOP,
    Property,
    QCoreApplication,
    QObject,
    QTimer,
    QUrl,
    Signal,
    Slot,
)
from PySide6.QtGui import QDesktopServices, QFont, QFontDatabase

from src.controllers.nugget_logger import get_log_path
from src.gui.qml_support import QmlWindow
from src.gui.theme.theme_manager import connect_visible_theme

# Newest slice of the log that is ever held in memory. The rotating handler
# writes up to 16 MiB per file, and the interesting part of a long session
# (the failure and everything leading up to it) is always at the end.
TAIL_BYTES = 1024 * 1024
# Hard cap on rendered lines, so a pathological single-line record cannot
# make the log view crawl.
MAX_LINES = 20000

# Level name -> numeric rank, matching logging's own levels. Only the four
# levels the app actually emits are listed; anything else ranks as INFO.
_LEVEL_RANKS = {
    "DEBUG": 10,
    "INFO": 20,
    "WARNING": 30,
    "WARN": 30,
    "ERROR": 40,
    "CRITICAL": 50,
    "FATAL": 50,
}

# (label, minimum rank) - "All" is the default so the first open shows
# everything rather than hiding the context around an error.
#
# The labels live in a tuple, so lupdate cannot see a literal at the call
# site either. Declaring them through QT_TRANSLATE_NOOP puts them in the
# catalog for translators while the rendered text still goes through
# translate() at the call site below.
_LEVEL_CHOICES = (
    (QT_TRANSLATE_NOOP("Nugget", "All"), 0),
    (QT_TRANSLATE_NOOP("Nugget", "Info"), 20),
    (QT_TRANSLATE_NOOP("Nugget", "Warning"), 30),
    (QT_TRANSLATE_NOOP("Nugget", "Error"), 40),
)


def _monospace_font() -> QFont:
    """A fixed-pitch font for the log view.

    ``QFontDatabase.systemFont(FixedFont)`` is the obvious call but it is not
    trustworthy on Windows: it reports a family (Courier New) whose font file
    may not be resolvable, and ``fixedPitch()`` then reads False — the columns
    silently stop lining up. So the installed families are asked directly and
    the platform hint is only the fallback.
    """
    for family in QFontDatabase.families():
        if QFontDatabase.isFixedPitch(family):
            return QFont(family)
    return QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)


def record_rank(line: str) -> int:
    """Rank of a formatted log line (0 when it is not a record).

    ``%(asctime)s | %(levelname)s | ...`` puts the level in field 2. A
    message that embeds newlines (progress payloads do) produces trailing
    lines with no level; those are reported as 0 so a level floor keeps
    them together with the record they belong to instead of dropping the
    payload of an error the user wanted to read.
    """
    parts = line.split(" | ", 2)
    if len(parts) < 2:
        return 0
    return _LEVEL_RANKS.get(parts[1].strip().upper(), 0)


def filter_lines(lines: list[str], min_rank: int, needle: str) -> list[str]:
    """Apply the level floor and the search needle to ``lines``.

    ``needle`` is a plain case-insensitive substring, not a regex: it is
    typed by hand into a live UI, and a malformed pattern must not raise.
    It is lowercased here so the caller cannot get the case handling wrong.
    """
    needle = needle.strip().lower()
    if min_rank <= 0:
        # The default "All" view needs no level parsing, even during search.
        return [line for line in lines if needle in line.lower()] if needle else lines
    out = []
    keep_previous = False
    for line in lines:
        rank = record_rank(line)
        if rank:
            keep_previous = rank >= min_rank
        # else: a continuation line of the previous record, which keeps that
        # record's verdict - the payload of an error the user asked for must
        # not be filtered away from under it
        if not keep_previous:
            continue
        if needle and needle not in line.lower():
            continue
        out.append(line)
    return out


class _LogViewerController(QObject):
    """QML-facing log text, status line and actions."""

    logTextChanged = Signal()
    statusTextChanged = Signal()
    followChanged = Signal()

    def __init__(self, dialog: "LogViewerDialog"):
        super().__init__()
        self._dialog = dialog
        self._log_text = ""
        self._status = ""
        self._follow = True

    # ---------- properties ----------

    @Property(str, notify=logTextChanged)
    def logText(self):
        return self._log_text

    @Property(str, notify=statusTextChanged)
    def statusText(self):
        return self._status

    @Property(bool, notify=followChanged)
    def follow(self):
        return self._follow

    def set_log_text(self, text: str) -> None:
        if text != self._log_text:
            self._log_text = text
            self.logTextChanged.emit()

    def set_status(self, text: str) -> None:
        if text != self._status:
            self._status = text
            self.statusTextChanged.emit()

    def set_follow_value(self, checked: bool) -> None:
        if bool(checked) != self._follow:
            self._follow = bool(checked)
            self.followChanged.emit()

    # ---------- actions from QML ----------

    @Slot(str)
    def setSearch(self, text: str) -> None:
        self._dialog._set_search(text)

    @Slot(int)
    def setLevel(self, index: int) -> None:
        self._dialog._set_level(index)

    @Slot(bool)
    def setFollow(self, checked: bool) -> None:
        self._dialog._on_follow_toggled(checked)

    @Slot()
    def reload(self) -> None:
        self._dialog._reload()

    @Slot()
    def openFile(self) -> None:
        self._dialog._open_file()

    @Slot()
    def openFolder(self) -> None:
        self._dialog._open_folder()

    @Slot()
    def copyVisible(self) -> None:
        self._dialog._copy_visible()

    @Slot()
    def exportDiagnostics(self) -> None:
        self._dialog._export_diagnostics()

    @Slot()
    def closeDialog(self) -> None:
        self._dialog.accept()


class LogViewerDialog(QmlWindow):
    """Modal viewer for the session log, with a level filter and search."""

    REFRESH_MS = 1000

    def __init__(self, parent=None):
        self._path = get_log_path()
        self._offset = 0
        self._buffer = ""
        self._lines: list[str] = []
        self._search_text = ""
        self._level_rank = 0
        self._controller = _LogViewerController(self)

        level_labels = [
            QCoreApplication.translate("Nugget", label)
            for label, _ in _LEVEL_CHOICES
        ]
        level_ranks = [rank for _, rank in _LEVEL_CHOICES]
        super().__init__(
            "log_viewer.qml",
            {
                "logViewerController": self._controller,
                "titleText": QCoreApplication.translate("Nugget", "Application Log"),
                "pathText": self._path,
                "searchPlaceholder": QCoreApplication.translate("Nugget", "Search log..."),
                "levelLabels": level_labels,
                "levelRanks": level_ranks,
                "liveText": QCoreApplication.translate("Nugget", "Live"),
                "followTooltip": QCoreApplication.translate(
                    "Nugget", "Keep scrolling to the newest lines as they are written"),
                "hasLogLines": False,
                "noMatchesText": QCoreApplication.translate(
                    "Nugget", "No matches. Change the search text or log level."),
                "emptyText": QCoreApplication.translate("Nugget", "No log output yet."),
                "monoFamily": _monospace_font().family(),
                "reloadText": QCoreApplication.translate("Nugget", "Reload"),
                "reloadTooltip": QCoreApplication.translate(
                    "Nugget", "Re-read the log from the beginning"),
                "openFileText": QCoreApplication.translate("Nugget", "Open File"),
                "openFileTooltip": QCoreApplication.translate(
                    "Nugget", "Open the log in your default text editor"),
                "openFolderText": QCoreApplication.translate("Nugget", "Open Folder"),
                "openFolderTooltip": QCoreApplication.translate(
                    "Nugget", "Open the folder holding the log"),
                "copyText": QCoreApplication.translate("Nugget", "Copy Visible"),
                "copyTooltip": QCoreApplication.translate(
                    "Nugget", "Copy the lines currently shown to the clipboard"),
                "diagnosticsText": QCoreApplication.translate("Nugget", "Export Diagnostics"),
                "closeText": QCoreApplication.translate("Nugget", "Close"),
            },
            parent=parent,
            title=QCoreApplication.translate("Nugget", "Application Log"),
            size=(900, 620),
            clear_color="bg_primary",
        )
        self.setMinimumSize(520, 360)
        self.setObjectName("logViewer")
        connect_visible_theme(self)

        self._timer = QTimer(self)
        self._timer.setInterval(self.REFRESH_MS)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

        self.reload()

    # ---- data ------------------------------------------------------------

    def _export_diagnostics(self):
        from src.controllers.settings import Settings
        from src.gui.dialogs.diagnostics import DiagnosticsDialog
        owner = self._widget_parent
        while owner is not None and not hasattr(owner, 'device_manager'):
            parent_widget = getattr(owner, 'parentWidget', None)
            owner = parent_widget() if callable(parent_widget) else None
        manager = getattr(owner, 'device_manager', None)
        settings = getattr(owner, 'settings', None) or Settings('settings')
        DiagnosticsDialog(
            settings, manager, parent=owner if owner is not None else self).exec()

    def reload(self):
        """Discard the cached buffer and render from scratch."""
        from src.utils.log_tail import LogTailReader
        self._tail_reader = LogTailReader(self._path, TAIL_BYTES)
        self._last_buffer = None
        self._tick()

    def _tick(self):
        """Poll the Qt-free tail; render only after the buffer changes."""
        from src.utils.log_tail import LogTailReader
        reader = getattr(self, "_tail_reader", None)
        if reader is None:
            reader = self._tail_reader = LogTailReader(self._path, TAIL_BYTES)
        snapshot = reader.poll()
        self._buffer, self._offset = snapshot.text, snapshot.offset
        if not snapshot.available:
            self._last_buffer = None
            self._lines = []
            self._render()
            return
        if getattr(self, "_last_buffer", None) == self._buffer:
            self._update_status(getattr(self, "_last_shown", 0))
            return
        self._last_buffer = self._buffer
        self._lines = self._buffer.splitlines()[-MAX_LINES:]
        self._render()

    def _render(self):
        if bool(self._lines) != getattr(self, "_has_lines", False):
            self._has_lines = bool(self._lines)
            self.set_property("hasLogLines", self._has_lines)
        shown = filter_lines(self._lines, self._level_rank, self._search_text)
        text = "\n".join(shown)
        old_text = getattr(self, "_rendered_text", None)
        self._last_shown = len(shown)
        if text == old_text:
            self._update_status(len(shown))
            return
        self._rendered_text = text
        self._controller.set_log_text(text)
        self._update_status(len(shown))

    def _set_search(self, text: str):
        self._search_text = text or ""
        self._render()

    def _set_level(self, index: int):
        if 0 <= index < len(_LEVEL_CHOICES):
            self._level_rank = _LEVEL_CHOICES[index][1]
        self._render()

    def _update_status(self, shown: int):
        try:
            size = os.path.getsize(self._path)
        except OSError:
            size = 0
        if self._lines:
            status = QCoreApplication.translate("Nugget", "{0} of {1} lines  -  {2} KB on disk").format(
                f"{shown:,}", f"{len(self._lines):,}",
                f"{size // 1024:,}")
        else:
            status = QCoreApplication.translate("Nugget", "Empty log  -  {0} KB on disk").format(
                f"{size // 1024:,}")
        self._controller.set_status(status)

    # ---- actions ---------------------------------------------------------

    def _on_follow_toggled(self, checked: bool):
        # "Live" owns the poll: off means the view only changes when the user
        # asks for it, so a long session does not keep repainting.
        self._controller.set_follow_value(checked)
        if not checked:
            self._timer.stop()
            return
        self._tick()
        self._timer.start()

    def _reload(self):
        self.reload()

    def _copy_visible(self):
        from PySide6.QtWidgets import QApplication
        text = getattr(self, "_rendered_text", "") or ""
        QApplication.clipboard().setText(text)
        self._controller.set_status(
            QCoreApplication.translate("Nugget", "Copied {0} lines to the clipboard").format(
                f"{len(text.splitlines()):,}"))

    def _open_file(self):
        if os.path.exists(self._path):
            QDesktopServices.openUrl(QUrl.fromLocalFile(self._path))
        else:
            self._controller.set_status(
                QCoreApplication.translate("Nugget", "Log file not found yet."))

    def _open_folder(self):
        folder = os.path.dirname(self._path) or "."
        QDesktopServices.openUrl(QUrl.fromLocalFile(folder))

    # ---- lifecycle -------------------------------------------------------

    def _retheme(self):
        self.apply_theme()

    def reject(self):
        self._timer.stop()
        super().reject()

    def accept(self):
        self._timer.stop()
        super().accept()

"""Installer-style window that moves the pre-rename data folder.

GoldenNugget used to keep its files in a ``GoldenNugget`` folder; they now
live in ``gnugget`` (see :mod:`src.utils.paths`). This window is the one-time
move, laid out like a disk-image installer: the app icon in black and white on
the left, a progress bar in the middle, the icon in colour on the right, and
the *Migrate* button underneath the bar.

The move itself is :mod:`src.utils.user_data_migration` (Qt-free); this module
only drives it and renders progress. Closing the window without migrating is
not destructive — the old folder is left exactly as it was, and Settings →
Backup can open the window again later.
"""


from __future__ import annotations

import logging
import os
import sys
import tempfile

from PySide6.QtCore import (
    Property,
    QCoreApplication,
    QObject,
    Qt,
    QThread,
    QUrl,
    Signal,
    Slot,
)
from PySide6.QtGui import QImage, QPixmap

try:  # the artwork lives in the compiled resource bundle
    from src.qt.resources import ensure_resources
    ensure_resources()
except Exception:  # pragma: no cover - icons are cosmetic
    pass

from src.gui.qml_support import QmlWindow, QmlIcons
from src.gui.theme.theme_manager import connect_visible_theme
from src.utils.thread_affinity import pin_backend_thread
from src.utils.user_data_migration import (
    MigrationPlan,
    MigrationResult,
    clear_declined,
    format_bytes,
    is_declined,
    mark_declined,
    plan_migration,
    run_migration,
)

ICON_PX = 104
DIALOG_WIDTH = 600
_PROGRESS_MAX = 1000


def _desaturated(path: str, size: int) -> QPixmap:
    """The artwork in black and white (luminosity and alpha kept)."""
    source = QPixmap(path)
    if source.isNull():
        return source
    image = source.toImage().scaled(
        size, size, Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation)
    image = image.convertToFormat(QImage.Format.Format_ARGB32)
    # Qt's composition modes have no HSL "saturation" mode, so mix the channels
    # by luma. The icon is ~100 px, which makes this loop irrelevant.
    for y in range(image.height()):
        for x in range(image.width()):
            colour = image.pixelColor(x, y)
            if colour.alpha() == 0:
                continue
            grey = int(round(0.299 * colour.red()
                             + 0.587 * colour.green()
                             + 0.114 * colour.blue()))
            colour.setRed(grey)
            colour.setGreen(grey)
            colour.setBlue(grey)
            image.setPixelColor(x, y, colour)
    return QPixmap.fromImage(image)


def _grey_icon_source() -> str:
    """File URL of the desaturated icon (QML cannot read a QPixmap)."""
    try:
        base = os.path.join(tempfile.gettempdir(), "goldennugget_icons")
        os.makedirs(base, exist_ok=True)
        path = os.path.join(base, "big_nugget_grey_104.png")
        if not os.path.exists(path):
            _desaturated(":/credits/big_nugget.png", ICON_PX).save(path, "PNG")
        if os.path.exists(path):
            return QUrl.fromLocalFile(path).toString()
    except Exception:
        pass
    return ""


class _MigrationThread(QThread):
    """Runs the move off the GUI thread so the bar keeps painting."""

    # Byte counts cross a QMetaCallEvent as C++ ints when declared Signal(int):
    # a multi-gigabyte backup cache overflows 2**31 and PySide raises
    # OverflowError (with no traceback) during the delivery, surfacing through
    # sys.excepthook on the QThread as one crash report per progress tick. The
    # args ride as doubles instead, exact far beyond any byte count.
    progress = Signal(float, float, str)
    completed = Signal(object)

    def __init__(self, plan: MigrationPlan, parent=None):
        super().__init__(parent)
        self._plan = plan
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def run(self) -> None:
        pin_backend_thread()
        result = run_migration(
            self._plan,
            on_progress=lambda moved, total, label: self.progress.emit(
                float(moved), float(total), label),
            should_cancel=lambda: self._cancelled,
        )
        self.completed.emit(result)


class _MigrationController(QObject):
    """QML-facing progress and button state of the migration window."""

    changed = Signal()

    def __init__(self, dialog: "DataMigrationDialog"):
        super().__init__()
        self._dialog = dialog
        self._progress = 0
        self._status = dialog._summary_text()
        self._button_text = QCoreApplication.translate("Nugget", "Migrate")
        self._button_enabled = True

    @Property(int, notify=changed)
    def progressValue(self):
        return self._progress

    @Property(int, notify=changed)
    def progressMax(self):
        return _PROGRESS_MAX

    @Property(str, notify=changed)
    def statusText(self):
        return self._status

    @Property(str, notify=changed)
    def buttonText(self):
        return self._button_text

    @Property(bool, notify=changed)
    def buttonEnabled(self):
        return self._button_enabled

    def set_state(self, *, progress=None, status=None, button_text=None,
                  button_enabled=None) -> None:
        if progress is not None:
            self._progress = int(progress)
        if status is not None:
            self._status = status
        if button_text is not None:
            self._button_text = button_text
        if button_enabled is not None:
            self._button_enabled = bool(button_enabled)
        self.changed.emit()

    @Slot()
    def startMigration(self) -> None:
        self._dialog._on_button()

    @Slot()
    def closeDialog(self) -> None:
        self._dialog.reject()


class DataMigrationDialog(QmlWindow):
    """The one-time "move your data" installer window."""

    def __init__(self, plan: MigrationPlan, parent=None, auto_start=False):
        self.plan = plan
        self.result_data: MigrationResult | None = None
        self._thread: _MigrationThread | None = None
        self._running = False
        self._controller = _MigrationController(self)

        super().__init__(
            "data_migration.qml",
            {
                "migrationController": self._controller,
                "titleText": QCoreApplication.translate("Nugget", "Move your data"),
                "subtitleText": QCoreApplication.translate(
                    "Nugget",
                    "GoldenNugget keeps its files in a new folder. Move the "
                    "existing ones to keep your presets, wallpapers and backups. "
                    "You can also do this later in Settings > Backup."),
                "leftIconSource": _grey_icon_source(),
                "rightIconSource": QmlIcons().url(":/credits/big_nugget.png", "", ICON_PX),
            },
            parent=parent,
            title=QCoreApplication.translate("Nugget", "Move User Data"),
            size=(DIALOG_WIDTH, 320),
            clear_color="bg_primary",
        )
        self.setObjectName("dataMigration")
        self.setFixedWidth(DIALOG_WIDTH)
        connect_visible_theme(self)

        if auto_start:
            self.start()

    def _retheme(self):
        self.apply_theme()

    # -- state ------------------------------------------------------------- #

    def _summary_text(self) -> str:
        count = len(self.plan.moves)
        size = format_bytes(self.plan.total_bytes)
        return QCoreApplication.translate("Nugget", "{0} · {1} item(s)").format(size, count)

    def _on_button(self) -> None:
        if self._running:
            return
        if self.result_data is not None:
            self.accept()
            return
        self.start()

    def start(self) -> None:
        if self._running or self.result_data is not None:
            return
        self._running = True
        self._controller.set_state(
            button_enabled=False,
            button_text=QCoreApplication.translate("Nugget", "Migrating…"),
            status=QCoreApplication.translate("Nugget", "Moving your files…"),
        )
        self._thread = _MigrationThread(self.plan, self)
        self._thread.progress.connect(self._on_progress)
        self._thread.completed.connect(self._on_completed)
        self._thread.start()

    def _on_progress(self, moved: float, total: float, label: str) -> None:
        total = max(total, 1)
        self._controller.set_state(
            progress=int(_PROGRESS_MAX * moved / total),
            status=QCoreApplication.translate("Nugget", "Moving {0}…").format(label),
        )

    def _on_completed(self, result: MigrationResult) -> None:
        self._running = False
        self.result_data = result
        if result.ok:
            self._controller.set_state(progress=_PROGRESS_MAX)
        if result.errors:
            self._controller.set_state(
                button_enabled=True,
                button_text=QCoreApplication.translate("Nugget", "Retry"),
                status=QCoreApplication.translate(
                    "Nugget",
                    "Some files could not be moved. They are still in the old "
                    "folder."),
            )
            return
        if result.cancelled:
            self._controller.set_state(
                button_enabled=True,
                button_text=QCoreApplication.translate("Nugget", "Migrate"),
                status=QCoreApplication.translate("Nugget", "Migration cancelled."),
            )
            return
        self._controller.set_state(
            button_enabled=True,
            button_text=QCoreApplication.translate("Nugget", "Done"),
            status=QCoreApplication.translate("Nugget", "Moved {0} of {1} files.").format(
                result.moved_files, self.plan.total_files),
        )

    # -- closing ----------------------------------------------------------- #

    def closeEvent(self, event):
        if self._thread is not None and self._thread.isRunning():
            self._thread.cancel()
            self._thread.wait(5000)
        super().closeEvent(event)

    def reject(self) -> None:
        if self._thread is not None and self._thread.isRunning():
            self._thread.cancel()
            self._thread.wait(5000)
        super().reject()


# --------------------------------------------------------------------------- #
# Entry points
# --------------------------------------------------------------------------- #

def maybe_prompt_migration(parent=None, force: bool = False) -> bool:
    """Show the window when there is something to move.

    Returns True when the data was migrated. A dismissal is remembered for
    this exact set of files, so the app does not ask on every launch; a move
    that FAILED is not remembered, so the next launch offers it again.
    """
    plan = plan_migration()
    if plan.is_empty:
        clear_declined()
        return False
    if not force and is_declined(plan):
        return False
    dialog = DataMigrationDialog(plan, parent)
    accepted = dialog.exec() == 1  # QDialog.Accepted
    result = dialog.result_data
    finished = result is not None and result.ok
    if accepted or finished:
        clear_declined()
        return True
    if result is None or not result.errors:
        mark_declined(plan)
    return False


def restart_application() -> bool:
    """Restart the process so every path resolves against the new folder.

    Returns False when the exec failed (the caller should say "restart it
    yourself" instead of leaving a half-switched process behind).
    """
    for handler in logging.getLogger().handlers:
        try:
            handler.flush()
        except Exception:
            pass
    try:
        os.execl(sys.executable, sys.executable, *sys.argv)
    except OSError:
        return False
    return True


def migrate_now(parent=None) -> bool:
    """Force the window open (Settings → Backup → "Move User Data")."""
    clear_declined()
    return maybe_prompt_migration(parent, force=True)


def migration_pending() -> bool:
    """True when an old data folder still has something to move."""
    return not plan_migration(first_only=True).is_empty

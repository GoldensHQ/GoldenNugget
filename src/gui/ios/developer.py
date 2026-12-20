"""Local client tools for the home control bar."""
import ast
import logging
import os
import sys
import time
from pathlib import Path

from PySide6.QtCore import (
    Property,
    QCoreApplication,
    QObject,
    QTimer,
    Signal,
    Slot,
)
from PySide6.QtWidgets import (
    QMessageBox,
)


def _tr(text):
    return QCoreApplication.translate("Developer", text)


class DeveloperWatcher(QObject):
    """Watches the source tree and restarts the app when it changed.

    Widget-free on purpose: the Settings page draws its developer rows in QML
    and only needs the state exposed here (``autoReload`` and the status text).
    """

    autoReloadChanged = Signal(bool)
    statusChanged = Signal(str)

    _WATCH_INTERVAL_MS = 1000
    _SETTLE_SECONDS = 2.0
    _SOURCE_SUFFIXES = {'.py', '.svg', '.qss', '.qrc', '.ui'}

    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.window = window
        self._packaged = bool(getattr(sys, 'frozen', False))
        self._root = Path(__file__).resolve().parents[3]
        self._snapshot = {}
        self._pending_python = set()
        self._changed_at = None
        self._status = ""
        self._auto_reload = (not self._packaged and bool(
            window.settings.value('developer_auto_reload', False, type=bool)))
        self._watch_timer = QTimer(self)
        self._watch_timer.setInterval(self._WATCH_INTERVAL_MS)
        self._watch_timer.timeout.connect(self._check_changes)
        if self._auto_reload:
            self._snapshot = self._source_snapshot()
            self._watch_timer.start()

    # ---------- state exposed to the UI ----------

    def _get_auto_reload(self):
        return self._auto_reload

    def _set_auto_reload(self, enabled):
        enabled = bool(enabled) and not self._packaged
        if enabled == self._auto_reload:
            return
        self._auto_reload = enabled
        self.window.settings.setValue('developer_auto_reload', enabled)
        self.window.settings.sync()
        self._changed_at = None
        self._pending_python.clear()
        self._show_status("")
        if enabled:
            self._snapshot = self._source_snapshot()
            self._watch_timer.start()
        else:
            self._watch_timer.stop()
            self._snapshot.clear()
        self.autoReloadChanged.emit(enabled)

    autoReload = Property(bool, _get_auto_reload, _set_auto_reload,
                          notify=autoReloadChanged)

    @Slot(bool)
    def setAutoReload(self, enabled):
        self._set_auto_reload(enabled)

    @Slot()
    def restart(self):
        self._restart()

    def _show_status(self, text):
        self._status = text
        self.statusChanged.emit(text)

    # ---------- watching ----------

    def _source_snapshot(self):
        """``{path: (mtime_ns, size)}`` for every watched source file.

        ``os.walk`` + one ``stat`` per file: the previous version globbed with
        ``rglob('*')`` and then called ``stat()`` and ``is_file()`` on every
        entry, i.e. two syscalls per path, every watch tick.
        """
        snapshot = {}
        root = self._root
        try:
            stat_result = (root / 'main_app.py').stat()
            snapshot[str(root / 'main_app.py')] = (stat_result.st_mtime_ns, stat_result.st_size)
        except OSError:
            pass
        src = root / 'src'
        if not src.is_dir():
            return snapshot
        for directory, dirnames, filenames in os.walk(src):
            if '__pycache__' in dirnames:
                dirnames.remove('__pycache__')
            for name in filenames:
                if os.path.splitext(name)[1] not in self._SOURCE_SUFFIXES:
                    continue
                path = os.path.join(directory, name)
                try:
                    stat_result = os.stat(path)
                except OSError:
                    continue
                snapshot[path] = (stat_result.st_mtime_ns, stat_result.st_size)
        return snapshot

    def _check_changes(self):
        snapshot = self._source_snapshot()
        if snapshot != self._snapshot:
            self._pending_python.update(path for path, value in snapshot.items()
                                        if path.endswith('.py') and value != self._snapshot.get(path))
            self._snapshot = snapshot
            self._changed_at = time.monotonic()
            self._show_status(_tr("Changes detected…"))
            return
        if self._changed_at is None or time.monotonic() - self._changed_at < self._SETTLE_SECONDS:
            return
        if self._device_busy():
            self._show_status(_tr("Changes ready — waiting for the device operation"))
            return
        for name in self._pending_python:
            path = Path(name)
            if not path.exists():
                continue
            try:
                ast.parse(path.read_bytes(), filename=name)
            except (SyntaxError, OSError, ValueError):
                self._show_status(_tr("Waiting for valid Python changes…"))
                return
        self._restart(automatic=True)

    def _device_busy(self):
        window = self.window
        if getattr(window, 'apply_in_progress', False) or getattr(window, '_cache_restore_in_progress', False):
            return True
        workers = (
            getattr(window, 'worker_thread', None),
            getattr(window, '_cache_restore_thread', None),
            getattr(window, '_cache_update_thread', None),
            getattr(window, 'refresh_worker_thread', None),
            getattr(window.built_page('ios_passthemes'), '_worker', None),
            getattr(window.built_page('ios_settings'), '_reset_pairing_thread', None),
        )
        for worker in workers:
            try:
                if worker is not None and worker.isRunning():
                    return True
            except RuntimeError:
                continue
        return False

    def _restart(self, automatic=False):
        if self._device_busy():
            self._show_status(_tr("Wait for the device operation before restarting"))
            return
        self.window.settings.sync()
        for handler in logging.getLogger().handlers:
            handler.flush()
        arguments = sys.argv[1:] if self._packaged else sys.argv
        try:
            os.execl(sys.executable, sys.executable, *arguments)
        except OSError as error:
            if automatic:
                self._set_auto_reload(False)
                self._show_status(_tr("Auto-reload stopped: could not restart"))
                logging.getLogger('GoldenNugget.developer').exception('Auto-reload failed')
            else:
                QMessageBox.warning(self.parent(), _tr("Could not restart"), str(error))

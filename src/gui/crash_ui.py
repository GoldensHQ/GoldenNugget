"""Qt presentation for uncaught exceptions (the GUI half of the crash handler).

:mod:`src.exceptions.crash_handler` owns the classification, the report text
builders and ``sys.excepthook``; this module owns the widgets and the Qt event
plumbing:

* :class:`CrashHandlerApp` — ``QApplication`` subclass whose ``notify`` routes
  slot exceptions to the crash dialog instead of letting PySide print and drop
  them, and whose ``event`` receives crash reports posted from worker threads.
* :class:`CrashDialog` — the friendly, non-fatal error report with Copy / Open
  Log / Report on GitHub / Restart.
* :func:`show_error_dialog` — used for uncaught exceptions *and* apply/reset
  failures (through ``ApplyAlertMessage``), so both are parsed the same way.
* :func:`install_crash_handler` — installs the Qt-free handler first, then this
  module registers itself as its presenter, so any error after this point gets
  a dialog.
"""


from __future__ import annotations

import logging
import os
import sys
import threading
from typing import Callable, Optional

from PySide6.QtCore import (
    Property,
    QCoreApplication,
    QEvent,
    QObject,
    QThread,
    QUrl,
    Signal,
    Slot,
)
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QDialog
from shiboken6 import isValid

from src.controllers.nugget_logger import get_log_path
from src.exceptions import crash_handler as core
from src.exceptions.crash_handler import (
    _app_name,
    _build_issues_url,
    _classify,
    _full_report,
    _handle_crash,
    _is_dead_object_event,
)
from src.gui.qml_support import QmlWindow

logger = logging.getLogger("GoldenNugget.crash")

__all__ = [
    "CrashDialog",
    "CrashHandlerApp",
    "install_crash_handler",
    "install_notify_guard",
    "report_error",
    "show_error_dialog",
    "_classify",
    "_is_dead_object_event",
]


class _CrashController(QObject):
    changed = Signal()

    def __init__(self, dialog, summary: str, traceback_text: str, info: dict,
                 backup_path: Optional[str], parent=None):
        super().__init__(parent)
        self._dialog = dialog
        self._summary = summary or ""
        self._traceback = traceback_text or ""
        self._detailed_placeholder = QCoreApplication.translate(
            "Nugget", "No technical details available.")
        self._heading = QCoreApplication.translate(
            "Nugget",
            "GoldenNugget detected an error. Here's what we know - report it to "
            "us or copy the details (with the session log) before restarting.")
        self._severity = QCoreApplication.translate("Nugget", "Severity: {0}").format(
            QCoreApplication.translate("Nugget", info.get('severity', 'Serious')))
        self._fault = QCoreApplication.translate("Nugget", "Likely cause: {0}").format(
            QCoreApplication.translate("Nugget", info.get('fault', 'Unknown')))
        thread = info.get('thread')
        self._thread = (QCoreApplication.translate("Nugget", "Thread: {0}").format(thread)
                        if thread else "")
        self._friendly = QCoreApplication.translate(
            "Nugget", info.get('friendly', 'An error occurred.'))
        detailed = info.get('detailed_text')
        self._detailed = str(detailed) if detailed else ""
        self._log_text = QCoreApplication.translate("Nugget", "Log: {0}").format(get_log_path())
        self._buttons = []
        if backup_path:
            self._buttons.append({
                "label": QCoreApplication.translate("Nugget", "Restore data from backup"),
                "action": "restore",
                "primary": False,
                "destructive": False,
            })
        self._buttons.extend([
            {
                "label": QCoreApplication.translate("Nugget", "Report on GitHub"),
                "action": "report",
                "primary": False,
                "destructive": False,
            },
            {
                "label": QCoreApplication.translate("Nugget", "Copy Error"),
                "action": "copy",
                "primary": False,
                "destructive": False,
            },
            {
                "label": QCoreApplication.translate("Nugget", "Open Log"),
                "action": "open_log",
                "primary": False,
                "destructive": False,
            },
            {
                "label": QCoreApplication.translate("Nugget", "Restart App"),
                "action": "accept",
                "primary": True,
                "destructive": False,
            },
        ])

    @Property(str, notify=changed)
    def heading(self):
        return self._heading

    @Property(str, notify=changed)
    def severity(self):
        return self._severity

    @Property(str, notify=changed)
    def fault(self):
        return self._fault

    @Property(str, notify=changed)
    def thread(self):
        return self._thread

    @Property(str, notify=changed)
    def friendly(self):
        return self._friendly

    @Property(str, notify=changed)
    def detailed(self):
        return self._detailed

    @Property(str, notify=changed)
    def summary(self):
        return self._summary

    @Property(str, notify=changed)
    def traceback(self):
        return self._traceback

    @Property(str, notify=changed)
    def detailsPlaceholder(self):
        return self._detailed_placeholder

    @Property(str, notify=changed)
    def logText(self):
        return self._log_text

    @Property("QVariantList", notify=changed)
    def buttons(self):
        return self._buttons

    def set_summary(self, text: str) -> None:
        self._summary = text or ""
        self.changed.emit()

    def set_traceback(self, text: str) -> None:
        self._traceback = text or ""
        self.changed.emit()

    @Slot(str)
    def trigger(self, action: str) -> None:
        if action == "restore":
            self._dialog._restore()
        elif action == "report":
            self._dialog._report(self._dialog._info, self._summary, self._traceback)
        elif action == "copy":
            self._dialog._copy()
        elif action == "open_log":
            self._dialog._open_log()
        elif action == "accept":
            self._dialog.accept()

    @Slot()
    def accept(self) -> None:
        self._dialog.accept()

    @Slot()
    def reject(self) -> None:
        self._dialog.reject()


class _TextProxy:
    """Compatibility wrapper for the old QPlainTextEdit attributes."""

    def __init__(self, controller: _CrashController, kind: str):
        self._controller = controller
        self._kind = kind

    def toPlainText(self) -> str:
        return (self._controller.summary if self._kind == "summary"
                else self._controller.traceback)

    def setPlainText(self, text: str) -> None:
        if self._kind == "summary":
            self._controller.set_summary(text)
        else:
            self._controller.set_traceback(text)

    def setReadOnly(self, _read_only: bool) -> None:
        pass

    def setMaximumHeight(self, _height: int) -> None:
        pass

    def setPlaceholderText(self, text: str) -> None:
        if self._kind == "traceback":
            self._controller._detailed_placeholder = text or ""
            self._controller.changed.emit()


class CrashDialog(QmlWindow):
    """Modal dialog showing a friendly error summary with 'Report on GitHub',
    'Copy Error', 'Open Log' and 'Continue' buttons.

    ``backup_path`` / ``on_restore`` make the dialog usable for apply failures
    where a protective backup is still on disk and can be restored.
    """

    def __init__(self, parent: Optional[QObject] = None,
                 summary: str = "", traceback_text: str = "", info: Optional[dict] = None,
                 backup_path: Optional[str] = None,
                 on_restore: Optional[Callable[[], None]] = None):
        self._traceback_text = traceback_text
        self._backup_path = backup_path
        self._on_restore = on_restore
        info = info or _classify(Exception, Exception())
        self._info = info
        self._controller = _CrashController(self, summary, traceback_text, info,
                                            backup_path)
        super().__init__(
            "crash_dialog.qml",
            {"crashController": self._controller},
            parent=parent,
            title=QCoreApplication.translate("Nugget", "{0} - Detected an Error").format(_app_name()),
            modal=True,
            size=(640, 480),
            clear_color="bg",
        )
        self._searchable = _TextProxy(self._controller, "summary")
        self._details = _TextProxy(self._controller, "traceback")

    def _retheme(self):
        self.apply_theme()

    def _copy(self):
        QApplication.clipboard().setText(_full_report(self._info, self._searchable.toPlainText(),
                                                       self._traceback_text))

    def _open_log(self):
        path = get_log_path()
        if path and os.path.exists(path):
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def _report(self, info: dict, summary: str, traceback_text: str):
        QApplication.clipboard().setText(_full_report(info, summary, traceback_text))
        url = _build_issues_url(info, summary, traceback_text)
        QDesktopServices.openUrl(QUrl(url))

    def _restore(self):
        cb = self._on_restore
        self.accept()
        if cb is not None:
            cb()

    def exec(self) -> int:
        return super().exec()


# Dialogs currently on screen. Keeping a strong reference here means the cyclic
# collector can never be the one that frees the wrapper while the C++ widget is
# still alive (see ``_exec_dialog_on_gui_thread``).
_live_dialogs: list = []


def _exec_dialog_on_gui_thread(dialog: CrashDialog) -> "int | None":
    """``exec()`` a crash dialog and destroy its C++ object on the GUI thread.

    Every button in :class:`CrashDialog` is connected to a lambda/bound method
    that captures ``self``, so the Python wrapper sits in a reference cycle. If
    that cycle is left to the cyclic GC, it is collected by whichever thread
    happens to trigger a collection — and during an apply that is ApplyThread.
    Shiboken then destroys the QDialog off the GUI thread, which tears down its
    children and delivers their events while the main thread is still
    dispatching for the same widget; the result is a SIGSEGV inside
    ``PySide::getWrapperForQObject``.

    So: pin the wrapper for the lifetime of the modal loop, then delete the C++
    side here (``deleteLater`` is processed by the GUI thread) and drop the pin.
    Whatever GC does with the leftover cycle afterwards is harmless because the
    wrapper is already invalidated.
    """
    _live_dialogs.append(dialog)
    result = None
    try:
        result = dialog.exec()
    finally:
        try:
            dialog.deleteLater()
        finally:
            try:
                _live_dialogs.remove(dialog)
            except ValueError:
                pass
    return result


def _on_gui_thread() -> bool:
    """True when widgets/dialogs may be created on the current thread."""
    app = QApplication.instance()
    if app is None:
        return threading.current_thread() is threading.main_thread()
    return QThread.currentThread() is app.thread()


class _CrashEvent(QEvent):
    """Queued "show the crash dialog" request, posted from worker threads.

    ``QApplication.postEvent`` is thread-safe, and the GUI thread processes it
    in :meth:`CrashHandlerApp.event` — the only cross-thread-safe way to
    marshal widget creation, without a helper QObject whose thread affinity
    would depend on which thread created it first.
    """

    _TYPE = None

    @classmethod
    def qt_type(cls) -> int:
        if cls._TYPE is None:
            cls._TYPE = QEvent.registerEventType()
        return cls._TYPE

    def __init__(self, summary: str, traceback_text: str, info: Optional[dict],
                 backup_path: Optional[str] = None,
                 on_restore: Optional[Callable[[], None]] = None):
        super().__init__(QEvent.Type(self.qt_type()))
        self.summary = summary
        self.traceback_text = traceback_text
        self.info = info
        self.backup_path = backup_path
        self.on_restore = on_restore


def _queue_crash_dialog_on_gui_thread(app, summary: str, traceback_text: str,
                                      info: Optional[dict],
                                      backup_path: Optional[str] = None,
                                      on_restore: Optional[Callable[[], None]] = None) -> None:
    """Hand a crash reported off the GUI thread to the event loop.

    The full traceback was already logged by :func:`core._handle_crash`; this
    prints it once more (stderr is the survivor of record if the event loop
    never spins again) and posts a thread-safe ``_CrashEvent`` the GUI thread
    turns into :class:`CrashDialog`.
    """
    print(f"CRASH: {summary}\n{traceback_text}", file=sys.stderr)
    if isinstance(app, CrashHandlerApp):
        QApplication.postEvent(app, _CrashEvent(summary, traceback_text, info,
                                                backup_path, on_restore))
    # A plain QApplication never sees our event type; the log written by
    # _handle_crash and the stderr print above are the survivor of record.


def show_error_dialog(summary: str, traceback_text: str, info: Optional[dict] = None,
                      backup_path: Optional[str] = None,
                      on_restore: Optional[Callable[[], None]] = None) -> bool:
    """Show the crash/error dialog on the main thread, if a QApplication exists.

    Also used for apply/reset failures so they get parsed and reported exactly
    like uncaught exceptions.

    Returns True only when the user asked to restart the app (the dialog's
    "Restart App" / restore buttons); every other dismissal answers False, so
    the caller can exit instead of force-relaunching.

    Callers off the GUI thread never build a widget here: on macOS instantiating
    ``NSWindow`` off the main thread aborts the whole process
    (``NSInternalInconsistencyException``), so the request is posted to the
    GUI thread as a ``_CrashEvent`` instead (the answer is then unknown —
    treated as False).
    """
    app = QApplication.instance()
    if app is None:
        print(f"ERROR: {summary}\n{traceback_text}", file=sys.stderr)
        return False
    if not _on_gui_thread():
        _queue_crash_dialog_on_gui_thread(app, summary, traceback_text, info,
                                          backup_path, on_restore)
        return False
    dialog = CrashDialog(summary=summary, traceback_text=traceback_text,
                         info=info, backup_path=backup_path, on_restore=on_restore)
    # Compare on the class, never on the instance: _exec_dialog_on_gui_thread
    # already handed the wrapper to deleteLater(), and any attribute lookup on
    # it afterwards raises AttributeError (masking the original error).
    return _exec_dialog_on_gui_thread(dialog) == QDialog.DialogCode.Accepted


def report_error(summary: str, traceback_text: str, info: Optional[dict] = None,
                 backup_path: Optional[str] = None,
                 on_restore: Optional[Callable[[], None]] = None) -> None:
    """Presenter registered with :mod:`src.exceptions.crash_handler`.

    Matches the core presenter signature; the extra ``backup_path`` /
    ``on_restore`` arguments are only supplied by explicit callers.

    Returns True only when the user asked to restart (see show_error_dialog).
    """
    return show_error_dialog(summary, traceback_text, info,
                             backup_path=backup_path, on_restore=on_restore)


class CrashHandlerApp(QApplication):
    """QApplication subclass that routes Qt event-handler exceptions to the
    crash handler instead of silently printing and dropping them.

    The ``notify`` override is attached by :func:`install_notify_guard` once the
    startup UI exists. A Python override runs for *every* Qt event — startup
    delivers >100k of them, which cost ~0.4 s of pure virtual-dispatch overhead
    while the pages were being built. Until the guard is installed, PySide
    still reports slot exceptions through ``sys.excepthook`` (verified on 6.12),
    so nothing is lost.
    """

    def event(self, event: QEvent) -> bool:
        # ``event`` only runs for events delivered to the application object
        # itself, which are rare — unlike ``notify`` this costs no measurable
        # dispatch time. Worker threads post their crash reports here, where
        # NSWindow instantiation is legal.
        if _CrashEvent._TYPE is not None and isinstance(event, _CrashEvent) \
                and event.type() == QEvent.Type(_CrashEvent._TYPE):
            try:
                dialog = CrashDialog(summary=event.summary,
                                     traceback_text=event.traceback_text,
                                     info=event.info,
                                     backup_path=event.backup_path,
                                     on_restore=event.on_restore)
                _exec_dialog_on_gui_thread(dialog)
            except Exception:
                # Never let the crash dialog itself crash the app; the full
                # traceback is already in the session log and stderr.
                print(f"CRASH: {event.summary}\n{event.traceback_text}",
                      file=sys.stderr)
            return True
        return super().event(event)


def _guarded_notify(self, receiver: QObject, event: QEvent) -> bool:
    if receiver is not None and not isValid(receiver):
        logger.debug("Discarding queued event for a deleted Qt receiver")
        return False
    try:
        return super(CrashHandlerApp, self).notify(receiver, event)
    except RuntimeError:
        exc_type, exc_value, exc_tb = sys.exc_info()
        if _is_dead_object_event(exc_value, exc_tb):
            logger.warning("Dropped %s event: %s", event.type(), exc_value)
            return False
        _handle_crash(exc_type, exc_value, exc_tb)
        return False
    except Exception:
        if receiver is not None and not isValid(receiver):
            logger.warning("Qt receiver was deleted during event delivery; discarding its event", exc_info=True)
            return False
        exc_type, exc_value, exc_tb = sys.exc_info()
        _handle_crash(exc_type, exc_value, exc_tb)
        return False


def install_notify_guard(app=None) -> bool:
    """Start routing Qt event-handler exceptions to the crash dialog.

    Call once the startup UI is built (right before ``app.exec()``). Returns
    True when the guard was installed by this call.
    """
    app = app if app is not None else QApplication.instance()
    if not isinstance(app, CrashHandlerApp):
        return False
    if getattr(app, "_notify_guard_installed", False):
        return False
    type(app).notify = _guarded_notify
    app._notify_guard_installed = True
    return True


_qt_last_message = ["", 0]


def _qt_message_handler(msg_type, context, message):
    """Forward Qt framework messages (qWarning/qCritical/qFatal, including the
    QFont diagnostics and any crash forewarning) into the session log and, for
    warnings+, duplicate them on stderr exactly like Qt's default handler."""
    # Silence noisy QML errors about the (intentionally unwired) wallpaper
    # downloader controller being null. The QML file is not backed by a
    # controller, so these messages are expected and only clutter the log.
    _msg_lower = (message or "").lower()
    if "controller" in _msg_lower and ("null" in _msg_lower or "undefined" in _msg_lower):
        return
    if "wallpaper_downloader.qml" in (message or ""):
        return
    try:
        from PySide6.QtCore import QtMsgType
        level = {
            QtMsgType.QtDebugMsg: logging.DEBUG,
            QtMsgType.QtInfoMsg: logging.INFO,
            QtMsgType.QtWarningMsg: logging.WARNING,
            QtMsgType.QtCriticalMsg: logging.ERROR,
            QtMsgType.QtFatalMsg: logging.CRITICAL,
        }.get(msg_type, logging.WARNING)
        if message == _qt_last_message[0]:
            _qt_last_message[1] += 1
            return
        last, count = _qt_last_message
        if count > 1:
            logger.log(level, "[Qt] %s (x%d)", last, count)
        _qt_last_message[0] = message
        _qt_last_message[1] = 1
        logger.log(level, "[Qt] %s", message)
        if level >= logging.WARNING:
            print(message, file=sys.stderr)
    except Exception:
        pass


def _install_qt_message_handler():
    try:
        from PySide6.QtCore import qInstallMessageHandler
        qInstallMessageHandler(_qt_message_handler)
    except Exception:
        pass


def install_crash_handler():
    """Install the global crash handling for a GUI session.

    Runs the Qt-free part from :mod:`src.exceptions.crash_handler`, registers
    this module's dialog as its presenter, and installs the Qt message handler.
    Call once before the application object is created.
    """
    core.install_crash_handler()
    core.set_presenter(report_error)
    _install_qt_message_handler()
    # Register the posted-event type up front so _CrashEvent comparisons in
    # CrashHandlerApp.event are valid from the very first worker-thread crash.
    try:
        _CrashEvent.qt_type()
    except Exception:
        pass

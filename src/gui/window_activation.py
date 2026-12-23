from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import QApplication

try:
    from shiboken6 import isValid as _shiboken_is_valid
except Exception:
    _shiboken_is_valid = lambda _obj: True


class WindowActivationController(QObject):
    def __init__(self, app, window):
        super().__init__(window)
        self._app = app
        self._window = window
        self._disposed = False
        app.installEventFilter(self)
        app.applicationStateChanged.connect(self._state_changed)
        window.installEventFilter(self)
        window.destroyed.connect(self._on_window_destroyed)

    def _alive(self) -> bool:
        window = self._window
        if self._disposed or window is None:
            return False
        try:
            return _shiboken_is_valid(self) and _shiboken_is_valid(window)
        except RuntimeError:
            return False

    def _on_window_destroyed(self, *_args):
        # The app-level filter and applicationStateChanged connection outlive
        # the QMainWindow: tear them down so later activation events do not
        # call into a deleted window (RuntimeError spam on exit).
        self._disposed = True
        self._window = None
        app = self._app
        if app is not None:
            try:
                app.removeEventFilter(self)
            except RuntimeError:
                pass
            try:
                app.applicationStateChanged.disconnect(self._state_changed)
            except (RuntimeError, TypeError):
                pass
        self._app = None

    def eventFilter(self, watched, event):
        if not self._alive():
            return False
        try:
            etype = event.type()
        except Exception:
            return False
        if etype in (QEvent.Type.ActivationChange,
                     QEvent.Type.WindowActivate,
                     QEvent.Type.WindowDeactivate):
            QTimer.singleShot(0, self._refresh_qml)
        if watched is QApplication.instance() and etype == QEvent.Type.ApplicationActivate:
            self._restore_window()
            QTimer.singleShot(0, self._refresh_qml)
        return False

    def _state_changed(self, state):
        if not self._alive():
            return
        if state == Qt.ApplicationState.ApplicationActive:
            self._restore_window()
            QTimer.singleShot(0, self._refresh_qml)

    def _restore_window(self):
        if not self._alive():
            return
        try:
            window = self._window
            if window.isMinimized():
                window.setWindowState(
                    window.windowState() & ~Qt.WindowState.WindowMinimized)
                window.show()
                window.raise_()
                window.activateWindow()
        except RuntimeError:
            self._on_window_destroyed()

    def _refresh_qml(self):
        if not self._alive():
            return
        # Embedded QQuickWidgets (QML) do not always pick up host-window
        # activation on their own; re-push activation/focus so their
        # activeFocus / window-active dependent visuals update immediately.
        try:
            window = self._window
            for qw in window.findChildren(QQuickWidget):
                try:
                    qw.quickWindow().requestActivate() if qw.quickWindow() is not None else None
                except Exception:
                    pass
                try:
                    qw.update()
                except Exception:
                    pass
                sync = getattr(qw, "_sync_qml_focus", None)
                if callable(sync):
                    try:
                        sync()
                    except Exception:
                        pass
            try:
                window.update()
            except Exception:
                pass
        except RuntimeError:
            self._on_window_destroyed()
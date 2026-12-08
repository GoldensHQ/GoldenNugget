from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import QApplication, QWidget


class WindowActivationController(QObject):
    def __init__(self, app, window):
        super().__init__(window)
        self._window = window
        app.installEventFilter(self)
        app.applicationStateChanged.connect(self._state_changed)
        window.installEventFilter(self)

    def eventFilter(self, watched, event):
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
        if state == Qt.ApplicationState.ApplicationActive:
            self._restore_window()
            QTimer.singleShot(0, self._refresh_qml)

    def _restore_window(self):
        if self._window.isMinimized():
            self._window.setWindowState(
                self._window.windowState() & ~Qt.WindowState.WindowMinimized)
            self._window.show()
            self._window.raise_()
            self._window.activateWindow()

    def _refresh_qml(self):
        # Embedded QQuickWidgets (QML) do not always pick up host-window
        # activation on their own; re-push activation/focus so their
        # activeFocus / window-active dependent visuals update immediately.
        for qw in self._window.findChildren(QQuickWidget):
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
            self._window.update()
        except Exception:
            pass
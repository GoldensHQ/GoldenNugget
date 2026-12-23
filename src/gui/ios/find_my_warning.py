"""Inline, cancellable Find My wait for the active restore worker."""

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

from src.devicemanagement.device_capabilities import device_text
from src.gui.qml_support import QmlPage


class _FindMyController(QObject):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._title = self.tr_title()
        self._description = ""
        self._check_status = ""
        self._cancel_text = self.tr_cancel_apply()
        self._cancel_enabled = True

    @staticmethod
    def tr_title():
        from PySide6.QtCore import QCoreApplication
        return QCoreApplication.translate("FindMyWarningCard", "Turn off Find My to continue")

    @staticmethod
    def tr_cancel_apply():
        from PySide6.QtCore import QCoreApplication
        return QCoreApplication.translate("FindMyWarningCard", "Cancel apply")

    @Property(str, notify=changed)
    def title(self):
        return self._title

    @Property(str, notify=changed)
    def description(self):
        return self._description

    @Property(str, notify=changed)
    def checkStatus(self):
        return self._check_status

    @Property(str, notify=changed)
    def cancelText(self):
        return self._cancel_text

    @Property(bool, notify=changed)
    def cancelEnabled(self):
        return self._cancel_enabled

    def update(self, description, check_status, cancel_text, cancel_enabled):
        self._description = description
        self._check_status = check_status
        self._cancel_text = cancel_text
        self._cancel_enabled = cancel_enabled
        self.changed.emit()

    @Slot()
    def cancel(self):
        owner = self.parent()
        if owner is not None:
            owner._cancel()


class FindMyWarningCard(QmlPage):
    def __init__(self, window, parent=None):
        self._content_ready = False
        self.window = window
        self._control = None
        self._controller = _FindMyController()
        super().__init__(
            window.ios_pages.qml_engine(),
            "find_my_warning.qml",
            {"findMyController": self._controller},
            parent=parent,
            clear_color="bg_primary",
        )
        self._timer = QTimer(self)
        self._timer.setInterval(150)
        self._timer.timeout.connect(self._sync)
        self._content_ready = True
        self._retheme()
        self.hide()

    def set_busy(self, busy):
        if busy:
            self._timer.start()
        else:
            self._timer.stop()
        self._sync() if busy else self.hide()

    def _sync(self):
        from PySide6.QtCore import QCoreApplication
        tr = lambda text: QCoreApplication.translate("FindMyWarningCard", text)
        cache_restore = getattr(self.window, "_cache_restore_in_progress", False)
        worker = getattr(self.window, "_cache_restore_thread" if cache_restore else "worker_thread", None)
        control = getattr(worker, "find_my_wait", None)
        active, checking, cancelled = control.snapshot() if control else (False, False, False)
        self._control = control
        self.item.setVisible(active)
        if not active:
            return
        description = device_text(tr(
            "On your iPhone, open Settings → your name → Find My → Find My iPhone and turn it off. "
            "Keep it connected and unlocked. GoldenNugget will retry automatically. "
            "Cancelling stops this restore; your protective backup stays on this computer."),
            self.window.device_manager.get_current_device_model())
        status = (tr("Cancelling…") if cancelled else
                  tr("Checking device…") if checking else
                  tr("Waiting for Find My to be turned off…"))
        cancel_text = tr("Cancel restore") if cache_restore else tr("Cancel apply")
        self._controller.update(
            description, status, cancel_text, not checking and not cancelled)
        for page in (self.window.ios_apply, self.window.ios_home):
            page.progress_card.time_row.hide()
            page.progress_card.eta.clear()

    def _cancel(self):
        if self._control is not None:
            self._control.cancel()
            self._sync()

    def _retheme(self):
        self.apply_theme()
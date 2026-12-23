"""Apply status page.

The pause control during a media restore is drawn by ``apply_page.qml``; the
progress, Find My and result cards are mounted in the same QML scroll surface
(``apply.qml``).
"""

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot
from PySide6.QtQuick import QQuickItem

from awesomeui.liquid.controls import PAGE_BOTTOM_INSET
from src.gui.qml_support import QmlPage


class _ApplyController(QObject):
    """QML-facing adapter: the page owns the behavior, this exposes its state."""

    changed = Signal()

    def __init__(self, page, parent=None):
        super().__init__(parent)
        self._page = page
        self._pause_visible = False
        self._pause_enabled = False
        self._pause_text = ""

    def update(self, **fields):
        for key, value in fields.items():
            setattr(self, "_" + key, value)
        self.changed.emit()

    @Property(bool, notify=changed)
    def pauseVisible(self):
        return self._pause_visible

    @Property(bool, notify=changed)
    def pauseEnabled(self):
        return self._pause_enabled

    @Property(str, notify=changed)
    def pauseText(self):
        return self._pause_text

    @Slot()
    def togglePause(self):
        self._page._toggle_pause()


class _ApplyContent(QmlPage):
    """The pause control, sized to the height the QML reports."""

    def __init__(self, controller, parent=None, *, engine=None):
        super().__init__(
            engine,
            "apply_page.qml",
            {"applyController": controller},
            parent=parent,
        )
        root = self.item
        if root is not None:
            root.contentHeightChanged.connect(self._sync_height)
        self._sync_height()

    def _sync_height(self):
        root = self.item
        if root is None:
            return
        try:
            height = int(root.property("contentHeight") or 0)
        except (TypeError, ValueError):
            height = 0
        root.setHeight(height)
        root.setVisible(height > 0)

    def _retheme(self):
        self.apply_theme()


class IOSApplyPage(QmlPage):
    """Apply status: progress, Find My warning, result and pause control."""

    def __init__(self, window, parent=None):
        self.window = window
        self._busy = False
        # Parentless on purpose: the QML page adopts it (``set_property``), so
        # it is destroyed AFTER the QML engine. A controller that dies first
        # turns every binding into "Cannot read property ... of null" during
        # teardown.
        self._controller = _ApplyController(self)

        super().__init__(
            window.ios_pages.qml_engine(),
            "apply.qml",
            parent=parent,
        )
        self.item.setProperty("bottomInset", PAGE_BOTTOM_INSET)
        self.setObjectName("iosContainer")
        self._column = self.item.findChild(QQuickItem, "cardsColumn")

        engine = window.ios_pages.qml_engine()
        self._view = _ApplyContent(self._controller, self, engine=engine)
        self._mount(self._view)

        from src.gui.ios.restore_progress import RestoreProgressCard
        self.progress_card = RestoreProgressCard(self, engine=engine)
        self.status_lbl = self.progress_card.status_label
        self._mount(self.progress_card)

        from src.gui.ios.find_my_warning import FindMyWarningCard
        self.find_my_warning = FindMyWarningCard(self.window, self)
        self._mount(self.find_my_warning)

        from src.gui.ios.operation_result import OperationResultCard
        self.result_card = OperationResultCard(
            self.window.ios_home.open_logs,
            self.window.dismiss_operation_result,
            self, engine=engine)
        self._mount(self.result_card)

        self._pause_timer = QTimer(self)
        self._pause_timer.setInterval(150)
        self._pause_timer.timeout.connect(self._update_pause_control)

        self._retheme()

    def _mount(self, page) -> None:
        if self._column is not None:
            page.mount_in(self._column)

    def _pause_control(self):
        return getattr(getattr(self.window, "worker_thread", None), "pause_control", None)

    def _toggle_pause(self):
        control = self._pause_control()
        if control is None:
            return
        if control.state == "paused":
            control.resume()
        elif control.state == "available":
            from src.gui.dialogs.confirmation import ask_confirmation
            if ask_confirmation(self.window, self.tr("Pause photo transfer?"),
                self.tr("Are you sure you want to pause? Active transfers will finish first. Keep your device connected until you resume and restoration completes."),
                self.tr("Pause transfer")):
                control.request_pause()
        self._update_pause_control()

    def _update_pause_control(self):
        worker = getattr(self.window, "worker_thread", None)
        find_my = getattr(worker, "find_my_wait", None)
        if find_my is not None and find_my.snapshot()[0]:
            self._controller.update(pauseVisible=False)
            return
        control = self._pause_control()
        state = control.state if control else "unavailable"
        media = state in {"available", "paused", "pending", "resuming"}
        text = {
            "paused": "Resume photo transfer",
            "pending": "Pausing after active transfers…",
            "resuming": "Resuming…",
        }.get(state, "Pause photo transfer")
        self._controller.update(
            pauseVisible=self._busy and media,
            pauseEnabled=state in {"available", "paused"},
            pauseText=self.tr(text),
        )
        if state in {"pending", "paused", "resuming"}:
            self.progress_card.time_row.hide()
            self.progress_card.eta.clear()
            if state == "paused":
                self.progress_card.status_label.setText(self.tr(
                    "Paused. Keep your device connected and select Resume to continue."))

    def set_status(self, text: str):
        if text:
            self.progress_card.set_status(text)
        elif not self._busy:
            self.progress_card.hide()

    def set_stage(self, stage, category=""):
        self.progress_card.set_stage(stage, category)

    def set_busy(self, busy: bool):
        if busy and not self._busy:
            protective = self.window.device_manager.get_current_device_partially_supported()
            preferences = self.window.device_manager.pref_manager
            self.progress_card.start(protective,
                                     preferences.auto_reboot or preferences.skip_setup,
                                     self.window.device_manager.get_current_device_model())
            self.progress_card.show()
        self._busy = busy
        self.find_my_warning.set_busy(busy)
        if busy:
            self._pause_timer.start()
        else:
            self._pause_timer.stop()
        self._update_pause_control()

    def _retheme(self):
        self.apply_theme()
        self._view._retheme()
        self.progress_card._retheme()
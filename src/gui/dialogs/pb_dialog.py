"""Wizard that pulls the PosterBoard database off the device."""


import asyncio

from PySide6.QtCore import (
    Property,
    QCoreApplication,
    QObject,
    Signal,
    Slot,
)
from PySide6.QtWidgets import QMessageBox

from src.exceptions.nugget_exception import NuggetException
from src.gui.qml_support import QmlWindow
from src.gui.thread_workers.apply_worker import ApplyAlertMessage
from src.gui.thread_workers.pb_worker import PBDBThread
from src.gui.theme.theme_manager import connect_visible_theme
from src.tweaks.tweaks import TweakID, tweaks


def _tr(text: str) -> str:
    return QCoreApplication.translate("Nugget", text)


class _PosterBoardController(QObject):
    """QML-facing step/progress state of the PosterBoard fetch wizard."""

    changed = Signal()

    def __init__(self, dialog: "PosterBoardDBWizard"):
        super().__init__()
        self._dialog = dialog
        self._step = 0
        self._info = _tr("Please enter your password on your device to continue")
        self._progress = 0
        self._next_enabled = True
        self._next_visible = True
        self._cancel_visible = True

    # ---------- properties ----------

    @Property(int, notify=changed)
    def step(self):
        return self._step

    @Property(str, notify=changed)
    def stepTitle(self):
        if self._step == 0:
            return _tr("Notice")
        if self._step == 1:
            return _tr("Backing Up Device...")
        return _tr("Backup Complete")

    @Property(str, notify=changed)
    def stepMessage(self):
        if self._step == 0:
            return (_tr("GoldenNugget needs to download the PosterBoard database from your device.")
                    + "\n\n"
                    + _tr("Your device is not erased or wiped — only the PosterBoard data is fetched."))
        if self._step == 2:
            return _tr("Successfully got the file")
        return ""

    @Property(str, notify=changed)
    def infoText(self):
        return self._info

    @Property(int, notify=changed)
    def progress(self):
        return self._progress

    @Property(bool, notify=changed)
    def progressVisible(self):
        return self._step == 1

    @Property(bool, notify=changed)
    def nextVisible(self):
        return self._next_visible

    @Property(bool, notify=changed)
    def nextEnabled(self):
        return self._next_enabled

    @Property(bool, notify=changed)
    def cancelVisible(self):
        return self._cancel_visible

    @Property(str, notify=changed)
    def nextText(self):
        if self._step == 2:
            return _tr("Finish")
        return _tr("Next")

    # ---------- state updates ----------

    def set_step(self, step: int) -> None:
        self._step = step
        if step == 1:
            self._next_enabled = False
            self._next_visible = False
            self._cancel_visible = True
        elif step == 2:
            self._next_enabled = True
            self._next_visible = True
            self._cancel_visible = False
        else:
            self._next_enabled = True
            self._next_visible = True
            self._cancel_visible = True
        self.changed.emit()

    def set_info(self, text: str) -> None:
        self._info = text
        self.changed.emit()

    def set_progress(self, value: int) -> None:
        self._progress = int(value)
        self.changed.emit()

    def set_next(self, *, visible: bool | None = None,
                 enabled: bool | None = None) -> None:
        if visible is not None:
            self._next_visible = bool(visible)
        if enabled is not None:
            self._next_enabled = bool(enabled)
        self.changed.emit()

    # ---------- actions from QML ----------

    @Slot()
    def next(self) -> None:
        self._dialog._on_next()

    @Slot()
    def cancel(self) -> None:
        self._dialog.reject()


class PosterBoardDBWizard(QmlWindow):
    def __init__(self, udid: str, pbDBLbl, update_savedIds_list=lambda x: None):
        self.udid = udid
        self.pbDBLbl = pbDBLbl
        self.backup_successful = False
        # set by the worker thread, shown on the GUI thread once it finishes
        self.backup_failure: str | None = None
        self.update_savedIds_list = update_savedIds_list
        self.worker_thread = None
        self._controller = _PosterBoardController(self)

        super().__init__(
            "pb_dialog.qml",
            {
                "pbController": self._controller,
                "headingText": _tr("Fetch Database File"),
            },
            title=_tr("Fetch Database File"),
            size=(560, 380),
            clear_color="bg_primary",
        )
        self.setObjectName("posterBoardWizard")
        connect_visible_theme(self)

    def _retheme(self):
        self.apply_theme()

    # -- wizard flow ------------------------------------------------------- #

    def _on_next(self):
        step = self._controller.step
        if step == 0:
            self._initialize_page(1)
        elif step == 2:
            self.accept()

    def _initialize_page(self, page: int):
        self._controller.set_step(page)
        if page == 1:
            self._controller.set_progress(0)
            self._controller.set_info(
                _tr("Please enter your password on your device to continue"))
            self.backup_successful = False
            self.backup_failure = None
            self.worker_thread = PBDBThread(backup_function=self.start_device_backup)
            self.worker_thread.progress.connect(self.update_progress_bar)
            self.worker_thread.infoLbl.connect(self.update_progress_lbl)
            self.worker_thread.alert.connect(self.alert_message)
            self.worker_thread.finished.connect(self.finish_backup_thread)
            self.worker_thread.finished.connect(self.worker_thread.deleteLater)
            self.worker_thread.start()

    # -- progress / worker slots ------------------------------------------ #

    def update_progress_bar(self, percent):
        print(f'backup progress: {percent}')
        if percent == 0.0:
            self._controller.set_info(_tr("Preparing device for backup..."))
        else:
            self._controller.set_progress(int(percent))
            self._controller.set_info(_tr("Backing up...  {0:6.1f}%").format(percent))

    def update_progress_lbl(self, txt: str):
        # hacky workaround
        if txt.startswith('sqlite'):
            self.pbDBLbl.setText(txt)
        else:
            self._controller.set_info(txt)

    def finish_backup_thread(self):
        if self.backup_successful:
            self.update_savedIds_list()
            self._controller.set_next(visible=True, enabled=True)
        elif self.backup_failure:
            # "Backup Failed!" alone told the user nothing — say WHY (e.g. a torn
            # database copy) and what actually fixes it.
            QMessageBox.warning(self._widget_parent, self.windowTitle(), self.backup_failure)

    def alert_message(self, msg: ApplyAlertMessage):
        if msg.detailed_txt:
            QMessageBox.critical(self._widget_parent, msg.title, f"{msg.txt}\n\n{msg.detailed_txt}")
        else:
            QMessageBox.critical(self._widget_parent, msg.title, msg.txt)

    def start_device_backup(self, update_label=lambda x: None, update_progress=lambda x: None):
        asyncio.run(self._start_device_backup(update_label, update_progress))

    async def _start_device_backup(self, update_label=lambda x: None, update_progress=lambda x: None):
        try:
            # Local import: the restore chain pulls in pymobiledevice3, which
            # must not be loaded while the GUI is still starting up.
            from src.restore.posterboard_backup import (
                targeted_posterboard_database_backup,
            )
            db_result = await targeted_posterboard_database_backup(self.udid, update_label, update_progress)
            if not tweaks[TweakID.PosterBoard].config_manager.update_database_file(
                    db_result[0], self.udid, structure_version=db_result[1]):
                raise NuggetException("The database is not of the correct format!")
            update_label("sqlite: Selected")

            # re-enable next button
            self.backup_successful = True
            update_label("Success!")
        except Exception as e:
            # The pull retries a torn database copy on its own, so reaching here
            # means every attempt came back unusable — keep the reason for the
            # dialog the finish handler shows.
            self.backup_failure = getattr(e, "detailed_text", None) or str(e) or repr(e)
            update_label("Backup Failed!")
            print(repr(e))

    # -- compatibility with the old QWizard API ---------------------------- #

    def initializePage(self, id):
        self._initialize_page(id)

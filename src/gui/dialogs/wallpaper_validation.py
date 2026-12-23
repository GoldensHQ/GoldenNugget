"""Background package inspection with a saveable report."""


import json

from PySide6.QtCore import Property, QCoreApplication, QObject, Qt, Signal, Slot, QThread
from PySide6.QtWidgets import QFileDialog, QMessageBox

from src.controllers.wallpaper_validation import validate_wallpaper, validation_text
from src.gui.qml_support import QmlWindow
from src.gui.theme.theme_manager import connect_visible_theme
from src.utils.thread_affinity import pin_backend_thread


def _tr(text: str) -> str:
    return QCoreApplication.translate('Nugget', text)


class _InspectionThread(QThread):
    def __init__(self, path, version, parent):
        super().__init__(parent)
        self.path, self.version, self.report = path, version, None

    def run(self):
        pin_backend_thread()
        try:
            self.report = validate_wallpaper(self.path, self.version)
        except Exception as exc:
            self.report = {'error': str(exc)}


class _WallpaperValidationController(QObject):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._details = _tr('Checking archive integrity and package documents…')
        self._save_enabled = False
        self._close_enabled = False
        self._save_text = _tr('Save Report')
        self._close_text = _tr('Close')

    @Property(str, notify=changed)
    def detailsText(self) -> str:
        return self._details

    @Property(bool, notify=changed)
    def saveEnabled(self) -> bool:
        return self._save_enabled

    @Property(bool, notify=changed)
    def closeEnabled(self) -> bool:
        return self._close_enabled

    @Property(str, notify=changed)
    def saveText(self) -> str:
        return self._save_text

    @Property(str, notify=changed)
    def closeText(self) -> str:
        return self._close_text

    def set_details_text(self, text: str) -> None:
        self._details = text or ""
        self.changed.emit()

    def set_save_enabled(self, enabled: bool) -> None:
        self._save_enabled = bool(enabled)
        self.changed.emit()

    def set_close_enabled(self, enabled: bool) -> None:
        self._close_enabled = bool(enabled)
        self.changed.emit()

    @Slot()
    def save(self) -> None:
        if self._dialog is not None and self._save_enabled:
            self._dialog._save()

    @Slot()
    def close(self) -> None:
        if self._dialog is not None:
            self._dialog.reject()

    _dialog = None


class _DetailsProxy:
    """Compatibility wrapper for callers that used ``dialog.details`` as a widget."""

    def __init__(self, dialog: "WallpaperValidationDialog"):
        self._dialog = dialog

    def setPlainText(self, text: str) -> None:
        self._dialog._controller.set_details_text(text)

    def toPlainText(self) -> str:
        return self._dialog._controller.detailsText

    def setReadOnly(self, read_only: bool) -> None:
        pass

    def isReadOnly(self) -> bool:
        return True

    def setStyleSheet(self, style: str) -> None:
        pass


class _ButtonProxy:
    """Compatibility wrapper for callers that used a QPushButton attribute."""

    def __init__(self, dialog: "WallpaperValidationDialog", which: str):
        self._dialog = dialog
        self._which = which

    def _controller(self):
        return self._dialog._controller

    def setEnabled(self, enabled: bool) -> None:
        if self._which == "save":
            self._controller().set_save_enabled(enabled)
        else:
            self._controller().set_close_enabled(enabled)

    def isEnabled(self) -> bool:
        return (self._controller().saveEnabled if self._which == "save"
                else self._controller().closeEnabled)

    def setText(self, text: str) -> None:
        if self._which == "save":
            self._controller()._save_text = text or ""
        else:
            self._controller()._close_text = text or ""
        self._controller().changed.emit()

    def text(self) -> str:
        return (self._controller().saveText if self._which == "save"
                else self._controller().closeText)

    def click(self) -> None:
        if self.isEnabled():
            if self._which == "save":
                self._dialog._save()
            else:
                self._dialog.reject()

    def setStyleSheet(self, style: str) -> None:
        pass

    def show(self) -> None:
        self.setVisible(True)

    def hide(self) -> None:
        self.setVisible(False)

    def setVisible(self, visible: bool) -> None:
        self.setEnabled(bool(visible))

    def isVisible(self) -> bool:
        return self.isEnabled()


class WallpaperValidationDialog(QmlWindow):
    def __init__(self, path, version=None, parent=None):
        self._controller = _WallpaperValidationController()
        super().__init__(
            "wallpaper_validation.qml",
            {"wallpaperValidationController": self._controller},
            parent=parent,
            title=_tr('Check Wallpaper Package'),
            size=(760, 520),
            clear_color="bg_elevated",
        )
        self._controller.setParent(self)
        self._controller._dialog = self
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.details = _DetailsProxy(self)
        self.save = _ButtonProxy(self, "save")
        self.close_button = _ButtonProxy(self, "close")
        self._thread = _InspectionThread(path, version, self)
        self._thread.finished.connect(self._finished)
        self._thread.start()
        self._retheme()
        connect_visible_theme(self)

    def _finished(self):
        report = self._thread.report
        self._controller.set_details_text(
            report['error'] if 'error' in report else validation_text(report))
        self._controller.set_save_enabled(True)
        self._controller.set_close_enabled(True)

    def reject(self):
        if not self._thread.isRunning():
            super().reject()

    def closeEvent(self, event):
        if self._thread.isRunning():
            event.ignore()
        else:
            super().closeEvent(event)

    def _save(self):
        path, _ = QFileDialog.getSaveFileName(
            self, self.windowTitle(), 'wallpaper-report.json', 'JSON (*.json)')
        if path:
            try:
                with open(path, 'w', encoding='utf-8') as stream:
                    json.dump(self._thread.report, stream, ensure_ascii=False, indent=2)
            except OSError as exc:
                QMessageBox.critical(self._widget_parent, self.windowTitle(), str(exc))

    def _retheme(self):
        self.apply_theme()

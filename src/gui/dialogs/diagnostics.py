"""Editable preview of the local diagnostic bundle before export."""


import json

from PySide6.QtCore import Property, QCoreApplication, QObject, Qt, Signal, Slot
from PySide6.QtWidgets import QFileDialog, QMessageBox

from src.controllers.diagnostics import collect_diagnostics, write_diagnostics
from src.gui.qml_support import QmlWindow
from src.gui.theme.theme_manager import connect_visible_theme


def _tr(text: str) -> str:
    return QCoreApplication.translate('Nugget', text)


class _DiagnosticsController(QObject):
    changed = Signal()

    def __init__(self, preview_text: str, parent=None):
        super().__init__(parent)
        self._preview_text = preview_text
        self._description = _tr(
            'Review and edit the report before saving. Known credentials and '
            'device identifiers are removed. The archive is saved locally.')
        self._save_text = _tr('Save Diagnostic Archive')
        self._close_text = _tr('Close')

    @Property(str, notify=changed)
    def previewText(self) -> str:
        return self._preview_text

    @Property(str, notify=changed)
    def descriptionText(self) -> str:
        return self._description

    @Property(str, notify=changed)
    def saveText(self) -> str:
        return self._save_text

    @Property(str, notify=changed)
    def closeText(self) -> str:
        return self._close_text

    def set_preview_text(self, text: str) -> None:
        text = text or ""
        if text != self._preview_text:
            self._preview_text = text
            self.changed.emit()

    @Slot(str)
    def setPreviewText(self, text: str) -> None:
        self.set_preview_text(text)

    @Slot()
    def save(self) -> None:
        if self._dialog is not None:
            self._dialog._save()

    @Slot()
    def close(self) -> None:
        if self._dialog is not None:
            self._dialog.reject()

    _dialog = None


class _DetailsProxy:
    """Compatibility wrapper for callers that used ``dialog.preview`` as a widget."""

    def __init__(self, dialog: "DiagnosticsDialog"):
        self._dialog = dialog

    def setPlainText(self, text: str) -> None:
        self._dialog._controller.set_preview_text(text)

    def toPlainText(self) -> str:
        return self._dialog._controller.previewText

    def setStyleSheet(self, style: str) -> None:
        pass


class _ButtonProxy:
    """Compatibility wrapper for callers that used a QPushButton attribute."""

    def __init__(self, dialog: "DiagnosticsDialog", which: str):
        self._dialog = dialog
        self._which = which

    def setEnabled(self, enabled: bool) -> None:
        pass

    def isEnabled(self) -> bool:
        return True

    def setText(self, text: str) -> None:
        if self._which == "save":
            self._dialog._controller._save_text = text or ""
        else:
            self._dialog._controller._close_text = text or ""
        self._dialog._controller.changed.emit()

    def text(self) -> str:
        if self._which == "save":
            return self._dialog._controller.saveText
        return self._dialog._controller.closeText

    def click(self) -> None:
        if self._which == "save":
            self._dialog._save()
        else:
            self._dialog.reject()

    def setStyleSheet(self, style: str) -> None:
        pass


class DiagnosticsDialog(QmlWindow):
    def __init__(self, settings=None, manager=None, parent=None):
        preview_text = json.dumps(
            collect_diagnostics(settings, manager), ensure_ascii=False, indent=2)
        self._controller = _DiagnosticsController(preview_text)
        super().__init__(
            "diagnostics.qml",
            {"diagnosticsController": self._controller},
            parent=parent,
            title=_tr('Export Diagnostics'),
            size=(800, 580),
            clear_color="bg_elevated",
        )
        self._controller.setParent(self)
        self._controller._dialog = self
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.preview = _DetailsProxy(self)
        self.save_button = _ButtonProxy(self, "save")
        self.close_button = _ButtonProxy(self, "close")
        self._retheme()
        connect_visible_theme(self)

    def _save(self):
        try:
            report = json.loads(self.preview.toPlainText())
            if not isinstance(report, dict):
                raise ValueError(_tr('Report must be a JSON object.'))
            path, _ = QFileDialog.getSaveFileName(
                self._widget_parent, self.windowTitle(), 'GoldenNugget-diagnostics.zip', 'ZIP (*.zip)')
            if path:
                write_diagnostics(path, report)
                self.accept()
        except (ValueError, OSError) as exc:
            QMessageBox.critical(self._widget_parent, self.windowTitle(), str(exc))

    def _retheme(self):
        self.apply_theme()

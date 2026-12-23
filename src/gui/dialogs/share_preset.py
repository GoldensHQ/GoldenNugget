"""Share a preset as a QR code / text code, and import one back."""


import hashlib
import os
import tempfile

from PySide6.QtCore import (
    Property,
    QCoreApplication,
    QObject,
    Qt,
    QTimer,
    QUrl,
    Signal,
    Slot,
)
from PySide6.QtGui import QGuiApplication, QImage, QPixmap
from PySide6.QtWidgets import QFileDialog, QMessageBox

from src.controllers import share_code
from src.gui.qml_support import QmlWindow
from src.gui.theme import ColorThemeManager
from src.gui.theme.theme_manager import connect_visible_theme


def _tr(text):
    return QCoreApplication.translate("ShareCode", text)


def _error_text(error):
    return QCoreApplication.translate("ShareCode", str(error))


def _qr_pixmap(code, size=300):
    image = share_code.qr_image(code, module=8)
    height, width = image.shape
    qimage = QImage(image.data, width, height, width, QImage.Format.Format_Grayscale8).copy()
    return QPixmap.fromImage(qimage).scaled(
        size, size, Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.FastTransformation)


def _qr_temp_path(code) -> str:
    """Write the QR image to a temp PNG (QML cannot read a QPixmap)."""
    try:
        base = os.path.join(tempfile.gettempdir(), "goldennugget_share")
        os.makedirs(base, exist_ok=True)
        digest = hashlib.sha256(str(code).encode("utf-8")).hexdigest()[:16]
        path = os.path.join(base, f"qr_{digest}.png")
        if not os.path.exists(path):
            if not _qr_pixmap(code, 640).save(path, "PNG"):
                return ""
        return path
    except Exception:
        return ""


class _ShareCodeController(QObject):
    """QML-facing QR code, text code and copy/save actions."""

    changed = Signal()

    def __init__(self, dialog: "ShareCodeDialog"):
        super().__init__()
        self._dialog = dialog
        self._copy_text = _tr("Copy Code")

    @Property(str, notify=changed)
    def qrSource(self):
        path = getattr(self._dialog, "_qr_path", "")
        return QUrl.fromLocalFile(path).toString() if path else ""

    @Property(str, notify=changed)
    def codeText(self):
        return self._dialog.code

    @Property(str, notify=changed)
    def copyText(self):
        return self._copy_text

    def set_copy_text(self, text: str) -> None:
        self._copy_text = text
        self.changed.emit()

    @Slot()
    def copyCode(self) -> None:
        self._dialog._copy()

    @Slot()
    def saveQr(self) -> None:
        self._dialog._save()

    @Slot()
    def closeDialog(self) -> None:
        self._dialog.accept()


class ShareCodeDialog(QmlWindow):
    """QR code plus the same code as text, with copy and save actions."""

    def __init__(self, name, code, parent=None):
        self.code = code
        self.name = name
        self._qr_path = _qr_temp_path(code)
        self._controller = _ShareCodeController(self)
        title = _tr("Share “{0}”").format(name)
        super().__init__(
            "share_preset.qml",
            {
                "shareController": self._controller,
                "headingText": title,
                "hintText": _tr(
                    "Scan the QR code or send the text code. Anyone with GoldenNugget can "
                    "import it with Import Code. Templates, icon themes and wallpapers are "
                    "not included, since they are files on this computer."),
                "qrAccessible": _tr("QR code"),
                "codeAccessible": _tr("Share code"),
                "saveText": _tr("Save QR Image…"),
                "doneText": _tr("Done"),
            },
            parent=parent,
            title=title,
            size=(600, 640),
            clear_color="bg_primary",
        )
        self.setMinimumWidth(560)
        self.setObjectName("shareCode")
        self._copy_timer = QTimer(self)
        self._copy_timer.setSingleShot(True)
        self._copy_timer.setInterval(1500)
        self._copy_timer.timeout.connect(self._reset_copy_text)
        connect_visible_theme(self)

    def _retheme(self):
        self.apply_theme()

    def _copy(self):
        QGuiApplication.clipboard().setText(self.code)
        self._controller.set_copy_text(_tr("Copied"))
        self._copy_timer.start()

    def _reset_copy_text(self):
        self._controller.set_copy_text(_tr("Copy Code"))

    def _save(self):
        path, _ = QFileDialog.getSaveFileName(
            self._widget_parent, _tr("Save QR Image…"), f"{self.name}.png", _tr("PNG Images (*.png)"))
        if not path:
            return
        if not path.lower().endswith(".png"):
            path += ".png"
        if not _qr_pixmap(self.code, 640).save(path, "PNG"):
            QMessageBox.warning(self._widget_parent, self.windowTitle(), _tr("The image could not be saved."))


class _ImportCodeController(QObject):
    """QML-facing state and actions of the Import Code dialog."""

    changed = Signal()
    codeRequested = Signal(str)
    nameRequested = Signal(str)

    def __init__(self, dialog: "ImportCodeDialog"):
        super().__init__()
        self._dialog = dialog
        self._status = ""
        self._risk_title = ""
        self._risk_color = ""
        self._risk_factors = []

    # ---------- properties ----------

    @Property(str, notify=changed)
    def statusText(self):
        return self._status

    @Property(bool, notify=changed)
    def statusVisible(self):
        return bool(self._status)

    @Property(bool, notify=changed)
    def hasData(self):
        return self._dialog.data is not None

    @Property(str, notify=changed)
    def nameText(self):
        return self._dialog._name_text

    @Property(str, notify=changed)
    def riskTitle(self):
        return self._risk_title

    @Property(str, notify=changed)
    def riskColor(self):
        return self._risk_color

    @Property("QVariantList", notify=changed)
    def riskFactors(self):
        return list(self._risk_factors)

    def update(self) -> None:
        self.changed.emit()

    def set_status(self, text: str) -> None:
        self._status = text or ""
        self.changed.emit()

    def set_risk(self, title: str, color: str, factors: list) -> None:
        self._risk_title = title or ""
        self._risk_color = color or ""
        self._risk_factors = list(factors)
        self.changed.emit()

    def emit_code(self, text: str) -> None:
        self.codeRequested.emit(text or "")

    def emit_name(self, text: str) -> None:
        self.nameRequested.emit(text or "")

    # ---------- actions from QML ----------

    @Slot(str)
    def codeEdited(self, text: str) -> None:
        self._dialog._code_text = text or ""
        self._dialog._decode_text()

    @Slot(str)
    def nameEdited(self, text: str) -> None:
        self._dialog._name_text = text or ""

    @Slot()
    def paste(self) -> None:
        self._dialog._paste()

    @Slot()
    def openImage(self) -> None:
        self._dialog._open_image()

    @Slot()
    def preview(self) -> None:
        self._dialog._preview()

    @Slot()
    def importCode(self) -> None:
        self._dialog._import()

    @Slot()
    def cancel(self) -> None:
        self._dialog.reject()


class ImportCodeDialog(QmlWindow):
    """Paste a code or open a QR image, review the risk, then store it as a preset."""

    def __init__(self, preset_manager, device_version="", device_model="", hotload=None, parent=None):
        self.pm = preset_manager
        self.device_version = device_version
        self.device_model = device_model
        self.hotload = hotload
        self.data = None
        self.imported_name = None
        self._code_text = ""
        self._name_text = ""
        self._controller = _ImportCodeController(self)
        super().__init__(
            "import_code_dialog.qml",
            {
                "importController": self._controller,
                "headingText": _tr("Import Code"),
                "hintText": _tr(
                    "Paste a GoldenNugget share code, or open a screenshot or photo of its QR code. "
                    "The setup is saved as a new preset; nothing is applied until you load it."),
                "codePlaceholder": "GN1.…",
                "codeAccessible": _tr("Share code"),
                "pasteText": _tr("Paste"),
                "openImageText": _tr("Open QR Image…"),
                "namePlaceholder": _tr("Preset name"),
                "cancelText": _tr("Cancel"),
                "previewText": QCoreApplication.translate("DeviceTwin", "Preview on iPhone"),
                "importText": _tr("Import"),
            },
            parent=parent,
            title=_tr("Import Code"),
            size=(560, 660),
            clear_color="bg_primary",
        )
        self.setMinimumWidth(520)
        self.setObjectName("importCode")
        connect_visible_theme(self)
        self._show(None, "")

    def _retheme(self):
        self.apply_theme()

    def _paste(self):
        clipboard = QGuiApplication.clipboard()
        image = clipboard.image()
        if not image.isNull() and not clipboard.text().strip():
            self._decode_qimage(image)
        else:
            self._set_code(clipboard.text())

    def _set_code(self, text: str) -> None:
        self._code_text = text or ""
        self._controller.emit_code(self._code_text)

    def _set_name(self, text: str) -> None:
        self._name_text = text or ""
        self._controller.emit_name(self._name_text)

    def _open_image(self):
        path, _ = QFileDialog.getOpenFileName(
            self._widget_parent, _tr("Open QR Image…"), "", _tr("Images (*.png *.jpg *.jpeg *.bmp *.webp)"))
        if not path:
            return
        try:
            self._set_code(share_code.read_qr(path))
        except share_code.ShareCodeError as error:
            self._show(None, _error_text(error))

    def _decode_qimage(self, image):
        import numpy as np
        gray = image.convertToFormat(QImage.Format.Format_Grayscale8)
        width, height, stride = gray.width(), gray.height(), gray.bytesPerLine()
        array = np.frombuffer(gray.constBits(), dtype=np.uint8, count=stride * height)
        array = array.reshape(height, stride)[:, :width].copy()
        try:
            self._set_code(share_code.read_qr_array(array))
        except share_code.ShareCodeError as error:
            self._show(None, _error_text(error))

    def _decode_text(self):
        text = self._code_text
        if not text.strip():
            self._show(None, "")
            return
        try:
            data = self.pm.decode_share_code(text)
        except share_code.ShareCodeError as error:
            self._show(None, _error_text(error))
            return
        meta = data["metadata"]
        details = _tr("{0} tweak(s) turned on.").format(data["shared_count"])
        if meta.get("ios_version"):
            details += " " + _tr("Made on iOS {0}.").format(meta["ios_version"])
        if meta.get("description"):
            details += "\n" + meta["description"]
        if not self._name_text.strip():
            self._set_name(meta.get("name") or _tr("Shared Preset"))
        self._show(data, details)

    def _show(self, data, message):
        from src.controllers.risk_assessment import RiskLevel, assess
        self.data = data
        self._controller.set_status(message)
        risk_title = ""
        risk_color = ""
        risk_factors = []
        if data is not None:
            report = assess(data["tweaks"], self.device_version, self.device_model, hotload=self.hotload)
            risk_title = report.level.label()
            slot = {RiskLevel.LOW: "success",
                    RiskLevel.MEDIUM: "warning",
                    RiskLevel.HIGH: "error"}[report.level]
            risk_color = getattr(ColorThemeManager.instance().colors, slot)
            factors = report.sorted_factors()
            if not factors:
                risk_factors = [QCoreApplication.translate(
                    "RiskAssessment", "Nothing in this selection is known to cause problems.")]
            else:
                risk_factors = ["• " + factor.text for factor in factors[:4]]
                if len(factors) > 4:
                    risk_factors.append(QCoreApplication.translate(
                        "RiskAssessment", "…and {0} more").format(len(factors) - 4))
        self._controller.set_risk(risk_title, risk_color, risk_factors)
        self._controller.update()

    def _preview(self):
        if self.data is None:
            return
        from src.gui.dialogs.device_twin import show_twin
        show_twin(self, self.data["tweaks"], self.device_version, self.device_model,
                  title=self._name_text.strip())

    def _import(self):
        if self.data is None:
            return
        try:
            self.imported_name = self.pm.import_share_code(
                self._code_text, self._name_text.strip())
        except (share_code.ShareCodeError, OSError) as error:
            QMessageBox.critical(self._widget_parent, self.windowTitle(), _error_text(error))
            return
        self.accept()


def share_preset_flow(parent, pm, name) -> bool:
    try:
        code = pm.share_code(name)
    except share_code.ShareCodeError as error:
        QMessageBox.warning(parent, _tr("Share Preset"), _error_text(error))
        return False
    dialog = ShareCodeDialog(name, code, parent)
    dialog.exec()
    dialog.deleteLater()
    return True


def import_code_flow(parent, pm, window=None):
    """Returns the new preset's name, or None."""
    version = model = ""
    hotload = None
    manager = getattr(window, "device_manager", None)
    if manager is not None:
        from src.controllers.hotload import HotLoad
        version = manager.get_current_device_version() or ""
        model = manager.get_current_device_model() or ""
        hotload = HotLoad(manager.pref_manager.settings)
    dialog = ImportCodeDialog(pm, version, model, hotload, parent)
    accepted = dialog.exec() == 1  # QDialog.Accepted
    name = dialog.imported_name if accepted else None
    dialog.deleteLater()
    if name:
        QMessageBox.information(
            parent, _tr("Import Code"),
            QCoreApplication.translate("Nugget", "Preset \"{0}\" imported successfully.").format(name))
    return name

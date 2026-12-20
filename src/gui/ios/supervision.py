"""Supervision page.

Carries the supervision-related features moved out of Settings: enabling
supervision, the organization name, and the Skip Setup dependency that gates
them. The lock-screen supervision text tweak stays with the SpringBoard tweaks.

The page content is drawn by QML (``src/gui/qml/supervision_list.qml``) from a
:class:`SupervisionListModel`; this module owns the behavior (persisting the
preference, the organization name dialog and the dependency state).
"""
# QML-MIGRATION (host to be rewritten): content is QML; the QtWidgets host/chrome -> QtQuick/QML. See docs/QML_MIGRATION.md.


from PySide6.QtCore import QCoreApplication, Qt
from PySide6.QtWidgets import QDialog, QInputDialog, QVBoxLayout, QWidget

from src.gui.ios.supervision_model import (
    NOTE,
    SECTION,
    SWITCH,
    VALUE,
    SupervisionListModel,
    SupervisionRow,
)
from src.gui.ios.supervision_qml import SupervisionController, SupervisionListView
from src.gui.theme import ColorThemeManager, t


def _tr(text: str) -> str:
    return QCoreApplication.translate("Nugget", text)


class IOSSupervisionPage(QWidget):
    """iOS-style page for supervision controls."""

    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.window = window
        self.setObjectName("iosContainer")
        self._first_show = True

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.model = SupervisionListModel(self)
        self.controller = SupervisionController(self, self)
        self.view = SupervisionListView(self.model, self.controller, self)
        layout.addWidget(self.view, 1)

        ColorThemeManager.instance().theme_changed.connect(self._retheme)
        self._rebuild()
        self._retheme()

    # ------------------------------------------------------------------
    # rows
    # ------------------------------------------------------------------

    def _rebuild(self):
        pref = self.window.device_manager.pref_manager
        self.model.set_rows([
            SupervisionRow(NOTE, title=_tr(
                "Configure device supervision for Skip Setup. Supervision only "
                "takes effect when Skip Setup is enabled in Settings.")),
            SupervisionRow(SECTION, title=_tr("Supervision")),
            SupervisionRow(
                SWITCH, key="supervised",
                title=_tr("Enable Supervision * (requires Skip Setup)"),
                checked=bool(pref.supervised), enabled=bool(pref.skip_setup)),
            SupervisionRow(
                VALUE, key="organization",
                title=_tr("Enter Organization Name"),
                value=pref.organization_name or QCoreApplication.translate(
                    "MainWindow", "None"),
                enabled=bool(pref.skip_setup and pref.supervised),
                buttons=[_tr("Edit")]),
        ])
        self._sync_setting_dependencies()

    # ------------------------------------------------------------------
    # actions coming from QML
    # ------------------------------------------------------------------

    def _on_switch_toggled(self, key: str, checked: bool):
        if key != "supervised":
            return
        pref = self.window.device_manager.pref_manager
        pref.supervised = checked
        self.window.settings.setValue("supervised", checked)
        self._sync_setting_dependencies()
        self.window._sync_settings()

    def _on_row_button(self, key: str, index: int):
        if key == "organization" and index == 0:
            self._edit_organization_name()

    def _edit_organization_name(self):
        pref = self.window.device_manager.pref_manager
        dialog = QInputDialog(self)
        dialog.setWindowTitle(_tr("Enter Organization Name"))
        dialog.setLabelText(_tr("Enter value:"))
        dialog.setTextValue(pref.organization_name)
        dialog.setStyleSheet(t("text_input_dialog"))
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        text = dialog.textValue()
        self._on_org_name_edited(text)
        row = self.model.row_for_key("organization")
        if row is not None:
            row.value = text if text else QCoreApplication.translate(
                "MainWindow", "None")
            self.model.refresh_row(row)

    def _on_org_name_edited(self, text: str):
        pref = self.window.device_manager.pref_manager
        pref.organization_name = text
        self.window.settings.setValue("organization_name", text)
        self.window._sync_settings()

    # ------------------------------------------------------------------
    # state
    # ------------------------------------------------------------------

    def _sync_setting_dependencies(self):
        pref = self.window.device_manager.pref_manager
        switch = self.model.row_for_key("supervised")
        if switch is not None:
            switch.enabled = bool(pref.skip_setup)
            self.model.refresh_row(switch)
        organization = self.model.row_for_key("organization")
        if organization is not None:
            organization.enabled = bool(pref.skip_setup and pref.supervised)
            self.model.refresh_row(organization)

    def _retheme(self):
        self.view.apply_theme()
        self._sync_setting_dependencies()

    def showEvent(self, event):
        QWidget.showEvent(self, event)
        self._sync_setting_dependencies()
        if self._first_show:
            self._first_show = False
            self.setFocus(Qt.FocusReason.OtherFocusReason)

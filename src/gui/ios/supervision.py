"""Supervision page.

Carries the supervision-related features moved out of Settings: enabling
supervision, the organization name, and the Skip Setup dependency that gates
them. The lock-screen supervision text tweak stays with the SpringBoard tweaks.

The page content is drawn by QML (``src/gui/qml/supervision_list.qml``) from a
:class:`SupervisionListModel`; this module owns the behavior (persisting the
preference, the organization name prompt and the dependency state).
"""


from PySide6.QtCore import Property, QCoreApplication, QObject, Qt, Signal, Slot
from PySide6.QtWidgets import QVBoxLayout, QWidget

from src.gui.ios.supervision_model import (
    NOTE,
    SECTION,
    SWITCH,
    VALUE,
    SupervisionListModel,
    SupervisionRow,
)
from src.gui.ios.supervision_qml import SupervisionController, SupervisionListView
from src.gui.qml_support import QmlWindow
from src.gui.theme import ColorThemeManager
from src.gui.theme.theme_manager import connect_visible_theme


def _tr(text: str) -> str:
    return QCoreApplication.translate("Nugget", text)


class _TextInputController(QObject):
    """State and actions of the single-line prompt."""

    changed = Signal()

    def __init__(self, dialog: "_TextInputDialog", text: str, parent=None):
        super().__init__(parent)
        self._dialog = dialog
        self._text = text or ""

    @Property(str, notify=changed)
    def text(self) -> str:
        return self._text

    @Slot(str)
    def setText(self, text: str) -> None:
        self._text = text or ""
        self.changed.emit()

    @Slot()
    def accept(self) -> None:
        self._dialog.accept()

    @Slot()
    def cancel(self) -> None:
        self._dialog.reject()


class _TextInputDialog(QmlWindow):
    """Single-line text prompt (the QML replacement of ``QInputDialog``)."""

    def __init__(self, text: str, parent=None, *, title: str = "",
                 label: str = ""):
        self._controller = _TextInputController(self, text)
        super().__init__(
            "supervision_text_prompt.qml",
            {
                "dialogController": self._controller,
                "headingText": title,
                "labelText": label,
                "cancelText": _tr("Cancel"),
                "confirmText": _tr("OK"),
            },
            parent=parent,
            title=title,
            size=(460, 220),
            clear_color="bg_primary",
        )
        self.setMinimumWidth(400)
        connect_visible_theme(self)

    def value(self) -> str:
        return self._controller.text

    def _retheme(self) -> None:
        self.apply_theme()


class IOSSupervisionPage(SupervisionListView):
    """iOS-style page for supervision controls."""

    def __init__(self, window, parent=None):
        self.window = window
        self._first_show = True

        # Do not parent these to ``self`` yet: QmlPage.__init__ has not run,
        # so the object's QObject half does not exist. QmlPage.set_property
        # adopts both objects once the base is initialized.
        self.model = SupervisionListModel()
        self.controller = SupervisionController(self)
        super().__init__(self.model, self.controller, parent,
                         engine=window.ios_pages.qml_engine())
        self.view = self
        self.setObjectName("iosContainer")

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
        dialog = _TextInputDialog(
            pref.organization_name, self.window,
            title=_tr("Enter Organization Name"),
            label=_tr("Enter value:"))
        accepted = dialog.exec() == 1
        text = dialog.value()
        dialog.deleteLater()
        if not accepted:
            return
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
        self.apply_theme()
        self._sync_setting_dependencies()

    def on_shown(self):
        super().on_shown()
        self._sync_setting_dependencies()
        if self._first_show:
            self._first_show = False
            self.setFocus(Qt.FocusReason.OtherFocusReason)
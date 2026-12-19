"""Supervision page.

Carries the supervision-related features moved out of Settings: enabling
supervision, the organization name, and the Skip Setup dependency that gates
them. The lock-screen supervision text tweak stays with the SpringBoard tweaks.
"""

from PySide6.QtCore import QCoreApplication, QSize, Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from awesomeui.liquid.controls import PAGE_BOTTOM_INSET, LiquidCard, LiquidSwitch
from src.gui.theme import ColorThemeManager, t, theme_icon


class IOSSupervisionPage(QWidget):
    """iOS-style page for supervision controls."""

    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.window = window
        self.setObjectName("iosContainer")
        self._tm = ColorThemeManager.instance()
        self._first_show = True

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        content = QWidget()
        self._scroll.setWidget(content)
        layout.addWidget(self._scroll)

        self.content_layout = QVBoxLayout(content)
        self.content_layout.setContentsMargins(16, 16, 16, PAGE_BOTTOM_INSET)
        self.content_layout.setSpacing(10)

        # intro
        intro = QLabel(QCoreApplication.translate(
            "Nugget",
            "Configure device supervision for Skip Setup. Supervision only takes "
            "effect when Skip Setup is enabled in Settings.",
        ))
        intro.setWordWrap(True)
        self._style_label(intro, "muted_caption")
        self.content_layout.addWidget(intro)

        self.content_layout.addWidget(self._make_section_header(
            QCoreApplication.translate("Nugget", "Supervision")))

        pref = self.window.device_manager.pref_manager

        self.supervision_switch = self._make_switch(
            QCoreApplication.translate(
                "Nugget", "Enable Supervision * (requires Skip Setup)"),
            pref.supervised,
            self._make_setting_handler("supervised"),
        )

        self.organization_card = self._make_text_row(
            QCoreApplication.translate("Nugget", "Enter Organization Name"),
            pref.organization_name,
            self._on_org_name_edited,
        )

        self.content_layout.addStretch()

        self._sync_setting_dependencies()
        self._retheme()

    # ---------- small widget helpers (shared style of the iOS pages) ----------

    def _make_section_header(self, text):
        from awesomeui.controls import IOSSectionHeader

        return IOSSectionHeader(text)

    def _style_label(self, label, key):
        label.setProperty("theme_style_key", key)
        label.setStyleSheet(t(key))

    def _make_switch(self, title, checked, on_toggled):
        card = LiquidCard()
        row = QHBoxLayout(card)
        row.setContentsMargins(16, 12, 16, 12)
        row.setSpacing(12)
        label = QLabel(title)
        self._style_label(label, "row_title")
        label.setWordWrap(True)
        row.addWidget(label, 1)
        switch = LiquidSwitch(checked)
        switch.toggled.connect(on_toggled)
        row.addWidget(switch)
        self.content_layout.addWidget(card)
        return switch

    def _make_text_row(self, title, current, on_submit):
        c = self._tm.colors
        card = LiquidCard()
        row = QHBoxLayout(card)
        row.setContentsMargins(16, 12, 16, 12)
        row.setSpacing(12)

        label = QLabel(title)
        self._style_label(label, "row_title")
        row.addWidget(label, 1)

        self.org_value_lbl = QLabel(
            current if current else QCoreApplication.translate("MainWindow", "None"))
        self._style_label(self.org_value_lbl, "value_label")
        row.addWidget(self.org_value_lbl)

        edit_btn = QPushButton(self)
        edit_btn.setObjectName("settingsEditValue")
        edit_btn.setFixedSize(44, 36)
        edit_btn.setIcon(theme_icon(":/icon/edit-value.svg", c.text_secondary))
        edit_btn.setIconSize(QSize(19, 19))
        edit_btn.setStyleSheet(t("tweak_info_button"))
        edit_btn.setCursor(Qt.PointingHandCursor)
        edit_btn.setToolTip(QCoreApplication.translate("Nugget", "Edit organization name"))
        edit_btn.setAccessibleName(edit_btn.toolTip())
        edit_btn.clicked.connect(lambda: self._on_text_row_edit(title, on_submit))
        row.addWidget(edit_btn)

        self.content_layout.addWidget(card)
        return card

    def _on_text_row_edit(self, title, on_submit):
        dialog = QInputDialog(self)
        dialog.setWindowTitle(title)
        dialog.setLabelText(QCoreApplication.translate("Nugget", "Enter value:"))
        dialog.setTextValue(self.window.device_manager.pref_manager.organization_name)
        dialog.setStyleSheet(t("text_input_dialog"))
        if dialog.exec() == QDialog.DialogCode.Accepted:
            text = dialog.textValue()
            on_submit(text)
            self.org_value_lbl.setText(
                text if text else QCoreApplication.translate("MainWindow", "None"))

    def _make_setting_handler(self, pref_attr: str):
        pref = self.window.device_manager.pref_manager

        def handler(checked: bool):
            setattr(pref, pref_attr, checked)
            self.window.settings.setValue(pref_attr, checked)
            self._sync_setting_dependencies()
            self.window._sync_settings()

        return handler

    def _on_org_name_edited(self, text: str):
        pref = self.window.device_manager.pref_manager
        pref.organization_name = text
        self.window.settings.setValue("organization_name", text)
        self.window._sync_settings()

    # ---------- state ----------

    def _sync_setting_dependencies(self):
        pref = self.window.device_manager.pref_manager
        self.supervision_switch.parentWidget().setEnabled(pref.skip_setup)
        self.organization_card.setEnabled(pref.skip_setup and pref.supervised)

    def _retheme(self):
        c = ColorThemeManager.instance().colors
        self._scroll.setStyleSheet(
            f"background-color: {c.bg_primary}; border: none;")
        self._sync_setting_dependencies()

    def showEvent(self, event):
        QWidget.showEvent(self, event)
        self._sync_setting_dependencies()
        if self._first_show:
            self._first_show = False
            self.setFocus(Qt.OtherFocusReason)

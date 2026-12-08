"""Supervision page.

Carries the supervision-related features moved out of Settings: enabling
supervision, the organization name, and the Skip Setup dependency that gates
them. The lock-screen supervision text tweak stays with the SpringBoard tweaks.
"""

from PySide6.QtCore import QCoreApplication, Qt
from PySide6.QtWidgets import QLabel, QScrollArea, QVBoxLayout, QWidget

from awesomeui.liquid.controls import PAGE_BOTTOM_INSET
from src.gui.ios.settings import IOSSettingsPage
from src.gui.theme import ColorThemeManager


class IOSSupervisionPage(IOSSettingsPage):
    """iOS-style page for supervision controls."""

    def __init__(self, window, parent=None):
        # Build the QWidget base without running IOSSettingsPage.__init__,
        # which would recreate the whole Settings page.
        QWidget.__init__(self, parent)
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

        self.content_layout.addWidget(
            self._make_section_header(QCoreApplication.translate("Nugget", "Supervision"))
        )

        pref = self.window.device_manager.pref_manager

        self.supervision_switch = self._make_switch(
            QCoreApplication.translate("Nugget", "Enable Supervision * (requires Skip Setup)"),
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

    def _make_section_header(self, text):
        from awesomeui.controls import IOSSectionHeader
        return IOSSectionHeader(text)

    def _sync_setting_dependencies(self):
        pref = self.window.device_manager.pref_manager
        self.supervision_switch.parentWidget().setEnabled(pref.skip_setup)
        self.organization_card.setEnabled(pref.skip_setup and pref.supervised)

    def _retheme(self):
        c = ColorThemeManager.instance().colors
        self._scroll.setStyleSheet(
            f"background-color: {c.bg_primary}; border: none;"
        )
        self._sync_setting_dependencies()

    def showEvent(self, event):
        QWidget.showEvent(self, event)
        self._sync_setting_dependencies()
        if self._first_show:
            self._first_show = False
            self.setFocus(Qt.OtherFocusReason)
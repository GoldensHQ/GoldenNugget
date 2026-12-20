"""Daemons page.

The rows are drawn by the shared QML control list (see
``src/gui/ios/daemons_qml.py``), so the page itself only hosts the content
widget and keeps the lazy-build API the main window expects.
"""
# QML-MIGRATION (host to be rewritten): content is QML; the QtWidgets host/chrome -> QtQuick/QML. See docs/QML_MIGRATION.md.


from __future__ import annotations

from PySide6.QtWidgets import QVBoxLayout, QWidget

from src.gui.ios.daemons_qml import QmlDaemonsContent
from src.gui.theme import ColorThemeManager

# Historical name: tools and older callers refer to the content widget by it.
IOSDaemonsContent = QmlDaemonsContent


class IOSDaemonsPage(QWidget):
    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.window = window
        self.setObjectName("iosContainer")
        self.content = None
        self._applied_theme_revision = ColorThemeManager.instance().revision

        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)

    def prepare_content(self, *, finish=True):
        if self.content is None:
            self.content = QmlDaemonsContent(self.window, self)
            self._layout.addWidget(self.content)
            self._applied_theme_revision = ColorThemeManager.instance().revision
        return self.content

    def showEvent(self, event):
        self.prepare_content()
        super().showEvent(event)
        self.refresh_from_tweaks()

    def refresh_from_tweaks(self):
        if self.content is not None:
            self.content.refresh_from_tweaks()

    def nav_categories(self):
        return self.prepare_content().nav_categories()

    def _retheme(self):
        if self.content is not None:
            self.content._retheme()

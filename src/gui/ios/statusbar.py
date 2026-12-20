"""Status Bar page.

The rows are drawn by the shared QML control list (see
``src/gui/ios/statusbar_qml.py``); this module keeps the page host and the
lazy-build API the main window expects.
"""
# QML-MIGRATION (host to be rewritten): content is QML; the QtWidgets host/chrome -> QtQuick/QML. See docs/QML_MIGRATION.md.


from __future__ import annotations

from PySide6.QtWidgets import QVBoxLayout, QWidget

from src.gui.theme import ColorThemeManager


class IOSStatusBarPage(QWidget):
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
            from src.gui.ios.statusbar_qml import QmlStatusBarContent
            self.content = QmlStatusBarContent(self.window, self)
            self._layout.addWidget(self.content)
            self._applied_theme_revision = ColorThemeManager.instance().revision
        return self.content

    def showEvent(self, event):
        content = self.prepare_content()
        super().showEvent(event)
        # The page outlives device changes, so re-gate every time it is shown.
        if content._built_version != content._current_version():
            content.rebuild()
        else:
            content.refresh_from_state()

    def refresh_from_tweaks(self):
        if self.content is not None:
            self.content.refresh_from_state()

    def nav_categories(self):
        return self.prepare_content().nav_categories()

    def _retheme(self):
        if self.content is not None:
            self.content._retheme()

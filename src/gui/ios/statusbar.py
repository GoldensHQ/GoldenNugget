"""Status Bar page.

The page is the QML view itself: the rows are drawn by the shared QML control
list and the page chrome (master switch) lives in
``src/gui/qml/statusbar_page.qml`` (see ``src/gui/ios/statusbar_qml.py``).
"""


from __future__ import annotations

from src.gui.ios.statusbar_qml import QmlStatusBarContent


class IOSStatusBarPage(QmlStatusBarContent):
    """The main-window Status Bar page, drawn by ``statusbar_page.qml``."""

    def __init__(self, window, parent=None):
        super().__init__(window, parent)
        self.setObjectName("iosContainer")
        # The apply/settings mixins reach the page content through ``.content``.
        self.content = self

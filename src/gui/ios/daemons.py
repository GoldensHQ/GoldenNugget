"""Daemons page.

The page is the QML view itself: the rows are drawn by the shared QML control
list and the page chrome (search, filter, master switch) lives in
``src/gui/qml/daemons_page.qml`` (see ``src/gui/ios/daemons_qml.py``).
"""


from __future__ import annotations

from src.gui.ios.daemons_qml import QmlDaemonsContent

# Historical name: tools and older callers refer to the content widget by it.
IOSDaemonsContent = QmlDaemonsContent


class IOSDaemonsPage(QmlDaemonsContent):
    """The main-window Daemons page, drawn by ``daemons_page.qml``."""

    def __init__(self, window, parent=None):
        super().__init__(window, parent)
        self.setObjectName("iosContainer")
        # The apply/settings mixins reach the page content through ``.content``.
        self.content = self

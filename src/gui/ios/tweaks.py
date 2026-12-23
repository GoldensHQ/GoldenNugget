"""Tweaks pages.

The rows are drawn by the shared QML tweak list (see
``src/gui/ios/tweaks_qml.py``), so these page classes only wire the content to
the lazy-build API the main window expects.
"""

from __future__ import annotations

from src.gui.ios.tweaks_qml import QmlTweaksContent
from src.tweaks.registry import Section


class IOSSectionContent(QmlTweaksContent):
    """One or more registry sections, rendered by the shared QML tweak list."""


class IOSTweaksPage(IOSSectionContent):
    """Main Tweaks page (every section except PosterBoard)."""

    def __init__(self, window, parent=None):
        super().__init__(
            window,
            [section for section in Section if section != Section.POSTERBOARD],
            parent,
        )
        self.setObjectName("iosContainer")
        # The autosave/apply mixins reach the content through ``page.content``.
        self.content = self
        self._retheme()


class IOSSectionPage(IOSSectionContent):
    """Standalone iOS-style page for a single tweak section."""

    def __init__(self, window, section: Section, parent=None):
        self.section = section
        super().__init__(window, [section], parent)
        self.setObjectName("iosContainer")
        self.content = self
        self._retheme()
"""The one QML page stack of the main window.

Every page is a :class:`~src.gui.qml_support.QmlPage`: a Python controller whose
view is a QML item created from the shared engine. :class:`PageStack` owns the
single ``QQuickWidget`` scene (``page_stack.qml``), parents each page item into
it and switches pages by toggling visibility.

The API mirrors the ``QStackedWidget`` surface the window and mixins use
(``count``, ``widget``, ``currentIndex``, ``currentWidget``, ``setCurrentIndex``,
``indexOf``, ``insertWidget``, ``removeWidget``, ``currentChanged``, iteration),
so navigation code did not change when the widget stack went away.
"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtQuick import QQuickItem
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import QVBoxLayout, QWidget

from src.gui.qml_support import QmlPage, install_context, qml_url
from src.gui.theme import ColorThemeManager


class PageStack(QWidget):
    """Index-addressable stack of QML pages inside one QML scene."""

    currentChanged = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pages: list = []
        self._overlays: list = []
        self._current = -1
        self._shown = None
        self._sheet = ""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self._quick = QQuickWidget(self)
        self._quick.setResizeMode(QQuickWidget.ResizeMode.SizeRootObjectToView)
        install_context(self._quick)
        self._quick.setSource(qml_url("page_stack.qml"))
        self._quick.setClearColor(ColorThemeManager.instance().colors.bg_primary)
        self._root = self._quick.rootObject()
        layout.addWidget(self._quick)
        if self._root is not None:
            self._root.widthChanged.connect(self._sync_sizes)
            self._root.heightChanged.connect(self._sync_sizes)
            # The shared header lives in navSlot above pageHost. Toggling it
            # resizes pageContainer without changing the root geometry, and
            # page items are sized explicitly by _sync_sizes — without following
            # the container, their height lags a navigation behind and returning
            # to Home leaves a blank strip under the dock the height of the
            # last header.
            container = self._container()
            container.widthChanged.connect(self._sync_sizes)
            container.heightChanged.connect(self._sync_sizes)
        ColorThemeManager.instance().theme_changed.connect(self._on_theme_changed)

    # ---------- QML scene ----------

    def qml_engine(self):
        """The engine every QML page must be created from."""
        return self._quick.engine()

    def root_item(self):
        return self._root

    def set_content_max_width(self, width: int) -> None:
        if self._root is not None:
            self._root.setProperty("contentMaxWidth", int(width))

    def container_item(self):
        return self._container()

    def _container(self):
        container = self._root.findChild(QQuickItem, "pageContainer") if self._root else None
        return container or self._root

    def mount_overlay(self, item) -> None:
        """Parent a window-level overlay (the dock) above the pages."""
        if self._root is None or item is None:
            return
        item.setParentItem(self._root)
        item.setZ(10)
        self._overlays.append(item)
        self._sync_sizes()

    def mount_nav(self, item) -> None:
        """Parent the shared header into the scene's nav slot."""
        slot = self._root.findChild(QQuickItem, "navSlot") if self._root else None
        if slot is None:
            return
        item.setParentItem(slot)

        def sync():
            try:
                item.setWidth(slot.width())
                slot.setHeight(item.implicitHeight() if item.isVisible() else 0)
            except RuntimeError:
                pass

        item.implicitHeightChanged.connect(sync)
        item.visibleChanged.connect(sync)
        slot.widthChanged.connect(sync)
        sync()

    # ---------- stack API ----------

    def count(self) -> int:
        return len(self._pages)

    def currentIndex(self) -> int:
        return self._current

    def currentWidget(self):
        return self._page(self._current)

    def widget(self, index: int):
        return self._page(index)

    def indexOf(self, page) -> int:
        try:
            return self._pages.index(page)
        except ValueError:
            return -1

    def addWidget(self, page) -> int:
        return self.insertWidget(len(self._pages), page)

    def insertWidget(self, index: int, page) -> int:
        if not isinstance(page, QmlPage):
            raise TypeError(
                "PageStack only accepts QmlPage entries; convert the page "
                f"instead of adding {type(page).__name__}")
        index = max(0, min(int(index), len(self._pages)))
        self._pages.insert(index, page)
        if self._root is not None:
            page.item.setParentItem(self._container())
            page.item.setVisible(False)
        if self._current < 0:
            # Like QStackedWidget: the first page becomes current silently.
            self._current = 0
            self._route()
        elif index == self._current:
            self._route()
        elif index < self._current:
            self._current += 1
        return index

    def removeWidget(self, page) -> None:
        index = self.indexOf(page)
        if index < 0:
            return
        self._pages.pop(index)
        item = getattr(page, "item", None)
        if item is not None:
            item.setParentItem(None)
        if index < self._current:
            self._current -= 1
        elif index == self._current:
            if self._shown is page:
                self._shown = None
            self._current = min(index, len(self._pages) - 1)
            self._route()

    def setCurrentIndex(self, index: int) -> None:
        if not isinstance(index, int) or index < 0 or index >= len(self._pages):
            return
        if index == self._current:
            return
        self._current = index
        self._route()
        self.currentChanged.emit(index)

    def __iter__(self):
        return iter(self._pages)

    # ---------- stylesheet compatibility ----------

    def setStyleSheet(self, sheet: str) -> None:
        # Kept because the window applies its page background once; QML pages
        # paint from themePalette instead.
        self._sheet = sheet or ""

    def styleSheet(self) -> str:
        return self._sheet

    # ---------- routing ----------

    def _page(self, index: int):
        if 0 <= index < len(self._pages):
            return self._pages[index]
        return None

    def _route(self) -> None:
        page = self._page(self._current)
        if page is self._shown:
            return
        if self._shown is not None:
            hook = getattr(self._shown, "on_hidden", None)
            if callable(hook):
                hook()
        if page is not None:
            self._sync_sizes()
            for other in self._pages:
                item = getattr(other, "item", None)
                if item is not None:
                    item.setVisible(other is page)
            hook = getattr(page, "on_shown", None)
            if callable(hook):
                hook()
        self._shown = page

    def _sync_sizes(self, *_args) -> None:
        if self._root is None:
            return
        container = self._container()
        width = max(0, container.width())
        height = max(0, container.height())
        for page in self._pages:
            if getattr(page, "_fixed_size", None) is not None:
                continue
            item = getattr(page, "item", None)
            if item is not None:
                item.setWidth(width)
                item.setHeight(height)
        for item in self._overlays:
            try:
                item.setWidth(max(0, self._root.width()))
                item.setHeight(max(0, self._root.height()))
            except RuntimeError:
                pass

    # ---------- events ----------

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._sync_sizes()

    def showEvent(self, event):
        super().showEvent(event)
        self._sync_sizes()

    def _on_theme_changed(self) -> None:
        colors = ColorThemeManager.instance().colors
        self._quick.setClearColor(colors.bg_primary)

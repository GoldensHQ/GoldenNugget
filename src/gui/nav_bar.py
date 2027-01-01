"""Shared page header, drawn by ``nav_bar.qml``.

The QtWidgets ``LiquidNavBar`` is gone: this controller drives the QML item
mounted at the top of the page stack (``PageStack.mount_nav``) and keeps the
method surface the window, the mixins and the chrome call.
"""

import time

from PySide6.QtCore import QCoreApplication, QObject

from src.gui.qml_support import QmlPage
from src.gui.theme import ColorThemeManager
from src.gui.window_chrome import CONTROLS_RIGHT


class NavBar(QmlPage):
    """Title, back capsule, category pills and right-hand actions."""

    def __init__(self, engine, title: str = "", parent=None, on_back=None):
        self._title = title or ""
        self._icon_path = ""
        self._back_visible = True
        self._categories: list = []
        self._right_actions: list = []
        self._selected = -1
        self._leading = 0
        self._trailing = 0
        self._on_back = on_back
        self.selection_started = 0.0
        super().__init__(engine, "nav_bar.qml", parent=parent)
        self.item.setProperty("topMargin", 8 if CONTROLS_RIGHT else 44)
        self.item.backClicked.connect(self._back)
        self.item.categoryClicked.connect(self._category)
        self.item.rightActionClicked.connect(self._right_action)
        self._push()

    # ---------- pushing state ----------

    def _push(self) -> None:
        item = self.item
        item.setProperty("title", self._title)
        item.setProperty("iconPath", self._icon_path)
        item.setProperty("backVisible", self._back_visible)
        item.setProperty("backText", QCoreApplication.translate("Nugget", "Back"))
        item.setProperty("leadingInset", self._leading)
        item.setProperty("trailingInset", self._trailing)
        item.setProperty("selectedCategory", self._selected)
        item.setProperty("categories", [
            {"label": label} for label, _ in self._categories])
        item.setProperty("rightActions", [
            {"text": entry[0],
             "danger": len(entry) > 2 and entry[2] == "danger"}
            for entry in self._right_actions
        ])

    # ---------- actions from QML ----------

    def _back(self) -> None:
        if callable(self._on_back):
            self._on_back()

    def _category(self, index: int) -> None:
        if not (0 <= index < len(self._categories)):
            return
        self.selection_started = time.monotonic()
        self.set_selected_category(index)
        callback = self._categories[index][1]
        if callable(callback):
            callback()

    def set_selected_category(self, index: int) -> None:
        """Highlight one category pill without invoking its jump callback."""
        if not (isinstance(index, int) and 0 <= index < len(self._categories)):
            index = -1
        if index == self._selected:
            return
        self._selected = index
        self.item.setProperty("selectedCategory", index)

    def _right_action(self, index: int) -> None:
        if 0 <= index < len(self._right_actions):
            callback = self._right_actions[index][1]
            if callable(callback):
                callback()

    def selected_index(self) -> int:
        return self._selected

    # ---------- window / mixin API ----------

    def set_title(self, title: str) -> None:
        self._title = title or ""
        self.item.setProperty("title", self._title)

    def set_icon(self, path) -> None:
        self._icon_path = path or ""
        self.item.setProperty("iconPath", self._icon_path)

    def set_back_visible(self, visible: bool) -> None:
        self._back_visible = bool(visible)
        self.item.setProperty("backVisible", self._back_visible)

    def set_categories(self, categories, selected: int = -1) -> None:
        self._categories = list(categories or ())
        if not (isinstance(selected, int) and 0 <= selected < len(self._categories)):
            selected = -1
        self._selected = selected
        self.item.setProperty("selectedCategory", selected)
        self.item.setProperty("categories", [
            {"label": label} for label, _ in self._categories])

    def set_right_actions(self, actions) -> None:
        self._right_actions = list(actions or ())
        self.item.setProperty("rightActions", [
            {"text": entry[0],
             "danger": len(entry) > 2 and entry[2] == "danger"}
            for entry in self._right_actions
        ])

    def set_right_action(self, text, callback) -> None:
        self.set_right_actions([(text, callback)])

    def clear_right_action(self) -> None:
        self._right_actions = []
        self.item.setProperty("rightActions", [])

    def set_leading_inset(self, px: int) -> None:
        self._leading = max(0, int(px))
        self.item.setProperty("leadingInset", self._leading)

    def set_trailing_inset(self, px: int) -> None:
        self._trailing = max(0, int(px))
        self.item.setProperty("trailingInset", self._trailing)

    def _retheme(self) -> None:
        self.apply_theme()

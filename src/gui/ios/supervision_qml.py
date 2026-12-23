"""QML view and adapter for the Supervision page.

The page keeps every decision (persisting the switch, the organization name,
the Skip Setup dependency) in ``src/gui/ios/supervision.py``. This module only
owns the plumbing: the QML view with its theme palette, and a controller
object whose slots the QML delegates call.
"""


from __future__ import annotations

from PySide6.QtCore import QObject, Slot

from src.gui.ios.supervision_model import SupervisionListModel
from src.gui.qml_support import QmlPage


class SupervisionController(QObject):
    """QML-facing adapter: forwards row actions to the Supervision page."""

    def __init__(self, page, parent=None):
        super().__init__(parent)
        self._page = page

    @Slot(str, bool)
    def toggle(self, key: str, checked: bool) -> None:
        self._page._on_switch_toggled(key, checked)

    @Slot(str, int)
    def button(self, key: str, index: int) -> None:
        self._page._on_row_button(key, index)


class SupervisionListView(QmlPage):
    """QML view: row model, controller and theme palette."""

    def __init__(self, model: SupervisionListModel,
                 controller: SupervisionController, parent=None, *, engine=None):
        # Room at the end of the list so the last row clears the floating dock.
        from awesomeui.liquid.controls import PAGE_BOTTOM_INSET

        super().__init__(
            engine,
            "supervision_list.qml",
            {
                "supervisionModel": model,
                "supervisionController": controller,
                "bottomInset": PAGE_BOTTOM_INSET,
            },
            parent=parent,
            clear_color="bg_primary",
        )
        self._model = model
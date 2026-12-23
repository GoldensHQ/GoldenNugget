"""QML view and adapter for the Templates page.

The page keeps every decision (importing, deleting, option values, previews,
community tweak state) in ``src/gui/ios/templates.py``. This module only owns
the plumbing: the QML view with its theme palette, and a controller object
whose slots the QML delegates call.
"""


from __future__ import annotations

from PySide6.QtCore import QObject, Slot

from src.gui.ios.templates_model import TemplateListModel
from src.gui.qml_support import QmlPage


class TemplatesController(QObject):
    """QML-facing adapter: forwards row actions to the Templates page."""

    def __init__(self, page, parent=None):
        super().__init__(parent)
        self._page = page

    @Slot(str)
    def activate(self, key: str) -> None:
        self._page._activate_row(key)

    @Slot(str)
    def toggleTemplate(self, key: str) -> None:
        self._page._toggle_template(key)

    @Slot(str)
    def removeTemplate(self, key: str) -> None:
        self._page._remove_template(key)

    @Slot(str, bool)
    def switchToggled(self, key: str, checked: bool) -> None:
        self._page._switch_toggled(key, checked)

    @Slot(str, str)
    def textChanged(self, key: str, text: str) -> None:
        self._page._text_changed(key, text)

    @Slot(str, int)
    def comboSelected(self, key: str, index: int) -> None:
        self._page._combo_selected(key, index)

    @Slot(str, int)
    def multiToggled(self, key: str, index: int) -> None:
        self._page._multi_toggled(key, index)

    @Slot(str, int, float)
    def sliderMoved(self, key: str, index: int, value: float) -> None:
        self._page._slider_moved(key, index, value)

    @Slot(str)
    def colorPicked(self, key: str) -> None:
        self._page._color_picked(key)

    @Slot(str)
    def filePicked(self, key: str) -> None:
        self._page._file_picked(key)


class TemplateListView(QmlPage):
    """QML view: row model, controller and theme palette."""

    def __init__(self, model: TemplateListModel, controller: TemplatesController,
                 parent=None, *, engine=None):
        # Room at the end of the list so the last row clears the floating dock.
        from awesomeui.liquid.controls import PAGE_BOTTOM_INSET

        super().__init__(
            engine,
            "template_list.qml",
            {
                "templateModel": model,
                "templateController": controller,
                "bottomInset": PAGE_BOTTOM_INSET,
            },
            parent=parent,
            clear_color="bg_primary",
        )
        self._model = model
        self._controller = controller
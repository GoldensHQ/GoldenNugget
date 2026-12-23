"""QML view for the shared control list.

The Daemons and Status Bar pages feed a :class:`ControlListModel` into
``src/gui/qml/control_list.qml``. This widget owns the QML setup: the model,
the theme palette, the guide card text and the empty hint -- the same contract
``TweakListView`` gives the Tweaks list.
"""
# QML-MIGRATION (host to be rewritten): content is QML; the QtWidgets host/chrome -> QtQuick/QML. See docs/QML_MIGRATION.md.


from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtQuick import QQuickItem

from awesomeui.liquid.controls import PAGE_BOTTOM_INSET
from src.gui.ios.control_model import ControlIconProvider, ControlListModel
from src.gui.qml_support import QmlView, theme_palette

# Colour of the "NEW" badge; control_list.qml reads it from the palette.
_BADGE_COLOR = "#c62828"


class ControlListView(QmlView):
    """QML list of control cards (headers, switches, value chips)."""

    def __init__(self, model: ControlListModel, parent=None):
        super().__init__(
            "control_list.qml",
            {
                "controlModel": model,
                "iconVersion": 0,
                "emptyHint": "",
                "guideTitle": "",
                "guideDescription": "",
                "guideFavorite": "",
                "guideCautions": "",
                "guideEnabled": "",
                "guideDisabled": "",
                "bottomInset": PAGE_BOTTOM_INSET,
            },
            parent=parent,
            clear_color="bg_primary",
            image_providers={"tweakicon": ControlIconProvider()},
        )
        self._model = model
        self._icon_version = 0
        self._guide_counts = (0, 0)
        self._qml_list = None
        root = self.quick.rootObject()
        if root is not None:
            self._qml_list = root.findChild(QQuickItem, "controlList")

    def _palette(self) -> dict:
        return {**theme_palette(), "badge": _BADGE_COLOR}

    def _list(self):
        if self._qml_list is None:
            root = self.quick.rootObject()
            if root is not None:
                self._qml_list = root.findChild(QQuickItem, "controlList")
        return self._qml_list

    def save_scroll(self) -> float:
        lst = self._list()
        if lst is None:
            return 0.0
        try:
            return float(lst.property("contentY"))
        except (TypeError, ValueError):
            return 0.0

    def restore_scroll(self, y: float) -> None:
        lst = self._list()
        if lst is None:
            return
        saved = float(y)

        def _do():
            target = self._list()
            if target is None:
                return
            try:
                max_y = max(0.0, float(target.property("contentHeight"))
                            - float(target.property("height")))
            except (TypeError, ValueError):
                max_y = 0.0
            target.setProperty("contentY", max(0.0, min(saved, max_y)))

        QTimer.singleShot(0, _do)

    def apply_theme(self) -> None:
        super().apply_theme()
        # Bump the icon version so every themed icon re-requests its image
        # from the provider after an accent change.
        version = getattr(self, "_icon_version", -1) + 1
        self._icon_version = version
        self.quick.engine().rootContext().setContextProperty(
            "iconVersion", version)

    def set_empty_hint(self, text: str) -> None:
        self.quick.engine().rootContext().setContextProperty("emptyHint", text)

    def set_whole_card_toggle(self, enabled: bool) -> None:
        self._model._set_whole_card_toggle(bool(enabled))

    def set_guide(self, title: str, description: str, favorite: str,
                  cautions: str) -> None:
        """Text of the information card in the list header."""
        context = self.quick.engine().rootContext()
        context.setContextProperty("guideTitle", title)
        context.setContextProperty("guideDescription", description)
        context.setContextProperty("guideFavorite", favorite)
        context.setContextProperty("guideCautions", cautions)
        self.set_guide_counts(*self._guide_counts)

    def set_guide_counts(self, enabled: int, total: int) -> None:
        self._guide_counts = (enabled, total)
        context = self.quick.engine().rootContext()
        context.setContextProperty(
            "guideEnabled", str(self.tr("Enabled: {0}")).format(enabled))
        context.setContextProperty(
            "guideDisabled", str(self.tr("Disabled: {0}")).format(total - enabled))

    def jump_to_row(self, row: int) -> None:
        root = self.quick.rootObject()
        if root is None:
            return
        root.setProperty("jumpTarget", int(row))

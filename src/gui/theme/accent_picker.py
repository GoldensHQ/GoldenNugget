"""Accent-colour controller for the QML accent picker.

The swatch row itself is a pure QML component
(``src/gui/qml/accent_picker.qml``); this module only holds the translated
swatch data and the selection behaviour the component calls into.  It keeps
the historical ``AccentPicker`` API (``accent_changed``, ``_on_click``,
``_buttons``, ``sizeHint``) so callers that used the old widget keep working.
"""

from __future__ import annotations

from PySide6.QtCore import (
    QT_TRANSLATE_NOOP,
    Property,
    QCoreApplication,
    QObject,
    QSize,
    Signal,
    Slot,
)

from src.gui.theme.colors import ACCENT_PRESETS
from src.gui.theme.theme_manager import ColorThemeManager

# Tooltip names, declared for lupdate; translated where the tooltip is set.
_ACCENT_NAMES = {
    "blue": QT_TRANSLATE_NOOP("Nugget", "Blue"),
    "purple": QT_TRANSLATE_NOOP("Nugget", "Purple"),
    "pink": QT_TRANSLATE_NOOP("Nugget", "Pink"),
    "red": QT_TRANSLATE_NOOP("Nugget", "Red"),
    "orange": QT_TRANSLATE_NOOP("Nugget", "Orange"),
    "yellow": QT_TRANSLATE_NOOP("Nugget", "Yellow"),
    "green": QT_TRANSLATE_NOOP("Nugget", "Green"),
    "teal": QT_TRANSLATE_NOOP("Nugget", "Teal"),
}


def _tr(text: str) -> str:
    return QCoreApplication.translate("Nugget", text)


class _SwatchProxy:
    """Compatibility wrapper for callers that touched ``_buttons[name]``."""

    def __init__(self, dialog: "AccentPicker", name: str):
        self._dialog = dialog
        self._name = name

    def isChecked(self) -> bool:
        return ColorThemeManager.instance().accent_name == self._name

    def isCheckable(self) -> bool:
        return True

    def click(self) -> None:
        self._dialog._on_click(self._name)

    def setChecked(self, checked: bool) -> None:
        if checked and not self.isChecked():
            self._dialog._on_click(self._name)

    def toolTip(self) -> str:
        return _tr(_ACCENT_NAMES.get(self._name, self._name.capitalize()))

    def setStyleSheet(self, style: str) -> None:
        pass

    def setEnabled(self, enabled: bool) -> None:
        pass

    def isEnabled(self) -> bool:
        return True


class AccentPicker(QObject):
    """Controller behind the pure-QML accent swatch row.

    ``swatches`` is the model the QML ``Repeater`` reads and ``choose`` is the
    slot a swatch calls; ``accent_changed`` mirrors the old widget signal.
    """

    accent_changed = Signal(str)
    changed = Signal()

    _SIZE = 32

    def __init__(self, parent=None):
        super().__init__(parent)
        self._tm = ColorThemeManager.instance()
        self._buttons = {
            name: _SwatchProxy(self, name) for name in ACCENT_PRESETS
        }
        self._tm.theme_changed.connect(self._retheme)

    # ------------------------------------------------------------------
    # QML API
    # ------------------------------------------------------------------

    @Property("QVariantList", notify=changed)
    def swatches(self) -> list:
        manager = ColorThemeManager.instance()
        return [
            {
                "name": name,
                "color": ACCENT_PRESETS[name][0],
                "tooltip": _tr(_ACCENT_NAMES.get(name, name.capitalize())),
                "selected": name == manager.accent_name,
            }
            for name in ACCENT_PRESETS
        ]

    @Slot(str)
    def choose(self, name: str) -> None:
        self._on_click(name)

    # ------------------------------------------------------------------
    # behaviour
    # ------------------------------------------------------------------

    def sizeHint(self) -> QSize:
        width = (len(ACCENT_PRESETS) * self._SIZE
                 + max(0, len(ACCENT_PRESETS) - 1) * 10)
        return QSize(width, self._SIZE)

    def _on_click(self, name: str):
        self._tm.set_accent(name)
        self._highlight_selected()
        self.accent_changed.emit(name)

    def _highlight_selected(self):
        self._retheme()

    def _retheme(self):
        self.changed.emit()

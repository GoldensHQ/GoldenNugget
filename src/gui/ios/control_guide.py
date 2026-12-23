# QML-MIGRATION (host to be rewritten): content is QML; the QtWidgets host/chrome -> QtQuick/QML. See docs/QML_MIGRATION.md.

from PySide6.QtCore import Property, QCoreApplication, QObject, Signal
from PySide6.QtWidgets import QSizePolicy

from src.gui.qml_support import QmlView


def _tr(text):
    return QCoreApplication.translate("ControlGuideCard", text)


class _GuideController(QObject):
    changed = Signal()

    def __init__(self, title, description, parent=None):
        super().__init__(parent)
        self._title = title
        self._description = description
        self._enabled_text = _tr("Enabled: {0}").format(0)
        self._disabled_text = _tr("Disabled: {0}").format(0)
        self._hints = [
            {"iconPath": ":/icon/star.svg", "text": _tr("Save to Favorites")},
            {"iconPath": ":/icon/questionmark.circle.svg",
             "text": _tr("Compatibility and cautions")},
        ]

    @Property(str, notify=changed)
    def title(self):
        return self._title

    @Property(str, notify=changed)
    def description(self):
        return self._description

    @Property(str, notify=changed)
    def enabledText(self):
        return self._enabled_text

    @Property(str, notify=changed)
    def disabledText(self):
        return self._disabled_text

    @Property("QVariantList", notify=changed)
    def hints(self):
        return [dict(item) for item in self._hints]

    def set_counts(self, enabled: int, total: int) -> None:
        self._enabled_text = _tr("Enabled: {0}").format(enabled)
        self._disabled_text = _tr("Disabled: {0}").format(total - enabled)
        self.changed.emit()


class ControlGuideCard(QmlView):
    def __init__(self, title, description, parent=None):
        self._controller = _GuideController(title, description)
        super().__init__(
            "control_guide.qml",
            {"guideController": self._controller},
            parent=parent,
            clear_color="bg_primary",
        )
        self.setProperty("silentHoverAudio", True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)
        self.setMinimumHeight(136)

    def set_counts(self, enabled, total):
        self._controller.set_counts(enabled, total)

    def retheme(self):
        self.apply_theme()

    def _retheme(self):
        self.apply_theme()

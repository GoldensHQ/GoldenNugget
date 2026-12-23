"""Read-only help for a registry tweak; opening it never changes selections."""


from PySide6.QtCore import Property, QCoreApplication, QObject, Signal, Slot

from src.gui.qml_support import QmlWindow
from src.gui.theme.theme_manager import connect_visible_theme
from src.tweaks.registry import Kind


def _tr(text: str) -> str:
    return QCoreApplication.translate("Nugget", text)


def _build_blocks(spec) -> list[dict]:
    title = _tr(spec.title)

    def block(text: str, kind: str = "body") -> dict:
        return {"kind": kind, "text": text}

    blocks = [
        block(title, "title"),
        block(_tr("Intended effect"), "title"),
        block(_tr(spec.description) if spec.description else
              _tr("No detailed description is available for this tweak yet.")),
        block(_tr("Hidden settings can be ignored by your system version. "
                  "These descriptions explain intended effects, not a verified result on your device."),
              "muted"),
    ]
    if spec.warning:
        blocks.append(block(_tr("Before applying"), "title"))
        blocks.append(block(_tr(spec.warning)))
    requirements = []
    if spec.min_version:
        requirements.append(_tr("Minimum system version: {0}").format(spec.min_version))
    if spec.max_version:
        requirements.append(_tr("Maximum system version: {0}").format(spec.max_version))
    if spec.iphone_only:
        requirements.append(_tr("iPhone only"))
    if spec.ipad_only:
        requirements.append(_tr("iPad only"))
    blocks.append(block(_tr("Compatibility"), "title"))
    blocks.append(block("\n".join(requirements) if requirements else
                        _tr("No additional version or device restrictions are listed for this tweak.")))
    if spec.kind == Kind.NUMBER:
        blocks.append(block(_tr("Allowed input: {0} – {1}").format(
            f"{spec.min_value:g}", f"{spec.max_value:g}")))
    blocks.append(block(_tr("How to restore defaults"), "title"))
    from src.tweaks.tweak_classes import (
        DynamicIslandBorderWriteTest,
        ExperimentalBooleanPlistTweak,
        OptionalBundlePreferenceTweak,
        ResettableNumericPreferenceTweak,
        ReversibleBooleanPlistTweak,
    )
    from src.tweaks.tweaks import tweaks
    tweak = tweaks.get(spec.id)
    if isinstance(tweak, DynamicIslandBorderWriteTest):
        undo = _tr("Turn off and apply again to remove the seven test settings. "
                   "The separate Disable Dynamic Island setting is not changed.")
    elif isinstance(tweak, ResettableNumericPreferenceTweak):
        undo = _tr("Enter -1 and apply again to remove this setting.")
    elif isinstance(tweak, OptionalBundlePreferenceTweak):
        undo = _tr("Clear the text and apply again to remove this setting.")
    elif isinstance(tweak, (ExperimentalBooleanPlistTweak, ReversibleBooleanPlistTweak)):
        undo = _tr("Turn off and apply again to reverse this request. "
                   "This does not recover a previous custom value.")
    else:
        undo = _tr("Turning this off stops it being included in the next apply. "
                   "To reset changes already on the device, open Apply, choose Restore Defaults, "
                   "and select the relevant page.")
    blocks.append(block(undo, "muted"))
    return blocks


class _TweakInfoController(QObject):
    changed = Signal()

    def __init__(self, title: str, blocks: list[dict], parent=None):
        super().__init__(parent)
        self._title = title
        self._blocks = list(blocks)
        self._close_text = _tr("Close")

    @Property(str, notify=changed)
    def titleText(self) -> str:
        return self._title

    @Property("QVariantList", notify=changed)
    def blocks(self) -> list:
        return self._blocks

    @Property(str, notify=changed)
    def closeText(self) -> str:
        return self._close_text

    @Slot()
    def close(self) -> None:
        if self._dialog is not None:
            self._dialog.reject()

    _dialog = None


class TweakInfoDialog(QmlWindow):
    def __init__(self, spec, parent=None):
        title = _tr(spec.title)
        self._controller = _TweakInfoController(title, _build_blocks(spec))
        self._controller._dialog = self
        super().__init__(
            "tweak_info.qml",
            {"tweakInfoController": self._controller},
            parent=parent,
            title=title,
            size=(520, 420),
            clear_color="bg_elevated",
        )
        self._controller.setParent(self)
        self._retheme()
        connect_visible_theme(self)

    def _retheme(self):
        self.apply_theme()

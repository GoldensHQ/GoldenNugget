"""QML-rendered PosterBoard Preferences tab.

The registry has only three PosterBoard entries, but each one expands into
many editable cards: the PosterKit archive exposes one row per field in
``device_overrides.OPTIONS`` plus the wallpaper presets and the icon tint
color, and each wallpaper dictionary exposes its eight keys. The rows are fed
to the shared QML control list (``src/gui/qml/control_list.qml``) by
``src/gui/qml/posterboard_prefs.qml``, so only the rows on screen exist, and
the choice/number/text/color editors are QML dialogs on
:class:`~src.gui.qml_support.QmlWindow` (see
``posterboard_input_dialog.qml`` / ``posterboard_color_dialog.qml``).
"""


from __future__ import annotations

from copy import deepcopy

from PySide6.QtCore import Property, QCoreApplication, QObject, Signal, Slot
from PySide6.QtGui import QColor

from src.gui.ios.control_model import CONTROL, HEADER, ControlListModel, ControlRow
from src.gui.qml_support import QmlWindow
from src.gui.theme import ColorThemeManager
from src.tweaks.posterboard.device_overrides import OPTIONS, option_key
from src.tweaks.posterboard.preference_controls import (
    CLOCK_FONT_IDENTIFIERS,
    POSTER_PRESETS,
    number_limits,
)
from src.tweaks.registry import SPECS_BY_SECTION, Kind, Section
from src.tweaks.tweak_loader import load_plist_tweaks
from src.tweaks.tweaks import tweaks

_TINT_PREFIX = "Home Screen:customizationConfiguration._tintColorStyle."
_TINT_KEYS = (_TINT_PREFIX + "_hue", _TINT_PREFIX + "_saturation",
              _TINT_PREFIX + "_alpha")
_TINT_DEFAULTS = {
    option_key(group, path): default for group, path, _, default in OPTIONS
}
_WALLPAPER_TITLES = {
    "SBWallpaperHasVideoKey": "Has video",
    "SBWallpaperMagnifyEnabledKey": "Magnification",
    "SBWallpaperParallaxFactorKey": "Parallax factor",
    "SBWallpaperPortraitKey": "Portrait",
    "SBWallpaperStillTimeInVideoKey": "Video still time",
    "SBWallpaperSupportsCroppingKey": "Cropping",
    "SBWallpaperZoomScaleKey": "Zoom scale",
    "kSBProceduralWallpaperHomeUserSetKey": "Procedural wallpaper user set",
}
_CATEGORY_TITLES = {
    "PosterKitOverrides": "PosterKit Archives",
    "WALLPAPER": "Wallpaper Dictionaries",
}


def _tr(text: str) -> str:
    return QCoreApplication.translate("Nugget", text)


def _spec_title(spec) -> str:
    from src.gui.ios.feature_news import control_title
    return control_title(_tr(spec.title))


def _tooltip_title(group: str, title: str) -> str:
    return title if title.startswith(group) else group + " - " + title


class PosterPrefsContent(QObject):
    """Rows, filtering and row actions of the PosterBoard preferences tab."""

    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.window = window
        self._query = ""
        self._mode = "all"
        load_plist_tweaks()

        self.model = ControlListModel(self, self)
        ColorThemeManager.instance().theme_changed.connect(self._retheme)
        self.rebuild()

    # ---------- lifecycle ----------

    def prepare_content(self, *, finish=True):
        if not self.model.rows():
            self.rebuild()

    def rebuild(self):
        self.model.set_rows(self._build_rows())
        self._apply_filter()

    def _apply_filter(self):
        self.model.set_filter(self._query, self._mode)

    @Slot(str, str)
    def applyFilter(self, query: str, mode: str) -> None:
        self._query = query or ""
        self._mode = mode or "all"
        self._apply_filter()

    def _retheme(self):
        # The QML page repaints itself from the palette it is handed; only the
        # row data has to be re-read after an accent change.
        self.model.refresh_all()

    # ---------- rows ----------

    def _build_rows(self) -> list:
        rows: list = []
        for spec in SPECS_BY_SECTION[Section.POSTERBOARD]:
            if tweaks.get(spec.id) is None:
                continue
            if spec.kind not in (Kind.POSTER_ARCHIVE, Kind.WALLPAPER):
                continue
            category = (_CATEGORY_TITLES["WALLPAPER"] if spec.kind == Kind.WALLPAPER
                        else _CATEGORY_TITLES.get(spec.id.name, "PosterKit Archives"))
            rows.append(ControlRow(HEADER, category=category, title=_tr(category)))
            rows.append(self._master_row(spec))
            if spec.kind == Kind.POSTER_ARCHIVE:
                rows.extend(self._archive_rows(spec))
            else:
                rows.extend(self._wallpaper_rows(spec))
        return rows

    def _master_row(self, spec) -> ControlRow:
        tweak = tweaks[spec.id]
        title = _spec_title(spec) + " - " + _tr("Apply")
        subtitle = _tr(spec.description) if spec.description else ""
        return ControlRow(
            CONTROL, title=title, subtitle=subtitle,
            checked=bool(tweak.enabled), show_toggle=True,
            key="apply:" + spec.id.name,
            search=" ".join((title, subtitle, spec.id.name)).casefold(),
            payload={"kind": "apply", "spec": spec, "title": title},
        )

    def _archive_rows(self, spec) -> list:
        master = bool(tweaks[spec.id].enabled)
        rows = []
        rows.append(ControlRow(
            CONTROL, title=_tr("Wallpaper presets"), value=_tr("Choose preset"),
            show_edit=True, enabled=master, key="presets",
            search=_tr("Wallpaper presets").casefold(),
            payload={"kind": "preset", "spec": spec,
                     "title": _tr("Wallpaper presets")}))
        has_color = any(key in tweaks[spec.id].value for key in _TINT_KEYS)
        rows.append(ControlRow(
            CONTROL, title=_tr("Icon tint color"),
            value=self._tint_value(spec) if has_color else _tr("Not set"),
            checked=has_color, show_edit=True, show_toggle=True,
            enabled=master, chip_enabled=has_color, key="tint",
            search=_tr("Icon tint color").casefold(),
            payload={"kind": "tint", "spec": spec,
                     "title": _tr("Icon tint color")}))
        for group, path, title, default in OPTIONS:
            key = option_key(group, path)
            rows.append(self._field_row(
                spec, key, _tooltip_title(group, title), default, master=master))
        return rows

    def _wallpaper_rows(self, spec) -> list:
        master = bool(tweaks[spec.id].enabled)
        rows = []
        for key, default in spec.value["none"].items():
            limits = ((0.01, 100, 0.01) if key == "SBWallpaperZoomScaleKey"
                      else (0, 100, 0.1) if key == "SBWallpaperParallaxFactorKey"
                      else (0, 86400, 0.1))
            rows.append(self._field_row(
                spec, key, _tr(_WALLPAPER_TITLES.get(key, key)), default,
                limits=limits, master=master))
        return rows

    def _field_row(self, spec, key, title, default, *, limits=None,
                   master=True) -> ControlRow:
        selected = self._selected(spec, key, default)
        is_bool = type(default) is bool
        return ControlRow(
            CONTROL, title=title,
            value=self._display(self._current(spec, key, default)),
            checked=selected, enabled=master, show_toggle=True,
            show_edit=not is_bool, chip_enabled=selected,
            key=key, search=(title + " " + key).casefold(),
            payload={"kind": "field", "spec": spec, "key": key,
                     "title": title, "default": default, "limits": limits})

    # ---------- tweak value helpers ----------

    def _store(self, spec, key, value, used=True):
        tweak = tweaks[spec.id]
        values = deepcopy(tweak.value)
        if values is None:
            values = {}
        if spec.kind == Kind.POSTER_ARCHIVE:
            if used:
                values[key] = value
            else:
                values.pop(key, None)
        else:
            values.setdefault("none", deepcopy(spec.value["none"]))[key] = value
        tweak.set_value(values, toggle_enabled=False)

    def _current(self, spec, key, default):
        values = tweaks[spec.id].value or {}
        if spec.kind == Kind.POSTER_ARCHIVE:
            return values.get(key, default)
        return values.get("none", {}).get(key, default)

    def _selected(self, spec, key, default) -> bool:
        if spec.kind == Kind.POSTER_ARCHIVE:
            return key in (tweaks[spec.id].value or {})
        if type(default) is bool:
            return bool(self._current(spec, key, default))
        return True

    @staticmethod
    def _display(value) -> str:
        if type(value) is bool:
            return "On" if value else "Off"
        if type(value) in (int, float):
            return f"{value:g}"
        return str(value) or "Not set"

    def _tint_color(self, spec) -> QColor:
        hue = float(self._current(spec, _TINT_KEYS[0], 0.5))
        saturation = float(self._current(spec, _TINT_KEYS[1], 1.0))
        alpha = float(self._current(spec, _TINT_KEYS[2], 1.0))
        return QColor.fromHsvF(min(max(hue, 0.0), 1.0), min(max(saturation, 0.0), 1.0),
                               1.0, min(max(alpha, 0.0), 1.0))

    def _tint_value(self, spec) -> str:
        return self._tint_color(spec).name()

    # ---------- actions from the list ----------

    def on_row_toggled(self, row: ControlRow, checked: bool) -> None:
        payload = row.payload or {}
        kind = payload.get("kind")
        if kind == "apply":
            spec = payload["spec"]
            if checked and spec.warning:
                from src.gui.dialogs.confirmation import ask_confirmation
                if not ask_confirmation(
                        self.window, payload["title"], _tr(spec.warning),
                        _tr("Enable experiment"), destructive=True):
                    row.checked = False
                    self.model.refresh_row(row)
                    return
            tweaks[spec.id].set_enabled(checked)
            self.rebuild()
        elif kind == "field":
            spec = payload["spec"]
            key = payload["key"]
            default = payload["default"]
            if spec.kind == Kind.POSTER_ARCHIVE:
                self._store(spec, key, self._current(spec, key, default), checked)
            elif type(default) is bool:
                self._store(spec, key, checked)
            else:
                self._store(spec, key, (self._current(spec, key, default)
                                        if checked else default))
            self.rebuild()
        elif kind == "tint":
            self._set_color_used(payload["spec"], checked)
            self.rebuild()

    def on_row_edit(self, row: ControlRow) -> None:
        payload = row.payload or {}
        kind = payload.get("kind")
        if kind == "preset":
            self._choose_preset(payload["spec"])
        elif kind == "tint":
            self._pick_color(payload["spec"])
        elif kind == "field":
            self._edit_field(payload)

    def _choose_preset(self, spec) -> None:
        if not tweaks[spec.id].enabled:
            return
        names = list(POSTER_PRESETS)
        dialog = _InputDialog(
            _tr("Wallpaper presets"), "choice", self.window, options=names)
        if dialog.exec() != 1:  # QDialog.Accepted
            return
        index = dialog.get_value()
        if not isinstance(index, int) or not 0 <= index < len(names):
            return
        name = names[index]
        for key, value in POSTER_PRESETS[name].items():
            self._store(spec, key, value)
        self.rebuild()

    def _set_color_used(self, spec, checked: bool) -> None:
        for key in _TINT_KEYS:
            if checked:
                self._store(spec, key, self._current(spec, key, _TINT_DEFAULTS[key]))
            else:
                self._store(spec, key, None, False)

    def _pick_color(self, spec) -> None:
        if not tweaks[spec.id].enabled:
            return
        dialog = _ColorDialog(self._tint_color(spec), self.window)
        if dialog.exec() != 1:  # QDialog.Accepted
            return
        color = dialog.get_value()
        if color is None:
            self._set_color_used(spec, False)
        else:
            values = (max(0.0, color.hsvHueF()), color.hsvSaturationF(),
                      color.alphaF())
            for key, value in zip(_TINT_KEYS, values):
                self._store(spec, key, float(value))
        self.rebuild()

    def _edit_field(self, payload) -> None:
        spec = payload["spec"]
        key = payload["key"]
        default = payload["default"]
        title = payload["title"]
        if not tweaks[spec.id].enabled:
            return
        if not self._selected(spec, key, default):
            return
        value = self._current(spec, key, default)
        if type(default) is bool:
            dialog = _InputDialog(
                title, "choice", self.window,
                options=[_tr("Off"), _tr("On")], current=1 if value else 0)
            if dialog.exec() != 1:
                return
            self._store(spec, key, bool(dialog.get_value()))
        elif key == "Clock:timeFontConfiguration.timeFontIdentifier":
            dialog = _InputDialog(
                title, "choice", self.window,
                options=[font.removeprefix("PRTimeFontIdentifier")
                         for font in CLOCK_FONT_IDENTIFIERS],
                current=(CLOCK_FONT_IDENTIFIERS.index(value)
                         if value in CLOCK_FONT_IDENTIFIERS else 0))
            if dialog.exec() != 1:
                return
            index = dialog.get_value()
            self._store(spec, key, CLOCK_FONT_IDENTIFIERS[int(index)])
        elif type(default) in (int, float):
            lower, upper, step = (payload["limits"]
                                  or number_limits(key.split(":", 1)[-1], default))
            dialog = _InputDialog(
                title, "number", self.window, text=f"{value:g}",
                minimum=lower, maximum=upper, step=step)
            if dialog.exec() != 1:
                return
            new_value = dialog.get_value()
            if type(default) is float:
                new_value = float(new_value)
            else:
                new_value = int(round(float(new_value)))
            self._store(spec, key, new_value)
        else:
            dialog = _InputDialog(title, "text", self.window, text=str(value))
            if dialog.exec() != 1:
                return
            self._store(spec, key, dialog.get_value())
        self.rebuild()


# ---------------------------------------------------------------------------
# QML dialogs
# ---------------------------------------------------------------------------


class _InputDialogController(QObject):
    """State and validation of the generic choice / number / text dialog."""

    changed = Signal()

    def __init__(self, *, mode: str, options=None, current: int = 0,
                 text: str = "", minimum: float = 0.0, maximum: float = 100.0,
                 step: float = 1.0):
        super().__init__()
        self._dialog = None
        self._mode = mode
        self._options = [str(option) for option in (options or [])]
        self._index = (max(0, min(int(current), len(self._options) - 1))
                       if self._options else 0)
        self._text = text
        self._minimum = float(minimum)
        self._maximum = float(maximum)
        self._step = float(step)
        self._error = ""
        self._value = None

    # ---------- properties ----------

    @Property(str, notify=changed)
    def mode(self):
        return self._mode

    @Property("QVariantList", notify=changed)
    def options(self):
        return self._options

    @Property(int, notify=changed)
    def currentIndex(self):
        return self._index

    @Property(str, notify=changed)
    def text(self):
        return self._text

    @Property(str, notify=changed)
    def errorText(self):
        return self._error

    @Property(float, notify=changed)
    def minimum(self):
        return self._minimum

    @Property(float, notify=changed)
    def maximum(self):
        return self._maximum

    @Property(float, notify=changed)
    def stepSize(self):
        return self._step

    @Property(bool, notify=changed)
    def isChoice(self):
        return self._mode == "choice"

    @Property(bool, notify=changed)
    def isNumber(self):
        return self._mode == "number"

    # ---------- actions from QML ----------

    @Slot(int)
    def select(self, index: int) -> None:
        if 0 <= index < len(self._options):
            self._index = index
            self.changed.emit()

    @Slot(str)
    def setText(self, text: str) -> None:
        self._text = text or ""
        self._error = ""
        self.changed.emit()

    @Slot()
    def accept(self) -> None:
        if self._mode == "choice":
            if not self._options:
                return
            self._value = self._index
        elif self._mode == "number":
            try:
                number = float(self._text)
            except (TypeError, ValueError):
                self._error = _tr("Enter a number.")
                self.changed.emit()
                return
            self._value = max(self._minimum, min(self._maximum, number))
        else:
            self._value = self._text
        if self._dialog is not None:
            self._dialog.done(1)

    @Slot()
    def cancel(self) -> None:
        if self._dialog is not None:
            self._dialog.done(0)

    def value(self):
        return self._value


class _InputDialog(QmlWindow):
    """Choice / number / text editor used by the preferences tab."""

    def __init__(self, title: str, mode: str, parent=None, *, options=None,
                 current: int = 0, text: str = "", minimum: float = 0.0,
                 maximum: float = 100.0, step: float = 1.0):
        self._controller = _InputDialogController(
            mode=mode, options=options, current=current, text=text,
            minimum=minimum, maximum=maximum, step=step)
        self._controller._dialog = self
        super().__init__(
            "posterboard_input_dialog.qml",
            {"dialogController": self._controller, "dialogTitle": title},
            parent=parent,
            title=title,
            size=(460, 460),
            clear_color="bg_elevated",
        )

    def get_value(self):
        return self._controller.value()


class _ColorDialogController(QObject):
    """HSV color state of the icon tint editor."""

    changed = Signal()

    def __init__(self, color: QColor):
        super().__init__()
        self._dialog = None
        hue = color.hsvHueF()
        self._hue = 0.0 if hue < 0 else max(0.0, min(1.0, hue))
        self._saturation = max(0.0, min(1.0, color.hsvSaturationF()))
        self._alpha = max(0.0, min(1.0, color.alphaF()))
        self._value = QColor.fromHsvF(
            self._hue, self._saturation, 1.0, self._alpha)
        self._error = ""

    def _sync(self) -> None:
        self._value = QColor.fromHsvF(
            self._hue, self._saturation, 1.0, self._alpha)
        self._error = ""
        self.changed.emit()

    @Property(float, notify=changed)
    def hue(self):
        return self._hue

    @Property(float, notify=changed)
    def saturation(self):
        return self._saturation

    @Property(float, notify=changed)
    def alpha(self):
        return self._alpha

    @Property(str, notify=changed)
    def hexText(self):
        return self._value.name()

    @Property(str, notify=changed)
    def previewColor(self):
        return self._value.name(QColor.NameFormat.HexArgb)

    @Property(str, notify=changed)
    def errorText(self):
        return self._error

    @Slot(float)
    def setHue(self, value: float) -> None:
        self._hue = max(0.0, min(1.0, float(value)))
        self._sync()

    @Slot(float)
    def setSaturation(self, value: float) -> None:
        self._saturation = max(0.0, min(1.0, float(value)))
        self._sync()

    @Slot(float)
    def setAlpha(self, value: float) -> None:
        self._alpha = max(0.0, min(1.0, float(value)))
        self._sync()

    @Slot(str)
    def setHex(self, text: str) -> None:
        color = QColor((text or "").strip())
        if not color.isValid():
            self._error = _tr("Enter a color like #RRGGBB.")
            self.changed.emit()
            return
        hue = color.hsvHueF()
        self._hue = 0.0 if hue < 0 else hue
        self._saturation = color.hsvSaturationF()
        self._alpha = color.alphaF()
        self._sync()

    @Slot()
    def accept(self) -> None:
        if self._dialog is not None:
            self._dialog.done(1)

    @Slot()
    def cancel(self) -> None:
        if self._dialog is not None:
            self._dialog.done(0)

    @Slot()
    def clear(self) -> None:
        self._value = None
        if self._dialog is not None:
            self._dialog.done(1)

    def value(self):
        return QColor(self._value) if self._value is not None else None


class _ColorDialog(QmlWindow):
    """Icon tint color editor (HSV sliders plus a hex field)."""

    def __init__(self, color: QColor, parent=None):
        self._controller = _ColorDialogController(color)
        self._controller._dialog = self
        super().__init__(
            "posterboard_color_dialog.qml",
            {"dialogController": self._controller},
            parent=parent,
            title=_tr("Icon tint color"),
            size=(460, 520),
            clear_color="bg_elevated",
        )

    def get_value(self):
        return self._controller.value()

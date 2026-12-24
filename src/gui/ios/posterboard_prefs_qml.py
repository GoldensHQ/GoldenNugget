"""QML-rendered PosterBoard Preferences tab.

The registry has only three PosterBoard entries, but each one expands into
many editable cards: the PosterKit archive exposes one row per field in
``device_overrides.OPTIONS`` plus the wallpaper presets and the icon tint
color, and each wallpaper dictionary exposes its eight keys. The rows are fed
to the shared QML control list (``src/gui/qml/control_list.qml``) by
``src/gui/qml/posterboard_prefs.qml``, so only the rows on screen exist, and
the choice/number/text/color editors use the shared bottom card.
"""


from __future__ import annotations

from copy import deepcopy

from PySide6.QtCore import Property, QCoreApplication, QObject, Signal, Slot
from PySide6.QtGui import QColor

from src.gui.ios.control_model import CONTROL, HEADER, ControlListModel, ControlRow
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

    def _bottom_card(self):
        dock = getattr(self.window, "bottom_navigation", None)
        return getattr(dock, "bottom_card", None)

    def _choose_preset(self, spec) -> None:
        if not tweaks[spec.id].enabled:
            return
        card = self._bottom_card()
        if card is None:
            return
        names = list(POSTER_PRESETS)
        index, ok = card.choose(
            _tr("Wallpaper presets"), "",
            [(name, position) for position, name in enumerate(names)], 0,
            confirm_text=_tr("OK"), cancel_text=_tr("Cancel"))
        if not ok or not isinstance(index, int) or not 0 <= index < len(names):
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
        card = self._bottom_card()
        if card is None:
            return
        color, ok = card.pick_color(
            _tr("Icon tint color"), "", self._tint_color(spec),
            clearable=True, confirm_text=_tr("OK"), cancel_text=_tr("Cancel"))
        if not ok:
            return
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
        card = self._bottom_card()
        if card is None:
            return
        if type(default) is bool:
            selected, ok = card.choose(
                title, "", [(_tr("Off"), 0), (_tr("On"), 1)],
                1 if value else 0,
                confirm_text=_tr("OK"), cancel_text=_tr("Cancel"))
            if not ok:
                return
            self._store(spec, key, bool(selected))
        elif key == "Clock:timeFontConfiguration.timeFontIdentifier":
            options = [
                (font.removeprefix("PRTimeFontIdentifier"), position)
                for position, font in enumerate(CLOCK_FONT_IDENTIFIERS)]
            current = (CLOCK_FONT_IDENTIFIERS.index(value)
                       if value in CLOCK_FONT_IDENTIFIERS else 0)
            selected, ok = card.choose(
                title, "", options, current,
                confirm_text=_tr("OK"), cancel_text=_tr("Cancel"))
            if not ok:
                return
            self._store(spec, key, CLOCK_FONT_IDENTIFIERS[int(selected)])
        elif type(default) in (int, float):
            lower, upper, step = (payload["limits"]
                                  or number_limits(key.split(":", 1)[-1], default))
            new_value, ok = card.prompt(
                title, "", initial=f"{value:g}",
                number=(lower, upper), step=step,
                hint=_tr("Range: {0} – {1} · Step: {2}").format(
                    f"{lower:g}", f"{upper:g}", f"{step:g}"),
                confirm_text=_tr("OK"), cancel_text=_tr("Cancel"))
            if not ok:
                return
            if type(default) is float:
                new_value = float(new_value)
            else:
                new_value = int(round(float(new_value)))
            self._store(spec, key, new_value)
        else:
            text_value, ok = card.prompt(
                title, "", initial=str(value),
                confirm_text=_tr("OK"), cancel_text=_tr("Cancel"))
            if not ok:
                return
            self._store(spec, key, text_value)
        self.rebuild()

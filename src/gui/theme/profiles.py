"""Data-only desktop themes. Each file describes differences from GoldenNugget."""
from __future__ import annotations

import json
import logging
import os
import re
import sys
from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path

from PySide6.QtGui import QColor

from src.gui.theme.colors import DARK, ThemeColors

LIGHT = replace(
    DARK, bg_primary="#f2f2f7", bg_secondary="#ffffff", bg_tertiary="#e5e5ea",
    bg_input="#ffffff", bg_elevated="#fafafa", text_primary="#19191b",
    text_secondary="#595961", text_disabled="#787880", accent="#0063cf",
    border="#ccccd2", divider="#d8d8dd", surface_hover="#eaeaf0",
    success="#18723c", danger_text="#b42324", error="#bb2428",
    error_hover="#a4171d", error_pressed="#861318", warning="#885000",
    scrollbar="#b0b0b8", scrollbar_pressed="#777780",
)

# Geometry is in Qt logical pixels. Never use a theme to change hit targets.
DEFAULT_METRICS = dict(
    card=14, button=14, small=8, menu=20, dock=24, rowPadding=12, gap=8,
    toggleWidth=44, toggleHeight=26, knob=22, toggleRadius=13, outline=0,
    indicator="fill", surface="glass", titleSize=27, duration=120,
)
_CHOICES = {
    "indicator": {"fill", "frame", "bar", "tint"},
    "surface": {"glass", "flat", "raised", "soft"},
}
_RANGES = {
    "rowPadding": (6, 18), "gap": (0, 14), "toggleWidth": (32, 52),
    "toggleHeight": (16, 26), "knob": (10, 24), "outline": (0, 1),
    "titleSize": (16, 27), "duration": (0, 350),
}


@dataclass(frozen=True)
class Profile:
    key: str
    name: str
    order: int = 0
    match: tuple[str, ...] = ()
    metrics: dict = field(default_factory=lambda: DEFAULT_METRICS.copy())
    light: ThemeColors = LIGHT
    dark: ThemeColors = DARK


def _variant(base, overrides):
    if not isinstance(overrides, dict) or any(
        key not in vars(base) or not re.fullmatch(r"#[a-fA-F0-9]{6}", value)
        for key, value in overrides.items()
    ):
        raise ValueError("Invalid color tokens")
    return replace(base, **overrides)


def _read(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not re.fullmatch(r"[a-z][a-z0-9_-]*", path.stem):
        raise ValueError("Invalid profile")
    name = data["name"]
    match = data.get("match", [])
    if (not isinstance(name, str) or not name.strip() or not isinstance(match, list)
            or not all(isinstance(item, str) for item in match)):
        raise ValueError("Invalid name or match")
    metrics = {**DEFAULT_METRICS, **data.get("metrics", {})}
    for key, value in metrics.items():
        if key not in DEFAULT_METRICS:
            raise ValueError(key)
        if key in _CHOICES:
            if value not in _CHOICES[key]:
                raise ValueError(key)
        else:
            low, high = _RANGES.get(key, (0, 24))
            if type(value) is not int or not low <= value <= high:
                raise ValueError(key)
    if metrics["knob"] > metrics["toggleHeight"] - 2:
        raise ValueError("Knob exceeds track")
    return Profile(path.stem, name, int(data.get("order", 100)),
                   tuple(item.casefold() for item in match), metrics,
                   _variant(LIGHT, data.get("light", {})),
                   _variant(DARK, data.get("dark", {})))


@lru_cache(maxsize=1)
def profiles() -> dict[str, Profile]:
    result = {"default": Profile("default", "GoldenNugget Default")}
    for path in sorted(Path(__file__).with_name("profiles").glob("*.json")):
        if path.stem in ("default", "auto"):
            continue
        try:
            result[path.stem] = _read(path)
        except (OSError, KeyError, TypeError, ValueError, OverflowError) as exc:
            logging.getLogger("GoldenNugget.theme").warning("Skipping %s: %s", path, exc)
    return dict(sorted(result.items(), key=lambda item: item[1].order))


def detect_profile() -> str:
    candidates = [sys.platform]
    if sys.platform.startswith("linux"):
        for key in ("XDG_CURRENT_DESKTOP", "XDG_SESSION_DESKTOP", "DESKTOP_SESSION"):
            candidates.extend(re.split(r"[:;/]", os.environ.get(key, "").casefold()))
        if os.environ.get("KDE_FULL_SESSION"):
            candidates.append("kde")
        if os.environ.get("GNOME_DESKTOP_SESSION_ID"):
            candidates.append("gnome")
    for candidate in filter(None, candidates):
        for profile in profiles().values():
            if candidate in profile.match:
                return profile.key
    return "default"


def luminance(color: QColor) -> float:
    def linear(channel):
        return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4
    return sum(weight * linear(channel) for weight, channel in zip(
        (0.2126, 0.7152, 0.0722), color.getRgbF()[:3]))


def resolve_colors(profile: Profile, dark: bool, accent: tuple | None) -> ThemeColors:
    base = profile.dark if dark else profile.light
    if profile.key == "default" and dark:
        return base.with_accent(*accent) if accent else base
    color = QColor(accent[0] if accent else base.accent)
    # Links and focus indicators share the accent. Keep them legible on cards
    # even with a custom yellow on white or a deep purple on charcoal.
    backgrounds = [luminance(QColor(bg)) for bg in
                   (base.bg_primary, base.bg_secondary, base.bg_elevated)]
    for _ in range(32):
        lum = luminance(color)
        if all((max(lum, bg) + 0.05) / (min(lum, bg) + 0.05) >= 4.5 for bg in backgrounds):
            break
        color = QColor.fromRgbF(*(v * 0.9 + (0.1 if dark else 0)
                                  for v in color.getRgbF()[:3]))
    hover = color.lighter(108) if dark else color.darker(108)
    pressed = color.lighter(116) if dark else color.darker(116)
    return replace(base.with_accent(color.name(), hover.name(), pressed.name()),
                   text_inverse="#000000" if luminance(color) > 0.179 else "#ffffff")

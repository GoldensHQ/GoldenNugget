"""Default dock layout: the four main tweak pages.

The dock widget lives in the vendored ``awesomeui`` submodule and carries the
library's generic default layout. The app seeds its own layout through the
settings store right before the dock is built, so:

- a fresh install starts with the four main tweak pages in the dock;
- an install that still carried the library default (Tweaks, Daemons, Status
  Bar, Presets) moves to the new default;
- an empty or unreadable layout is repaired, because an empty dock cannot be
  filled from the UI (the dock refuses to remove its last item);
- a layout the user changed by hand is never touched.

The dock reads ``liquid/dock_items`` (JSON list of entry keys) and appends
Presets by itself when ``liquid/presets_movable`` is unset. The four main pages
fill the dock, so the seed marks Presets movable too; Presets stays reachable
through the dock's "More" list.
"""

from __future__ import annotations

import json

DOCK_ITEMS_KEY = "liquid/dock_items"
PRESETS_MOVABLE_KEY = "liquid/presets_movable"
DEFAULT_LAYOUT = ("tweaks", "daemons", "status", "posterboard")
LEGACY_DEFAULT_LAYOUT = ("tweaks", "daemons", "status", "presets")


def _decode_layout(stored):
    """Return the stored layout as a list of keys, or None.

    The value can be JSON inside JSON: the legacy QSettings INI reader hands
    back a quoted value with its escapes intact, so an old store returns
    ``"[\\"tweaks\\", ...]"`` — a JSON string that holds the real JSON list.
    Decoding only once turned that into a list of single characters, which the
    dock then saved back as an empty layout.
    """
    value = stored
    for _ in range(3):
        if not isinstance(value, str):
            break
        try:
            value = json.loads(value)
        except (TypeError, ValueError):
            return None
    if not isinstance(value, list):
        return None
    return [key for key in value if isinstance(key, str)]


def seed_default_dock_layout(settings) -> None:
    """Write the app's default dock layout when the stored one is not usable."""
    if settings is None:
        return
    layout = _decode_layout(settings.value(DOCK_ITEMS_KEY, None))
    if layout and layout != list(LEGACY_DEFAULT_LAYOUT):
        return
    settings.setValue(PRESETS_MOVABLE_KEY, True)
    settings.setValue(DOCK_ITEMS_KEY, json.dumps(list(DEFAULT_LAYOUT)))

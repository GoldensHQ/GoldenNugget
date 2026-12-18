"""Storage path helpers for per-device apply metadata.

The actual sparse-restore "last apply" signature record was removed; this
module only provides the stable per-device path used by related metadata
(apply preview / community tweak records).
"""

import os

from src.utils.paths import app_data_dir


def _store_dir() -> str:
    base = str(app_data_dir())
    folder = os.path.join(base, "LastApply")
    os.makedirs(folder, exist_ok=True)
    return folder


def _safe_udid(udid) -> str:
    return "".join(c for c in str(udid) if c.isalnum() or c in "._-")


def lastapply_path(udid) -> str:
    return os.path.join(_store_dir(), f"{_safe_udid(udid)}.json")

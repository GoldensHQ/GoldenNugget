"""Capture the device's current preference plists as a merge baseline.

iOS 27+ applies inject preference tweaks into a protective backup and
_prepare_preference_merges() merges them over the device's current files.
The iOS 26.x plain sparse restore has no protective backup: tweak_compiler
builds each affected plist from only the keys its tweaks set and restore_files
rewrites the whole file.  Everything else in that plist (24-hour time,
keyboard settings, first weekday, ...) is reset to its default.

This module performs a preference-only mobilebackup2 run before compile so
tweak_compiler can merge the tweak keys onto the current contents instead of
replacing the file.
"""
from __future__ import annotations

import plistlib
import sqlite3
import tempfile
from pathlib import Path

from src.restore.preference_scope import is_preference_file, is_preference_upload
from src.restore.protective import ProtectiveBackupService, _device_tree_name


def _device_path(domain: str, relative_path: str) -> str | None:
    """Map a backup manifest row to the FileLocation.value it represents."""
    if domain == "HomeDomain" and relative_path.startswith("Library/Preferences/"):
        return "/var/mobile/" + relative_path
    if domain == "ManagedPreferencesDomain":
        return "/var/Managed Preferences/" + relative_path
    if domain == "SystemPreferencesDomain":
        return "/var/preferences/" + relative_path
    return None


def read_preference_baseline(backup_root: str, udid: str) -> dict[str, dict]:
    """Parse a preference-only backup into {FileLocation.value: plist dict}."""
    device_dir = Path(backup_root) / udid
    if not (device_dir / "Manifest.db").is_file():
        device_dir = Path(backup_root)
    manifest = device_dir / "Manifest.db"
    result: dict[str, dict] = {}
    if not manifest.is_file():
        return result

    conn = sqlite3.connect(str(manifest))
    try:
        rows = conn.execute(
            "SELECT fileID, domain, relativePath FROM Files WHERE flags = 1"
        ).fetchall()
    except sqlite3.DatabaseError:
        return result
    finally:
        conn.close()

    for file_id, domain, relative_path in rows:
        if not is_preference_file(domain, relative_path):
            continue
        path = _device_path(domain, relative_path)
        if path is None:
            continue
        payload = device_dir / file_id[:2] / file_id
        if not payload.is_file():
            continue
        try:
            value = plistlib.loads(payload.read_bytes())
        except Exception:
            continue
        if isinstance(value, dict):
            result[path] = value
    return result


async def capture_preference_baseline(lockdown_client, udid: str) -> dict[str, dict]:
    """Back up only preference files and return their parsed contents."""
    def _preference_only(backup_file) -> bool:
        return is_preference_upload(_device_tree_name(backup_file.device_name or ""))

    with tempfile.TemporaryDirectory(prefix="nugget_pref_baseline_") as root:
        async with ProtectiveBackupService(lockdown_client) as backup:
            await backup.backup(full=True, backup_directory=root,
                                filter_callback=_preference_only)
        return read_preference_baseline(root, udid)

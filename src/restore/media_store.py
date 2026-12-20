"""AFC media store: layout, inventory and device binding (no device I/O).

The bulk photo trees (DCIM, PhotoStreamsData) are pulled beside the backup that
excluded them and are the only copy of those files between the wipe and Phase 5.
The one thing that must never happen is pushing one phone's photos onto another
phone, so the store's own location carries the UDID it was pulled from and every
restore checks that before the first byte.
"""
import json
import os
import stat as stat_module
from pathlib import Path

from src.controllers.archive_safety import safe_member

AFC_MEDIA_DIRNAME = "afc_media"
AFC_MEDIA_TREES = frozenset({"DCIM", "PhotoStreamsData"})


def afc_media_dir_for(backup_root: str) -> str:
    """Media directory paired with a protective backup run.

    ``backup_root`` is ``<run dir>/device_backup``; the media tree lives next
    to it inside the same run dir (``<run dir>/afc_media``) so that run-level
    cleanup (prune_protective_backups, failure rmtree) reclaims both together.
    """
    return os.path.join(os.path.dirname(os.path.abspath(backup_root)),
                        AFC_MEDIA_DIRNAME)


def _local_media_path(root: str, relative: str,
                      validated: set[str] | None = None) -> Path:
    """Reject ambiguous paths and links, including links in parent directories.

    ``validated`` is an optional per-run set of already-checked directory
    paths: the component walk is repeated for every file, so without it the
    same DCIM/100APPLE parents are stat'ed thousands of times.
    """
    if not isinstance(relative, str) or not safe_member(relative):
        raise ValueError(f"Unsafe AFC media path: {relative!r}")
    target = Path(root)
    for part in relative.split('/'):
        target = target / part
        if validated is not None and str(target) in validated:
            continue
        if target.is_symlink():
            raise ValueError(f"Linked AFC media path: {relative!r}")
        if validated is not None:
            validated.add(str(target))
    return target


def media_store_belongs_to(media_root: str, udid: str) -> bool:
    """True when the store at ``media_root`` was pulled from ``udid``.

    Both layouts put the device ahead of the payloads
    (``<cache>/media/<udid>`` and ``<protective>/<udid>/<run>/afc_media``), so
    the check is a plain path comparison: no manifest, no marker, nothing a
    cancelled pull can leave behind.
    """
    if not media_root or not udid:
        return False
    parts = [part.casefold() for part in Path(os.path.abspath(media_root)).parts]
    return udid.casefold() in parts


def media_inventory(media_root: str) -> dict[str, int]:
    """One metadata read per entry; never follow links, including directories."""
    inventory = {}
    pending = [(os.path.abspath(media_root), "")]
    while pending:
        directory, prefix = pending.pop()
        with os.scandir(directory) as children:
            for entry in children:
                relative = prefix + entry.name
                if not safe_member(relative):
                    raise ValueError(f"Unsafe media store entry: {relative}")
                st = entry.stat(follow_symlinks=False)
                if stat_module.S_ISLNK(st.st_mode):
                    raise ValueError(f"Media store contains a linked entry: {relative}")
                if stat_module.S_ISDIR(st.st_mode):
                    pending.append((entry.path, relative + '/'))
                elif entry.name.endswith('.part'):
                    continue
                elif stat_module.S_ISREG(st.st_mode):
                    inventory[relative] = st.st_size
                else:
                    raise ValueError(f"Media store contains a non-regular file: {relative}")
    return inventory


def recovery_media_dir(backup_root: str, udid: str, cache_base=None) -> str:
    """Resolve media from the selected backup's metadata, never another cache."""
    if cache_base is not None:
        base = Path(cache_base)
        media = base / 'media' / udid
        try:
            info = json.loads((base / f'{udid}.json').read_text(encoding='utf-8'))
            if isinstance(info, dict) and 'media_afc' in info:
                return str(media) if info['media_afc'] else ''
        except (OSError, ValueError):
            pass
        return str(media) if media.is_dir() else ''
    media = afc_media_dir_for(backup_root)
    required = Path(backup_root).parent / '.afc_media_required'
    return media if os.path.isdir(media) or required.exists() else ''


def describe_media_store(media_root: str, inventory: dict | None = None) -> str:
    """One-line summary of a media store, for logs and error messages.

    Pass an already-computed ``inventory`` (``{relative: size}``) to avoid
    walking and statting the whole store a second time.
    """
    if inventory is not None:
        # Match the walk below: in-flight ``.part`` files are not payloads.
        payload = {name: size for name, size in inventory.items()
                   if not name.endswith('.part')}
        files = len(payload)
        total = sum(payload.values())
        return f"{media_root}: {files} files / {total / (1024 * 1024):.1f} MB"
    files = 0
    total = 0
    for dirpath, _dirnames, filenames in os.walk(media_root):
        for name in filenames:
            if name.endswith('.part'):
                continue
            files += 1
            try:
                total += os.path.getsize(os.path.join(dirpath, name))
            except OSError:
                pass
    return f"{media_root}: {files} files / {total / (1024 * 1024):.1f} MB"

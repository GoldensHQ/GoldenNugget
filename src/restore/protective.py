"""
Protective backup module for iOS 27+.

On iOS 27, the sparse restore triggers a "safe state recovery" that purges
device data not present in the backup (photos, Apple ID credentials, user
settings). To keep user data alive, the three-phase flow in restore.py does:

  Phase 1 (this module): selective device backup. App containers are skipped
      device-side (empty Applications dict in the factory info), and every
      non-protective file the device uploads is discarded mid-stream instead
      of being written to disk. Peak disk usage drops from a full backup
      (10-100+ GB) to just the protective payload. If the selective upload
      fails for any reason, we automatically fall back to a full backup.
  Phase 3 (this module): the same backup directory — with Manifest.db pruned
      to the protective rows and orphan payload files removed — is restored
      back to the device after the security recovery.

Protective scope: HomeDomain/{Accounts, ConfigurationProfiles, Preferences,
Library/SpringBoard} (Apple ID + user settings + home screen layout),
Library/ControlCenter (Control Center module layout), Library/Shortcuts
(iOS Shortcuts automations and commands), Library/WebClips (Safari
"Add to Home Screen" web clips, incl. each <.webclip>/Storage PWA payload),
Library/WebApp + Library/WebKit/WebsiteData (installed-PWA data on iOS
releases that keep it outside the web clip), Library/TCC +
Library/UserNotifications + Library/BulletinBoard (the per-app
authorization and notification state), Library/Application Support/
CloudDocs + FileProvider (the iCloud Drive and Files-app provider state
that Files app Favorites reference), MessagesDomain
(iMessage/SMS/MMS), and, optionally, CameraRollDomain + MediaDomain (photos).
KeychainDomain (captured keychain material) is
included only when backup encryption is enabled — keychain payloads are
encrypted at rest and iOS rejects them in an unencrypted backup.
"""

import asyncio
import hashlib
import os
import shutil
import sqlite3
import tempfile
import threading
import time
import uuid as _uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

import simpleidevice as _simpleidevice
from simpleidevice import Mobilebackup2Service
from simpleidevice.exceptions import NotEnoughDiskSpaceError
from simpleidevice.lockdown import LockdownClient

from src.devicemanagement.progress_status import BackupStatus
from src.exceptions.device_errors import is_backup_not_ready_error, is_connection_error
from src.exceptions.nugget_exception import (
    BackupDiskSpaceError,
    BackupStalledError,
    BackupStorageError,
    NuggetException,
)
from src.restore.afc_media import (
    AFC_MEDIA_TREES,
    afc_media_dir_for,
    backup_media_via_afc,
    restore_media_via_afc,
)
from src.restore.inject import (
    _is_encrypted_backup,
    _validate_sqlite_db,
    inject_files_into_backup,
)
from src.restore.preference_scope import (
    is_preference_file,
    is_preference_parent,
    is_preference_upload,
)
from src.restore.protective_cache import ProtectiveBackupCache
from src.utils.i18n import QCoreApplication


@dataclass
class PreparedBackup:
    """A protective backup prepared ahead of the three-phase restore."""
    root: str
    manifest_password: str = ""  # required to prune/inject encrypted manifests
    # True when ``root`` is the CACHE MASTER — a pristine, incrementally
    # refreshed mirror of the device that the master must never modify.
    # The apply therefore builds a disposable *view* of it (a pruned copy of
    # the manifest plus hardlinks to the payloads) and restores from that; the
    # master itself stays untouched, so the next refresh still diffs against a
    # full manifest and a crashed apply cannot leave it half-pruned.
    # False for a fresh live backup, which the restore prunes in place (it is
    # disposable by nature, so no copy is needed).
    master: bool = False
    # Where the per-apply restore view is built. It must sit on the same
    # filesystem as the master so the view's payload hardlinks stay links
    # instead of degrading into full copies. Empty for live backups.
    view_root: str = ""
    # Directory holding the photos/videos pulled over AFC in parallel with this
    # backup ('' when the media stayed in the mobilebackup2 backup — those
    # manifest rows ride Phase 3's protective restore). Phase 5 pushes this
    # tree back to the device via AFC, after the restore's reboot and reconnect.
    media_src: str = ""


# Minimum free disk space required before any device backup is started.
# Backups can easily reach several GB (photos, app data), so filling the disk
# mid-backup is a real hazard.
#
# PosterBoard workspaces and live protective backups use the configured
# backup storage volume. Callers that
# pass a path must pass the one they actually write to — on a multi-volume Mac
# the check has to measure the right disk.
MIN_FREE_DISK_GB = 5.0


def _min_free_disk_bytes() -> int:
    return int(MIN_FREE_DISK_GB * (1024 ** 3))


def check_disk_space(path: str = None, min_free_bytes: int = None) -> None:
    """Raise ``NuggetException`` if free disk space is below the backup threshold.

    Device backups are written to disk (temp directory by default); a full
    backup can be tens of GB. Fail early with a clear error instead of filling
    the disk mid-backup, which would corrupt the backup and the apply flow.
    """
    import tempfile
    if path is None:
        path = tempfile.gettempdir()
    os.makedirs(path, exist_ok=True)  # disk_usage requires an existing path
    if min_free_bytes is None:
        min_free_bytes = _min_free_disk_bytes()
    usage = shutil.disk_usage(path)
    if usage.free < min_free_bytes:
        free_gb = usage.free / (1024 ** 3)
        required_gb = min_free_bytes / (1024 ** 3)
        raise BackupStorageError(
            QCoreApplication.translate(
                "Nugget",
                "Not enough free disk space: only {0} GB available, at least {1} GB is required for the backup. "
                "Free up space on your computer (backups are written to {2}) and try again.",
            ).format(f"{free_gb:.1f}", f"{required_gb:.1f}", path), location="computer"
        )


async def check_disk_space_for_backup(lockdown_client=None, path: str = None,
                                      min_free_bytes: int = None) -> int:
    """Check free disk space before a device backup against the static floor.

    Only the small ``MIN_FREE_DISK_GB`` floor is enforced here — demanding the
    device's whole used capacity reflected nothing: the protective backup is
    selective (no AppDomain sandboxes) and photos ride the AFC channel, so a
    256GB phone with 200GB of apps demanded more space than the real write
    (tens of GB) needed. Real exhaustion stays covered by the honest
    free-space reporting to the device and its own verdict (DLPurgeDiskSpace
    → ErrorCode 105), which raises with concrete numbers.
    Returns the enforced minimum in bytes.
    """
    if min_free_bytes is None:
        min_free_bytes = _min_free_disk_bytes()
    check_disk_space(path=path, min_free_bytes=min_free_bytes)
    return min_free_bytes

# Bump SSL handshake timeout — the default 10 seconds is too short for
# mobilebackup2 service startup on busy or post-reboot devices (iOS 27+).
# The native engine applies its own service-start retries; nothing to patch
# here any more (the pymobiledevice3 DeviceLink layer is gone).


# Resolve the executor through its defining module, including Python 3.15.
from src.utils.async_disk import ensure_thread_executor

ensure_thread_executor()

from src.utils.log_util import log_debug, log_error, log_info, log_warn

# --- DeviceLink protocol constants (from simpleidevice.services.device_link) ---
# Backup metadata files that must always be preserved (never filtered out)
from .backup_store import (
    WORKING_COPY_PREFIX,
    _copy_backup_tree,
    _payload_inventory,
    _remove_orphan_payloads,
    discard_protective_working_copy,
    make_protective_working_copy,
)

# Domains whose files should be kept in the protective backup.
PROTECTIVE_DOMAINS = frozenset({
    "CameraRollDomain",  # Actual photos and videos (DCIM/)
    "MediaDomain",       # Photo metadata (PhotoData/), PhotoStream, other media
    "MessagesDomain",    # iMessage / SMS / MMS (preserved across safe-state recovery)
})

# KeychainDomain is only included when the user has backup encryption
# enabled — keychain payloads are encrypted at rest and iOS rejects
# unencrypted keychain entries in a backup. Keeping these entries is not proof
# that Apple Watch pairing can be reconstructed after a restore.
KEYCHAIN_DOMAIN = "KeychainDomain"

# Path prefixes within HomeDomain that contain Apple ID account data and
# user settings.
APPLE_ID_PATH_PREFIXES = (
    "Library/Accounts",              # Account database (Accounts3.sqlite)
    "Library/ConfigurationProfiles",  # Configuration profiles
    "Library/Preferences",           # User settings (dark mode, wallpaper, etc.)
)

# NOTE: ConfigurationProfiles (MDM/VPN/WebClip) backup was added in commit
# 25006f5 (Aug 12) and later removed again in the 8.3 hotfix (875d4e1) — the
# widened Phase 3 restore scope rolled back applied tweaks on repeat apply and
# corrupted the PosterBoard database. It was then re-added on top of the
# iOS 27 five-phase restore, which no longer shares scope with the tweak
# pass, so profiles now ride the protective backup without those regressions.
# Restoring profiles is still best-effort: iOS may re-install MDM profiles
# independently of the backup.

# Path prefixes within HomeDomain that hold SpringBoard's home screen layout
# and icon state. Restoring these keeps the home screen (icon layout, folders,
# dock) intact after the iOS 27 "safe state recovery" wipe.
SPRINGBOARD_PATH_PREFIXES = (
    "Library/SpringBoard",
)

WATCH_STATE_PATH_PREFIXES = (
    "Library/DeviceRegistry",
    "Library/DeviceRegistry.state",
)

KEYBOARD_PATH_PREFIXES = ('Library/Keyboard',)

# Path prefixes within HomeDomain holding the Control Center module layout
# (Library/ControlCenter/ModuleConfiguration.plist). Not part of the
# "user settings" prefix above, so it must be listed explicitly — otherwise
# the iOS 27 wipe resets Control Center to its default modules.
CONTROL_CENTER_PATH_PREFIXES = (
    "Library/ControlCenter",
)

# Path prefixes within HomeDomain holding iOS Shortcuts (the Shortcuts app:
# Library/Shortcuts/Shortcuts.sqlite, ShortcutIcons/, VoiceShortcuts/...).
# Automations and custom shortcuts are pure user data and would be lost to
# the iOS 27 "safe state recovery" wipe without an explicit entry.
SHORTCUTS_PATH_PREFIXES = (
    "Library/Shortcuts",
)

# Path prefixes within HomeDomain holding Safari "Add to Home Screen" web
# clips (Library/WebClips/<UUID>.webclip/Info.plist + icon.png). Pure user
# data that the iOS 27 "safe state recovery" wipe would discard; the icon
# layout (IconState.plist) references them by bundle id. The whole tree is
# kept, so a web app's own WKWebsiteDataStore under <.webclip>/Storage/
# (___IndexedDB, Default/<profile>/local storage, cookies, HSTS) rides along —
# that is where iOS 26/27 keeps installed-PWA data.
WEB_CLIPS_PATH_PREFIXES = (
    "Library/WebClips",
)

# Older/alternative HomeDomain homes for installed web-app data. iOS has kept
# per-web-app state under Library/WebApp (WebAppCache, WebAppLocalStorage) on
# some releases, and the modern shared WKWebsiteDataStore (ServiceWorkers,
# IndexedDB, LocalStorage per profile) under Library/WebKit/WebsiteData when
# a web app runs against the Safari store. Covering both makes PWA data
# survive the wipe regardless of which layout the release uses — the browser's
# own store lives in AppDomain-com.apple.mobilesafari and is out of scope.
WEB_APP_PATH_PREFIXES = (
    "Library/WebApp",
)
WEBKIT_WEBSITE_DATA_PATH_PREFIXES = (
    "Library/WebKit/WebsiteData",
)

# Path prefixes within HomeDomain holding the contacts database
# (Library/AddressBook/AddressBook.sqlitedb + -wal/-shm and
# AddressBookImages.sqlitedb). The iOS 27 "safe state recovery" wipe would
# otherwise discard every contact.
ADDRESS_BOOK_PATH_PREFIXES = (
    "Library/AddressBook",
)

# Path prefixes within HomeDomain holding the *system authorization state*:
# the per-app permission grants and the per-app notification settings.
#
# These live in HomeDomain, but they are NOT part of APPLE_ID_PATH_PREFIXES
# and they are not user-visible preferences, so the keep-set used to drop
# them. That is what made a restore reset app permissions: the iOS 27
# safe-state recovery keeps only what the backup carries, so an empty auth
# state came back from the restore.
#
#   * ``Library/TCC/TCC.db`` is the Transparency, Consent and Control
#     database — the single source of truth for every per-app grant
#     (camera, microphone, photos, contacts, location, and the per-app
#     Wi-Fi / local-network access behind the "Wireless" switch).
#   * ``Library/UserNotifications/<uuid>/`` holds the per-app notification
#     settings (categories, topics, schedules, push registration).
#   * ``Library/BulletinBoard/VersionedSectionInfo.plist`` holds the
#     notification-center section state (which app may show what).
#
# Without them the device comes back from the iOS 27 safe-state recovery
# with a fresh TCC database and default notification state, so every app
# asks for camera/photos/notification permission again.
#
# The iOS 27 upload names arrive under the physical HomeDomain tree
# (``/.b/<n>/Library/TCC/TCC.db``), so the upload side matches these by
# path prefix too (see ``_path_match``).
#
# Nothing Nugget writes lives under these trees, so — unlike the
# statusBarOverrides skip above — restoring the captured copy can never
# hand a stale tweak value back to the device.
PERMISSION_STATE_PATH_PREFIXES = (
    "Library/TCC",
    "Library/UserNotifications",
    "Library/BulletinBoard",
)

# Path prefixes within HomeDomain holding the Files app / cloud-file state:
# the FileProvider domain databases and the iCloud Drive sync database
# (CloudDocs).
#
# A Files app Favorite is a rank on a provider item (``favoriteRank``, also
# mirrored in the ``com.apple.metadata:kMDItemFavoriteRank`` xattr), and the
# provider that owns it keeps that rank in its own database. Both databases
# used to be dropped from the protective backup, so after the iOS 27
# safe-state recovery the Files app still listed the (re-synced or restored)
# favorites while the provider items they referenced were gone: the entries
# opened at the provider root and could not be removed again (issue #106).
#
# Apple's own HomeDomain backup allow-list (``RelativePathsToBackupAndRestore``)
# carries both trees, so a Finder/iTunes backup always restores them and the
# restore system accepts writes there. ``Library/Mobile Documents`` (the
# iCloud Drive payloads) is deliberately NOT carried: CloudDocs keeps the
# item-id mapping, so the content itself re-downloads from iCloud.
#
# Nothing Nugget writes lives under these trees, so restoring the captured
# copy cannot hand a stale tweak value back to the device.
FILES_PROVIDER_PATH_PREFIXES = (
    "Library/Application Support/CloudDocs",
    "Library/Application Support/FileProvider",
)

# Files/dirs inside the protective HomeDomain scope that tweaks write
# themselves — restoring the stale copies would undo the applied tweaks.
# NOTE the archive keeps a capital "S" (StatusBarOverrides.archive): the
# lowercase classic prefix does NOT match it (Python compares case-sensitively
# and the device filesystem does too), so it needs its own entry. Without it the
# applied carrier override was captured by Phase 1 and handed straight back by
# Phase 3, i.e. a status bar reset looked like it did nothing on iOS 27.
_SKIP_PATH_PREFIXES = (
    "Library/SpringBoard/statusBarOverrides",          # iOS ≤26 classic binary struct
    "Library/SpringBoard/StatusBarOverrides.archive",  # iOS 27+ NSKeyedArchiver record
)

# Files iOS manages internally and rejects if included in a sparse backup
# with incorrect metadata (e.g. wrong protection class). With copy=True the
# existing on-device data is preserved anyway, so skipping them is safe.
_SKIP_FILES = frozenset({
    "keychain-backup.plist",    # iOS validates protection class, rejects flags=4
})

# PosterBoard sqlite database carried by the protective backup so wallpaper
# applies need no second device backup. Scope note: the database lives in the
# cache MASTER only — clean_backup_for_restore prunes it from the restore copy
# so Phase 3 never clobbers the tweaked database Phase 2 lays down. Because
# the master is incrementally refreshed BEFORE extraction, the extracted DB
# always mirrors the live on-device state.
# The store directory carries a structure version (61, 62, ...) that varies
# between iOS releases, so matching is done by FILE NAME, not full path.
POSTERBOARD_DB_DOMAIN = "AppDomain-com.apple.PosterBoard"
POSTERBOARD_DB_NAME = "PBFPosterExtensionDataStoreSQLiteDatabase.sqlite3"
POSTERBOARD_DB_STORE_DIR = "PRBPosterExtensionDataStore"


def _is_protective_file(domain: str, relative_path: str, include_photos: bool = True, include_keychain: bool = False,
                        exclude_afc_media_trees: bool = False,
                        include_permission_state: bool = True) -> bool:
    """Check if a file belongs in the protective backup."""
    filename = relative_path.rsplit("/", 1)[-1]
    # keychain-backup.plist carries the KeychainDomain payload. It is rejected
    # when restored unencrypted (iOS validates protection class, flags=4), but
    # with an encrypted backup — exactly the case where include_keychain is set —
    # the device decrypts it on restore, so it must be kept.
    if filename in _SKIP_FILES and not (include_keychain and filename == "keychain-backup.plist"):
        return False
    if is_preference_file(domain, relative_path):
        return True
    if domain == 'KeyboardDomain':
        return True
    if domain == "HomeDomain":
        if relative_path.startswith(_SKIP_PATH_PREFIXES):
            return False
        return (relative_path.startswith(APPLE_ID_PATH_PREFIXES)
                or relative_path.startswith(SPRINGBOARD_PATH_PREFIXES)
                or any(relative_path == root or relative_path.startswith(root + '/')
                       for root in WATCH_STATE_PATH_PREFIXES)
                or any(relative_path == root or relative_path.startswith(root + '/')
                       for root in KEYBOARD_PATH_PREFIXES)
                or relative_path.startswith(CONTROL_CENTER_PATH_PREFIXES)
                or relative_path.startswith(SHORTCUTS_PATH_PREFIXES)
                or relative_path.startswith(WEB_CLIPS_PATH_PREFIXES)
                or relative_path.startswith(WEB_APP_PATH_PREFIXES)
                or relative_path.startswith(WEBKIT_WEBSITE_DATA_PATH_PREFIXES)
                or relative_path.startswith(ADDRESS_BOOK_PATH_PREFIXES)
                or any(relative_path == root or relative_path.startswith(root + '/')
                       for root in FILES_PROVIDER_PATH_PREFIXES)
                or (include_permission_state
                    and relative_path.startswith(PERMISSION_STATE_PATH_PREFIXES)))
    if include_photos and domain in PROTECTIVE_DOMAINS:
        # Media trees moved to the AFC channel (DCIM, PhotoStreamsData) are not
        # uploaded by mobilebackup2 at all — the manifest rows the device still
        # records for them must be pruned too, or Phase 3 tries to restore
        # payloads that were never written (MBErrorDomain/205).
        if exclude_afc_media_trees and _media_tree_scope(relative_path) in AFC_MEDIA_TREES:
            return False
        return True
    if include_keychain and domain == KEYCHAIN_DOMAIN:
        return True
    return False


def _norm_device_name(device_name: str) -> str:
    return device_name.replace("\\", "/").lstrip("/")


def _domain_match(device_name: str, domain: str) -> bool:
    name = _norm_device_name(device_name)
    return name == domain or name.startswith(f"{domain}/")


def _path_match(device_name: str, path: str) -> bool:
    """Match a HomeDomain-scoped path prefix against a device-side upload name.

    Accepts the three layouts seen in the wild:
    - bare physical path: ``Library/Preferences/...``
    - legacy domain-qualified: ``HomeDomain/Library/Preferences/...``
    - iOS 27 physical tree: ``/.b/<n>/Library/Preferences/...`` (via ``_tree_match``)

    App-container names (``AppDomain-.../`` or ``Containers/.../Library/...``)
    never match: they sit under a different root and are out of protective
    scope. (An earlier substring form ``f"/{path}/" in name`` did match them,
    which is how app plists/WebKit data leaked into the backup.)
    """
    name = _norm_device_name(device_name)
    if name == path or name.startswith(f"{path}/"):
        return True
    if name == f"HomeDomain/{path}" or name.startswith(f"HomeDomain/{path}/"):
        return True
    return _tree_match(device_name, path)


def _device_tree_name(device_name: str) -> str:
    """Normalised device name with the iOS 27+ backup-session root stripped.

    On iOS 27 the device uploads the raw filesystem tree: names arrive as
    ``/.b/<n>/Media/DCIM/IMG_0001.PNG`` with the logical domain (``CameraRollDomain``)
    absent from the name entirely. Stripping the ``.b/<n>/`` root yields the
    physical relative path (``Media/DCIM/IMG_0001.PNG``); legacy domain-qualified
    names (``HomeDomain/Library/...``) pass through unchanged so the domain-style
    matchers keep working on older iOS.
    """
    name = _norm_device_name(device_name)
    for prefix in (".b", "b"):
        if name.startswith(f"{prefix}/"):
            name = name[len(prefix) + 1:]
            if name.split("/", 1)[0].isdigit():
                return name.split("/", 1)[1]
            break
    return name


def _tree_match(device_name: str, *trees: str) -> bool:
    """Match a device name against physical tree roots (iOS 27+ layout).

    ``CameraRollDomain``/``MediaDomain`` files live under the top-level ``Media``
    node (DCIM/, PhotoData/, PhotoStream/...), iMessage data under
    ``Library/Messages`` etc., and the keychain export under ``Keychains/``.
    App-container media sits deeper under ``Containers/...`` (and app containers
    are skipped device-side anyway), so a bare first-segment comparison is
    unambiguous.
    """
    name = _device_tree_name(device_name)
    for tree in trees:
        if name == tree or name.startswith(f"{tree}/"):
            return True
    return False


def _media_tree_scope(device_name: str) -> str:
    """Top-level ``Media`` child an upload lives under, or ``""`` if none.

    Handles every layout the filters see:
    - iOS 26 domain-qualified: ``CameraRollDomain/Media/DCIM/IMG_1.JPG``
    - iOS 27 physical tree: ``/.b/<n>/Media/DCIM/IMG_1.JPG`` (also bare ``Media/...``)

    ``PhotoData`` files return ``"PhotoData"`` etc. Files elsewhere in the
    backup (HomeDomain, MessagesDomain, ...) return ``""``.
    """
    name = _device_tree_name(device_name)
    for prefix in ("CameraRollDomain/Media/", "MediaDomain/Media/", "Media/"):
        if name.startswith(prefix):
            rest = name[len(prefix):]
            seg = rest.split("/", 1)[0]
            return seg
    return ""


def _posterboard_db_match(device_name: str) -> bool:
    """Match the PosterBoard sqlite database by its physical file name.

    The store directory carries a structure version (61, 62, ...) that varies
    between iOS releases and lives inside an app container either as
    ``AppDomain-com.apple.PosterBoard/...`` (iOS 26) or under the raw file tree
    ``/.b/<n>/Containers/...`` (iOS 27), so matching is done by file name, not
    path or domain. Matching is pinned to the (unique) database file name only —
    the ``PRBPosterExtensionDataStore`` store-dir name also varies across iOS
    releases and is missing entirely from some iOS 27.x upload paths.
    """
    name = _norm_device_name(device_name)
    return POSTERBOARD_DB_NAME in name


def backup_category_for(device_name: str) -> BackupStatus:
    """Progress label for the kind of data a device upload belongs to.

    Only ever a label — it says what a long, quiet backup is working on. The
    name shapes differ per iOS release: iOS 26 sends domain-qualified names
    (``CameraRollDomain/Media/...``) while iOS 27+ sends the raw filesystem
    tree (``/.b/<n>/Media/...``). ``_device_tree_name`` normalises both, so a
    physical ``Media/`` or ``Keychains/`` root lands in the same category as
    its domain form; without that every iOS 27 upload fell through to the
    generic "Device data", which is the label a stalled apply appeared to sit
    on forever.
    """
    low = _device_tree_name(device_name or "").lower()

    def under(*roots: str) -> bool:
        return any(low == root or low.startswith(f"{root}/") for root in roots)

    if "keychaindomain" in low or under("keychains"):
        return BackupStatus(QCoreApplication.translate("Nugget", "Keychain"), "keychain")
    if "messagesdomain" in low or under("library/messages"):
        return BackupStatus(QCoreApplication.translate("Nugget", "Messages"), "messages")
    if "camerarolldomain" in low or "mediadomain" in low or under("media"):
        return BackupStatus(QCoreApplication.translate("Nugget", "Photos and videos"), "photos")
    if "accounts" in low or "appleaccount" in low:
        return BackupStatus(QCoreApplication.translate("Nugget", "Apple account"), "account")
    if "springboard" in low or "home screen" in low:
        return BackupStatus(QCoreApplication.translate("Nugget", "Home screen"), "home")
    if "shortcuts" in low:
        return BackupStatus(QCoreApplication.translate("Nugget", "Shortcuts"), "shortcuts")
    if "poster" in low:
        return BackupStatus(QCoreApplication.translate("Nugget", "Wallpaper data"), "wallpaper")
    if "preferences" in low or "configurationprofiles" in low:
        return BackupStatus(QCoreApplication.translate("Nugget", "Settings"), "settings")
    return BackupStatus(QCoreApplication.translate("Nugget", "Device data"), "backup")


def backup_disk_space_message(path, available_bytes=None) -> str:
    """Describe a host-side backup space refusal using the actual destination."""
    if available_bytes is None:
        try:
            available_bytes = shutil.disk_usage(path).free
        except OSError:
            pass
    available = (QCoreApplication.translate("Nugget", "Available on that drive: {0} GiB.")
                 .format(f"{available_bytes / (1024 ** 3):.1f}")
                 if available_bytes is not None else "")
    return QCoreApplication.translate(
        "Nugget",
        "The device refused the backup because the backup drive does not have enough free disk space.\n\n"
        "Backup location: {0}\n{1}\n\n"
        "Free space on that drive, or choose a drive with more room in Settings → Backup → "
        "Backup/Cache Location, then retry. A filtered backup can still require space for "
        "the device's full backup estimate.").format(path, available)


def is_protective_device_file(device_name: str, include_photos: bool = True,
                              include_posterboard: bool = False,
                              include_keychain: bool = False,
                              exclude_afc_media_trees: bool = False,
                              include_permission_state: bool = True) -> bool:
    """Mid-stream backup filter: match an upload's device-side name against the keep-set.

    On iOS 26 upload names carry the domain and path (``HomeDomain/Library/...``),
    mirroring pymobiledevice3's own BackupSelectionRule matching. On iOS 27 the
    device uploads the raw filesystem tree (``/.b/<n>/Media/DCIM/...``) with no
    domain in the name, so the keep-set is matched against the physical tree
    roots instead (see ``_tree_match``). Rejected payloads are drained by the
    DeviceLink; their Manifest.db rows survive so subsequent incremental backups
    do not re-upload them.
    """
    if is_preference_upload(_device_tree_name(device_name)):
        return True
    for domain in (("CameraRollDomain", "MediaDomain") if include_photos else ()) + \
            ("SystemPreferencesDomain", "MessagesDomain", "AddressBookDomain", "KeyboardDomain"):
        if _domain_match(device_name, domain):
            # Media trees moved to the AFC channel are handed to AFC, not this
            # backup — drop their uploads mid-stream so their payloads never
            # hit disk (the same exclusion prunes their manifest rows later).
            if exclude_afc_media_trees and _media_tree_scope(device_name) in AFC_MEDIA_TREES:
                continue
            return True
    if _tree_match(device_name, 'preferences'):
        return True
    if include_photos and not (exclude_afc_media_trees
                               and _media_tree_scope(device_name) in AFC_MEDIA_TREES) \
            and _tree_match(device_name, "Media"):
        return True
    if _tree_match(device_name, "Library/Messages", "Library/SMS", "Library/MessagesMetaData"):
        return True
    if include_keychain and (_domain_match(device_name, KEYCHAIN_DOMAIN)
                             or _tree_match(device_name, "Keychains")):
        return True
    for prefix in (APPLE_ID_PATH_PREFIXES + SPRINGBOARD_PATH_PREFIXES
               + WATCH_STATE_PATH_PREFIXES
               + KEYBOARD_PATH_PREFIXES
               + CONTROL_CENTER_PATH_PREFIXES + SHORTCUTS_PATH_PREFIXES
               + WEB_CLIPS_PATH_PREFIXES + WEB_APP_PATH_PREFIXES
               + WEBKIT_WEBSITE_DATA_PATH_PREFIXES
               + ADDRESS_BOOK_PATH_PREFIXES
               + FILES_PROVIDER_PATH_PREFIXES
               + (PERMISSION_STATE_PATH_PREFIXES if include_permission_state else ())):
        if _path_match(device_name, prefix):
            return True
    if include_posterboard and _posterboard_db_match(device_name):
        return True
    return False


BACKUP_STALL_TIMEOUT_SECS = 300.0
BACKUP_AUTH_HINT_SECS = 30.0
BACKUP_CANCEL_GRACE_SECS = 45.0

_BACKUP_AUTH_LOG_MARKERS = ("waiting for passcode",)
_BACKUP_ACTIVE_LOG_MARKERS = (
    "receiving files",
    "moving ",
    "removing ",
    "copying ",
    "backup filter skipped",
    "dlmessagegetfreediskspace",
)
_BACKUP_STARTUP_LOG_MARKERS = (
    "starting backup",
    "requesting backup",
    'started "',
    "negotiated protocol",
    "reading info.plist",
    "full backup mode",
    "incremental backup mode",
    "enforcing full backup",
)


def backup_stall_timeout_secs() -> float:
    """Inactivity budget before a silent protective backup is aborted."""
    raw = os.environ.get("GOLDENNUGGET_BACKUP_STALL_SECS", "").strip()
    if raw:
        try:
            value = float(raw)
        except ValueError:
            value = BACKUP_STALL_TIMEOUT_SECS
    else:
        value = BACKUP_STALL_TIMEOUT_SECS
    return max(1.0, value)


def _backup_stall_message(
    *,
    transfer_started: bool,
    auth_waiting: bool,
    last_progress: float,
    idle_secs: float,
) -> str:
    idle_int = max(1, int(idle_secs))
    if not transfer_started or auth_waiting:
        return QCoreApplication.translate(
            "Nugget",
            "The protective backup waited {0}s without starting data transfer from the iPhone. "
            "Unlock the iPhone, enter its passcode if prompted, keep the screen awake, and try again. "
            "Nothing on the iPhone was modified.",
        ).format(idle_int)
    return QCoreApplication.translate(
        "Nugget",
        "The iPhone stopped sending backup data at {0:.0f}% for {1}s. "
        "Unlock the iPhone, plug the USB cable directly into the computer without a hub, and try again. "
        "Nothing on the iPhone was modified.",
    ).format(last_progress, idle_int)


class ProtectiveBackupService:
    """Mobilebackup2Service tuned for fast protective backups.

    - Mid-stream payload filtering happens inside the native
      ``sid_backup2_run`` engine (``Mobilebackup2Service`` passes a
      ``filter_callback`` through ``sid_backup2_options_t.filter``), so Phase 1
      talks to the C library directly and never spawns or drives a
      pymobiledevice3 ``DeviceLink``.
    - Native logs/progress feed an inactivity watchdog and passcode-prompt
      detector so a silent iPhone cannot hang Stage 1 forever.
    """

    SERVICE_NAME = "com.apple.mobilebackup2"

    def __init__(self, lockdown, include_posterboard: bool = False, authentication_callback=None):
        self._lockdown = lockdown
        # Accepts a native backend device or a pymobiledevice3-shaped
        # lockdown client (idevice_bindings.compat.golden_nugget adapter) and
        # resolves the native handle underneath.
        self._device = Mobilebackup2Service._coerce(lockdown)
        self.include_posterboard = include_posterboard
        self.authentication_callback = authentication_callback
        self._native: Optional[Mobilebackup2Service] = None
        self._cancel_event = threading.Event()
        self.transfer_started = False

    # -- native engine access ---------------------------------------------
    @property
    def native_service(self) -> Optional[Mobilebackup2Service]:
        if self._native is None and self._device is not None:
            self._native = Mobilebackup2Service(self._device)
        return self._native

    def cancel(self) -> None:
        """Signal the running backup engine to stop."""
        self._cancel_event.set()
        service = self._native
        if service is not None and hasattr(service, "cancel"):
            try:
                service.cancel()
            except Exception:
                pass

    async def __aenter__(self) -> "ProtectiveBackupService":
        return self

    async def __aexit__(self, *exc: Any) -> bool:
        await self.close()
        return False

    async def close(self) -> None:
        # The caller owns the lockdown session. Startup retries and the
        # parallel media transfer may still need it after this attempt.
        service, self._native = self._native, None
        if service is not None:
            await service.close()

    async def get_will_encrypt(self) -> bool:
        service = self.native_service
        if service is None:
            raise NuggetException(
                "no native device handle available for the protective backup")
        return await service.get_will_encrypt()

    async def backup(
        self,
        full: bool = True,
        backup_directory: str = ".",
        progress_callback=None,
        filter_callback=None,
        password: str = "",
        cancel_event: Optional[threading.Event] = None,
        stall_timeout: Optional[float] = None,
        auth_hint_delay: Optional[float] = None,
    ) -> None:
        service = self.native_service
        if service is None:
            raise NuggetException(
                "no native device handle available for the protective backup")
        effective_cancel = cancel_event if cancel_event is not None else self._cancel_event
        if cancel_event is None:
            effective_cancel.clear()
        elif effective_cancel.is_set():
            raise NuggetException(
                QCoreApplication.translate("Nugget", "Protective backup cancelled before start."))

        loop = asyncio.get_running_loop()
        loop_thread_id = threading.get_ident()
        auth_lock = threading.Lock()
        last_activity = [time.monotonic()]
        auth_waiting = [False]
        consecutive_timeouts = [0]
        last_progress = [0.0]
        stalled = [False]
        stall_reason = [""]

        def _set_auth(presented: bool) -> None:
            with auth_lock:
                if auth_waiting[0] == presented:
                    return
                auth_waiting[0] = presented
            callback = self.authentication_callback
            if callback is None:
                return
            if threading.get_ident() == loop_thread_id:
                callback(presented)
            else:
                try:
                    loop.call_soon_threadsafe(callback, presented)
                except RuntimeError:
                    pass

        def _touch_activity(*, clear_auth: bool = False) -> None:
            last_activity[0] = time.monotonic()
            consecutive_timeouts[0] = 0
            if clear_auth:
                _set_auth(False)

        def _wrapped_filter(backup_file) -> bool:
            self.transfer_started = True
            _touch_activity(clear_auth=True)
            if filter_callback is None:
                return True
            return bool(filter_callback(backup_file))

        def _progress(value: float) -> None:
            last_progress[0] = value
            # The worker may finish before the loop delivers queued progress.
            if value > 0:
                self.transfer_started = True
            _touch_activity(clear_auth=value > 0)
            if progress_callback is not None:
                try:
                    loop.call_soon_threadsafe(progress_callback, value)
                except RuntimeError:
                    pass

        def _on_log(message: str) -> None:
            for raw_line in (message or "").splitlines():
                line = raw_line.strip()
                if not line:
                    continue
                log_info(f"Phase 1 [native] {line}")
                low = line.casefold()
                if any(marker in low for marker in _BACKUP_AUTH_LOG_MARKERS):
                    _touch_activity(clear_auth=False)
                    _set_auth(True)
                elif any(marker in low for marker in _BACKUP_ACTIVE_LOG_MARKERS):
                    _touch_activity(clear_auth=True)
                elif any(marker in low for marker in _BACKUP_STARTUP_LOG_MARKERS):
                    _touch_activity(clear_auth=False)

        def _on_info(message: str) -> None:
            low = (message or "").strip().casefold()
            if not low:
                return
            if "device is not ready yet" in low:
                consecutive_timeouts[0] += 1
                if consecutive_timeouts[0] % 2 == 0:
                    idle = int(time.monotonic() - last_activity[0])
                    log_warn(
                        f"Phase 1 [native] device still silent ({idle}s, "
                        f"waiting_for_passcode={auth_waiting[0]})"
                    )
            elif "receiving batch:" in low:
                _touch_activity(clear_auth=True)

        def _cancel_native() -> None:
            effective_cancel.set()
            if hasattr(service, "cancel"):
                try:
                    service.cancel()
                except Exception:
                    pass

        def _run_native() -> None:
            if hasattr(service, "run"):
                cmd_enum = getattr(_simpleidevice, "Command", None)
                backup_cmd = cmd_enum.BACKUP if cmd_enum is not None else 0
                service.run(
                    backup_cmd,
                    backup_directory,
                    force_full=full,
                    verbose=True,
                    progress=_progress,
                    log=_on_log,
                    info=_on_info,
                    cancel_event=effective_cancel,
                    filter_callback=_wrapped_filter,
                    password=password or None,
                )
            else:
                service.backup_sync(
                    full=full,
                    backup_directory=backup_directory,
                    progress_callback=_progress,
                    filter_callback=_wrapped_filter,
                    password=password,
                )

        effective_timeout = (
            max(0.05, float(stall_timeout))
            if stall_timeout is not None
            else backup_stall_timeout_secs()
        )
        effective_hint_delay = (
            max(0.0, float(auth_hint_delay))
            if auth_hint_delay is not None
            else BACKUP_AUTH_HINT_SECS
        )
        poll_step = max(0.05, min(5.0, effective_timeout / 4.0))

        worker_task = asyncio.create_task(asyncio.to_thread(_run_native))

        async def _watchdog() -> None:
            while not worker_task.done():
                await asyncio.sleep(poll_step)
                if worker_task.done():
                    break
                idle = time.monotonic() - last_activity[0]
                if (not self.transfer_started and not auth_waiting[0]
                        and effective_hint_delay < effective_timeout
                        and idle >= effective_hint_delay):
                    log_info(
                        f"Phase 1: no backup data after {int(idle)}s — "
                        "prompting user to check iPhone passcode/unlock"
                    )
                    _set_auth(True)
                if idle >= effective_timeout:
                    stalled[0] = True
                    stall_reason[0] = _backup_stall_message(
                        transfer_started=self.transfer_started,
                        auth_waiting=auth_waiting[0],
                        last_progress=last_progress[0],
                        idle_secs=idle,
                    )
                    log_error(
                        f"Phase 1: protective backup stalled for {int(idle)}s "
                        f"(transfer_started={self.transfer_started}, "
                        f"waiting_for_passcode={auth_waiting[0]}, "
                        f"progress={last_progress[0]:.1f}%) — cancelling"
                    )
                    _cancel_native()
                    break

        watchdog_task = asyncio.create_task(_watchdog())
        try:
            done, _ = await asyncio.wait(
                {worker_task, watchdog_task},
                return_when=asyncio.FIRST_COMPLETED,
            )
            if worker_task in done:
                watchdog_task.cancel()
                await asyncio.gather(watchdog_task, return_exceptions=True)
                try:
                    worker_task.result()
                except Exception as exc:
                    if stalled[0]:
                        raise BackupStalledError(stall_reason[0]) from exc
                    raise
                if stalled[0]:
                    raise BackupStalledError(stall_reason[0])
            else:
                try:
                    await asyncio.wait_for(
                        asyncio.shield(worker_task),
                        timeout=BACKUP_CANCEL_GRACE_SECS,
                    )
                except TimeoutError:
                    log_warn(
                        f"Phase 1: native backup engine did not exit within "
                        f"{BACKUP_CANCEL_GRACE_SECS:.0f}s after cancel"
                    )
                except Exception as exc:
                    if not stalled[0]:
                        raise
                    raise BackupStalledError(stall_reason[0]) from exc
                if stalled[0]:
                    raise BackupStalledError(stall_reason[0])
        except asyncio.CancelledError:
            _cancel_native()
            watchdog_task.cancel()
            await asyncio.gather(watchdog_task, return_exceptions=True)
            if not worker_task.done():
                try:
                    await asyncio.wait_for(asyncio.shield(worker_task), timeout=5.0)
                except (TimeoutError, Exception):
                    pass
            raise
        finally:
            if not watchdog_task.done():
                watchdog_task.cancel()
                await asyncio.gather(watchdog_task, return_exceptions=True)
            if auth_waiting[0]:
                _set_auth(False)


def _backfill_manifest_placeholders(backup_root: str, udid: Optional[str] = None) -> int:
    """Create zero-byte payloads for manifest rows the filter drained earlier.

    The device validates the new Manifest.db against the files in the backup
    and rejects a row with no payload ("Manifest references files not in
    backup"). Drained payloads keep their manifest rows on purpose, so an
    incremental backup does not re-upload them, which leaves those rows
    without a file. A zero-byte placeholder satisfies the check without
    storing the data.
    """
    root = Path(backup_root)
    if udid and (root / udid / "Manifest.db").is_file():
        device_dir = root / udid
    else:
        device_dir = root
    manifest = device_dir / "Manifest.db"
    if not manifest.is_file():
        return 0
    try:
        connection = sqlite3.connect(f"file:{manifest}?mode=ro", uri=True)
        try:
            rows = connection.execute("SELECT fileID, flags FROM Files").fetchall()
        finally:
            connection.close()
    except sqlite3.Error as error:
        log_debug(f"Placeholder backfill skipped: {error}")
        return 0
    created = 0
    for file_id, flags in rows:
        if not isinstance(file_id, str) or len(file_id) < 2:
            continue
        if flags == 2:  # directory row
            continue
        payload = device_dir / file_id[:2] / file_id
        if payload.exists():
            continue
        try:
            payload.parent.mkdir(parents=True, exist_ok=True)
            payload.touch()
            created += 1
        except OSError:
            continue
    return created


async def _backup_media_on_second_channel(lockdown_client, media_dir: str,
                                          progress_callback=None,
                                          diff: bool = False,
                                          on_progress=None):
    """Pull bulk media over its OWN lockdown connection, in parallel with the backup.

    ``perform_protective_backup`` keeps ``lockdown_client`` for mobilebackup2.
    The AFC pull used to be handed that same client, so both services hung off
    one connection. A dedicated session gives the media pull a second channel:
    it opens its own device/lockdown handle and keeps transferring while the
    protective backup is busy.
    """
    udid = getattr(lockdown_client, "udid", None)
    if not udid:
        # No UDID-bearing client to fork from: keep the old single-channel call.
        return await backup_media_via_afc(
            lockdown_client, media_dir,
            progress_callback=progress_callback, diff=diff,
            on_progress=on_progress)
    from src.devicemanagement.session import lockdown_session
    # autopair=False: a backup must never trigger a pairing dialog. The device
    # is already trusted on the main channel or the backup itself would fail.
    async with lockdown_session(udid, autopair=False) as media_client:
        return await backup_media_via_afc(
            media_client, media_dir,
            progress_callback=progress_callback, diff=diff,
            on_progress=on_progress)


async def perform_protective_backup(
    lockdown_client: LockdownClient,
    backup_root: str,
    progress_callback=None,  # pyright: ignore[reportRedeclaration] (a nested closure uses the same name below)
    include_photos: bool = True,
    include_posterboard: bool = False,
    include_keychain: Optional[bool] = None,
    incremental_ok: bool = False,
    include_afc_media: bool = False,
    media_root: str = None,
    afc_media_diff: bool = False,
    include_permission_state: bool = True,
) -> bool:
    report_progress = progress_callback
    authentication_presented = False
    # A refused usbmux socket while *starting* the backup is safe to retry: no
    # payload has been written yet. Once DeviceLink reports progress, a retry
    # would re-upload files and could leave a truncated master, so it must not
    # happen (see the startup retry loop below).

    def progress_callback(progress):
        if report_progress is not None and not authentication_presented:
            report_progress(progress)

    def authentication_changed(presented):
        nonlocal authentication_presented
        authentication_presented = presented
        if report_progress is not None:
            report_progress(BackupStatus(QCoreApplication.translate(
                "Nugget",
                "iOS authentication prompt detected. Check your iPhone and enter its passcode if requested to continue the protective backup."
                if presented else
                "iOS authentication prompt closed. Waiting for protective backup progress…"),
                "authentication" if presented else "backup"))

    await check_disk_space_for_backup(lockdown_client, path=backup_root)
    if not incremental_ok:
        Path(backup_root).mkdir(parents=True, exist_ok=True)

    # When the media channel is active, the bulk photo trees (DCIM,
    # PhotoStreamsData) go out over AFC in parallel with this mobilebackup2
    # backup. PhotoData — the photo library database plus its protected
    # metadata — is NOT listable over the media AFC service (PhotoData/UBF
    # returns AFC error 10 / PERM_DENIED), so it stays inside this backup:
    # ``include_photos`` keeps it, and the filter's ``exclude_afc_media_trees``
    # drops only the AFC-handled trees (whose payloads are not uploaded here).
    # The manifest prune applies the same exclusion, so no restore-time row
    # points at a payload that was never written.
    #
    # ``media_root`` overrides where the media tree is stored. The LIVE path
    # uses ``afc_media_dir_for(backup_root)`` (a sibling of the run's
    # device_backup); the CACHE path hands over its persistent per-device
    # media store, and with ``afc_media_diff=True`` the refresh only pulls
    # objects that are new/changed on the device (size and device modification
    # time compared against the previous verified pull).
    loop = asyncio.get_running_loop()
    mb_done = [False]
    afc_latest = [None]

    def _emit_afc_progress(done_files: int, total_files: int,
                           done_bytes: int, total_bytes: int) -> None:
        if report_progress is None:
            return
        if total_bytes > 0:
            label = QCoreApplication.translate(
                "Nugget",
                "Backing up photos and videos ({0}/{1} files, {2}/{3} MB)…",
            ).format(
                done_files,
                total_files,
                f"{done_bytes / (1024 * 1024):.1f}",
                f"{total_bytes / (1024 * 1024):.1f}",
            )
            pct = 100.0 * done_bytes / total_bytes
        else:
            label = QCoreApplication.translate(
                "Nugget",
                "Backing up photos and videos ({0}/{1} files)…",
            ).format(done_files, total_files)
            pct = (100.0 * done_files / total_files) if total_files > 0 else 100.0
        pct = max(0.0, min(100.0, pct))
        progress_callback(BackupStatus(label, "photos"))
        progress_callback(pct)

    def _on_afc_progress(done_files: int, total_files: int,
                         done_bytes: int, total_bytes: int) -> None:
        afc_latest[0] = (done_files, total_files, done_bytes, total_bytes)
        if mb_done[0]:
            _emit_afc_progress(done_files, total_files, done_bytes, total_bytes)

    def _emit_mb_category(status: BackupStatus) -> None:
        if not mb_done[0] and report_progress is not None:
            progress_callback(status)

    backup_cancel = threading.Event()
    active_mb: list[Optional[ProtectiveBackupService]] = [None]
    afc_media_task = None
    if include_afc_media:
        media_dir = media_root or afc_media_dir_for(backup_root)
        if media_root is None:
            # Keep channel metadata outside the payload tree so recovery still
            # knows the media was required if that tree is later lost.
            (Path(backup_root).parent / '.afc_media_required').touch()
        afc_media_task = asyncio.create_task(_backup_media_on_second_channel(
            lockdown_client,
            media_dir,
            progress_callback=None,
            diff=afc_media_diff,
            on_progress=_on_afc_progress,
        ))

        def _on_afc_done(task: asyncio.Task) -> None:
            if task.cancelled():
                return
            exc = task.exception()
            if exc is not None:
                log_warn(f"AFC media pull failed ({exc}); cancelling protective backup")
                backup_cancel.set()
                current = active_mb[0]
                if current is not None:
                    current.cancel()

        afc_media_task.add_done_callback(_on_afc_done)
        log_info("Photos/videos over AFC in parallel: pulling "
                 f"{sorted(AFC_MEDIA_TREES)} via AFC; mobilebackup2 keeps "
                 "PhotoData and the rest of the protective scope")

    _pb_names_to_db: list = []
    _totals = {"seen": 0, "kept": 0, "containers": 0}
    _last_category = [None]
    _last_heartbeat = [time.monotonic()]

    def _filter_callback(backup_file):
        name = backup_file.device_name or ""
        category = backup_category_for(name)
        if category != _last_category[0]:
            _last_category[0] = category
            if report_progress is not None:
                loop.call_soon_threadsafe(
                    _emit_mb_category,
                    BackupStatus(category + "…", category.category))
        keep = is_protective_device_file(
            name,
            include_photos=include_photos,
            include_posterboard=include_posterboard,
            include_keychain=include_keychain,
            exclude_afc_media_trees=include_afc_media,
            include_permission_state=include_permission_state)
        _totals["seen"] += 1
        _totals["kept"] += int(keep)
        low = name.lower()
        if "containers/" in low or "/.b/" in low:
            _totals["containers"] += 1
        if include_posterboard and ("poster" in low or POSTERBOARD_DB_NAME.lower() in low):
            _pb_names_to_db.append((name, keep))
            log_debug(f"PB filter {'KEEP' if keep else 'drop'}: {name}")
        # A heartbeat keeps the session log informative during a long silent
        # stretch: without it a wedged transfer and a slow one look identical
        # (the log stops either way until the DeviceLink read timeout fires).
        now = time.monotonic()
        if now - _last_heartbeat[0] >= 60:
            _last_heartbeat[0] = now
            log_info(f"Backup upload heartbeat: seen={_totals['seen']} "
                     f"kept={_totals['kept']} "
                     f"container_paths={_totals['containers']}")
        return keep

    # Off the event loop: this scans the whole manifest and stats every row,
    # while the AFC media pull started above runs its workers on this loop.
    backfilled = await asyncio.to_thread(
        _backfill_manifest_placeholders,
        str(backup_root),
        getattr(lockdown_client, "udid", None),
    )
    if backfilled:
        log_info(f"Backfilled {backfilled} drained payload placeholder(s) "
                 f"so the device's manifest check succeeds")

    is_encrypted = False
    # usbmux can refuse a service socket while the device is settling after a
    # lock/unlock or reconnect (Number 3 / ConnectionFailedError on Windows).
    # The failure used to abort the whole cache refresh even though nothing had
    # been transferred yet. Retry a few times, but ONLY before the first byte
    # of backup progress: a mid-transfer retry would re-upload payloads and
    # could leave a truncated master behind.
    max_startup_attempts = 3
    try:
        for backup_attempt in range(1, max_startup_attempts + 1):
            mb = None
            _pb_names_to_db.clear()
            _totals.update({"seen": 0, "kept": 0, "containers": 0})
            try:
                async with ProtectiveBackupService(
                        lockdown_client, include_posterboard=include_posterboard,
                        authentication_callback=authentication_changed) as mb:
                    try:
                        is_encrypted = await mb.get_will_encrypt()
                    except Exception:
                        pass
                    # Keychain inclusion follows the device's real encryption state unless
                    # the caller pinned it explicitly — saves a redundant round-trip before
                    # this call. The filter callback above reads ``include_keychain`` by
                    # reference, so it picks up the resolved value.
                    if include_keychain is None:
                        include_keychain = is_encrypted
                    if is_encrypted:
                        log_info("Backup encryption already enabled on device.")
                        progress_callback("Using existing backup encryption...")
                    else:
                        progress_callback("Creating protective backup (unencrypted)...")
                    # Name the mode explicitly: "the cache did nothing" reports all
                    # traced back to an encrypted master that was silently rejected by
                    # locate(), so every apply ran a full backup instead of a diff.
                    log_info(
                        f"Protective backup mode: {'incremental' if incremental_ok else 'full'} "
                        f"| root={backup_root} | encrypted={is_encrypted} "
                        f"| stall_timeout={backup_stall_timeout_secs():g}s"
                    )
                    active_mb[0] = mb
                    try:
                        await mb.backup(
                            full=not incremental_ok,
                            backup_directory=backup_root,
                            progress_callback=progress_callback,
                            filter_callback=_filter_callback,
                            cancel_event=backup_cancel,
                        )
                    except NotEnoughDiskSpaceError as e:
                        message = str(e).strip() or backup_disk_space_message(backup_root)
                        log_warn(message)
                        if progress_callback:
                            progress_callback(message)
                        raise BackupDiskSpaceError(message) from e
                    finally:
                        active_mb[0] = None
                break
            except Exception as e:
                # The native engine maps a failed local stat() to the same
                # exception as a missing phone. Reconnecting cannot fix it.
                detail = str(e).casefold()
                if "backup directory" in detail and "does not exist" in detail:
                    raise NuggetException(QCoreApplication.translate(
                        "Nugget", "The backup engine cannot access the backup folder: {0}. "
                        "Check the path and folder permissions.").format(backup_root)) from e
                media_failed = (afc_media_task is not None and afc_media_task.done()
                                and not afc_media_task.cancelled()
                                and afc_media_task.exception() is not None)
                if media_failed:
                    afc_exc = afc_media_task.exception()
                    if isinstance(afc_exc, NuggetException):
                        raise afc_exc from e
                    raise NuggetException(
                        QCoreApplication.translate(
                            "Nugget",
                            "Could not back up photos/videos over AFC: {0}")
                        .format(afc_exc)) from afc_exc
                if (backup_attempt < max_startup_attempts and not _totals["seen"]
                        and (mb is None or not mb.transfer_started)
                        and (is_connection_error(e) or is_backup_not_ready_error(e))):
                    delay = min(2 ** backup_attempt, 8)
                    log_warn(f"Protective backup could not start "
                             f"(attempt {backup_attempt}/{max_startup_attempts}): "
                             f"{type(e).__name__}: {e} — retrying in {delay}s")
                    progress_callback(BackupStatus(QCoreApplication.translate(
                        "Nugget",
                        "Connection interrupted while starting the backup — "
                        "retrying ({0}/{1})…").format(backup_attempt,
                                                      max_startup_attempts), "backup"))
                    await asyncio.sleep(delay)
                    continue
                raise
    except BaseException:
        # A failed run leaves its staging Snapshot behind. The next incremental
        # would enumerate those half-written items and try to move them out
        # again, so drop the scratch tree. Payloads the master already has live
        # in the hash directories, never here.
        shutil.rmtree(os.path.join(str(backup_root), "Snapshot"), ignore_errors=True)
        if afc_media_task is not None:
            # The backup failed — the media pull (still uploading user data) is
            # pointless without a backup to restore it next to. Cancel it and
            # let its cancellation resolve here so it can't mask the real error.
            afc_media_task.cancel()
            try:
                await afc_media_task
            except (asyncio.CancelledError, Exception):
                pass
        raise
    else:
        mb_done[0] = True
        if afc_media_task is not None:
            if not afc_media_task.done() and report_progress is not None:
                progress_callback(BackupStatus(
                    QCoreApplication.translate("Nugget", "Backing up photos and videos…"),
                    "photos",
                    reset_eta=True,
                ))
                if afc_latest[0] is not None:
                    _emit_afc_progress(*afc_latest[0])
            # The media pull either completed alongside the backup or raised on
            # a per-file/connection failure (photos are user data — fail loudly).
            try:
                await afc_media_task
            except NuggetException:
                raise
            except asyncio.CancelledError:
                raise
            except Exception as e:
                raise NuggetException(
                    QCoreApplication.translate(
                        "Nugget",
                        "Could not back up photos/videos over AFC: {0}")
                    .format(e)) from e

    kept = sum(1 for _, keep in _pb_names_to_db if keep)
    log_info(f"Backup upload tally: seen={_totals['seen']} kept={_totals['kept']} "
             f"container_paths={_totals['containers']} | PosterBoard names seen="
             f"{len(_pb_names_to_db)} (kept {kept}, dropped {len(_pb_names_to_db) - kept})")

    return is_encrypted


async def is_backup_encrypted(lockdown_client: LockdownClient) -> bool:
    """Check whether the device currently encrypts its backups."""
    try:
        async with Mobilebackup2Service(lockdown_client) as mb:
            return await mb.get_will_encrypt()
    except Exception as e:
        log_warn(f"Could not read backup encryption state: {e}")
        return False


# --- Live protective backups (the only copy after Phase 2 wipes the device) --
#
# Between Phase 2 (sparse restore, which triggers the iOS 27 wipe) and Phase 3
# (protective restore) the backup directory on this computer is the SOLE copy
# of the user's photos, Apple ID and settings. It therefore must not live in
# the system temp directory — a reboot or an OS temp sweep destroys it — and
# it must never be caught by the routine that disposes of throwaway working
# copies. Both used to be true: every backup and working copy shared the
# ``nugget_protective_`` prefix under ``tempfile.gettempdir()``, so a failed
# apply had its only surviving copy deleted one hour later, with no prompt.
# The default live-backup location is ``protective_base()`` in
# ``src/restore/storage.py`` (Settings -> Backup -> "Backup/Cache Location"
# can move it off the system drive).

# Disposable working copies carry a prefix of their own so the periodic sweep
# in restore.py can never match a real backup.

# Retention for finished live backups: how many to keep per device once the
# restore that uses the new run has finished. Until then the previous run
# stays on disk — Phase 2 can erase the device before Phase 3 puts the new
# backup back.
PROTECTIVE_KEEP_RUNS = 1


def protective_persistent_base() -> Path:
    """Per-user folder holding live protective backups that survive reboots."""
    from src.restore.storage import protective_base
    return protective_base()


def new_protective_backup_dir(udid: str) -> str:
    """Create a fresh, persistent directory for one live protective backup.

    Layout: ``<persistent base>/<udid>/<timestamp>-<pid>/device_backup``.

    A new directory per run means a failed or interrupted backup can never
    damage the previous run's copy — the one thing standing between a wiped
    device and permanent data loss. The returned path is the directory that
    *contains* the device folder, matching what ``clean_backup_for_restore``
    and ``make_protective_working_copy`` expect.
    """
    safe_udid = udid or "unknown"
    # The random suffix keeps two runs in the same second apart: sharing a
    # directory would let a failing backup overwrite the previous run's copy.
    run_dir = (protective_persistent_base() / safe_udid
               / f"{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}-{_uuid.uuid4().hex[:8]}")
    backup_root = run_dir / "device_backup"
    backup_root.mkdir(parents=True, exist_ok=True)
    return str(backup_root)


def list_protective_backups(udid: str) -> list:
    """Completed, usable live backup run directories for ``udid``, newest first.

    A run qualifies only when its Manifest.db landed AND reads as a backup
    that can actually be restored:

    - a run still being taken has no Manifest.db yet — excluded (and thus
      never a prune candidate);
    - a run interrupted mid-upload can leave a truncated/corrupt Manifest.db
      behind. Restoring from it silently skips pruning
      (``clean_backup_for_restore`` returns (0, 0) on an unreadable manifest)
      and ``verify_backup_payloads`` then returns no findings for a
      non-sqlite file, so Phase 3 would ship a backup full of payload-less
      rows and fail with MBErrorDomain/205. Such runs are excluded here, so
      the recovery path falls through to the next newest intact run instead.
    - encrypted manifests are not sqlite and cannot be validated as such;
      they are recognised via ``_is_encrypted_backup`` and kept (the prune
      and verify paths handle decryption downstream).
    """
    safe_udid = udid or "unknown"
    root = protective_persistent_base() / safe_udid
    if not root.is_dir():
        return []
    runs = []
    for entry in root.iterdir():
        device_dir = entry / "device_backup" / safe_udid
        manifest_db = device_dir / "Manifest.db"
        if not entry.is_dir() or not manifest_db.is_file():
            continue
        if (not _validate_sqlite_db(manifest_db)
                and not _is_encrypted_backup(device_dir)):
            log_warn(f"Skipping protective backup {entry.name}: Manifest.db is "
                     f"corrupt or incomplete (interrupted upload?)")
            continue
        runs.append(entry)
    runs.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return runs


def find_latest_protective_backup(udid: str) -> Optional[str]:
    """``backup_root`` of the newest live protective backup for ``udid``.

    Used by the post-failure "Restore data" recovery path. Returns None when
    the device has no stored backup.
    """
    runs = list_protective_backups(udid)
    return str(runs[0] / "device_backup") if runs else None


RESTORE_OK_MARKER = ".restore_completed"


def mark_restore_ok(udid: str) -> None:
    """Record that a protective restore COMPLETED for ``udid``.

    ``prune_protective_backups`` uses this marker to refuse deleting a run
    whose restore never finished: after a failed apply the device is wiped and
    that run may be the only surviving copy of the user's photos.
    """
    try:
        base = protective_persistent_base() / (udid or "unknown")
        base.mkdir(parents=True, exist_ok=True)
        (base / RESTORE_OK_MARKER).write_text(str(time.time()))
    except OSError as exc:
        log_warn(f"Could not record the restore-completion marker: {exc}")


def _last_restore_ok(udid: str) -> float:
    try:
        return float((protective_persistent_base() / (udid or "unknown")
                      / RESTORE_OK_MARKER).read_text())
    except (OSError, ValueError):
        return 0.0


def prune_protective_backups(udid: str, keep: int = PROTECTIVE_KEEP_RUNS) -> int:
    """Drop older live backups for ``udid``, keeping the newest ``keep``.

    Deletes every older run outright — EXCEPT runs whose restore never
    completed (no ``mark_restore_ok`` newer than the run). Returns the number
    of run directories removed.
    """
    runs = list_protective_backups(udid)
    ok_ts = _last_restore_ok(udid)
    removed = 0
    for old in runs[keep:]:
        if old.stat().st_mtime > ok_ts:
            # The restore that consumed this run never finished (the apply
            # died after the wipe) — this may be the only surviving copy of
            # the user's data. Keep it until a restore completes.
            log_warn(f"Keeping unconsumed protective backup (its restore "
                     f"never completed): {old}")
            continue
        shutil.rmtree(old, ignore_errors=True)
        if not old.exists():
            removed += 1
            log_info(f"Pruned old protective backup: {old}")
    return removed


def retire_previous_backups(udid: str, *, restore_finished: bool) -> int:
    """Drop older live backups only after the restore that uses the new one has finished.

    A selective backup finishing is not enough. The sparse restore can erase
    the device before the protective restore puts this backup back, so the
    previous good run has to stay until that restore finishes.
    """
    if not restore_finished:
        log_info("Keeping older protective backups; the restore has not finished")
        return 0
    return prune_protective_backups(udid)


def make_restore_view(master_root: str, udid: str, view_root: str) -> str:
    """Build a disposable restore *view* of the cache master.

    The master is the pristine copy the incremental refresh diffs against, so
    it must never be modified by an apply. The prune and the tweak injection
    therefore run against a view: a hardlink copy of the master's payloads
    plus real copies of its metadata files.

    The metadata is copied for real because the prune rewrites Manifest.db in
    place — a hardlinked manifest would corrupt the master. The payloads are
    hardlinked, which costs no disk space and no data copy; unlinking one in
    the view leaves the master's file untouched.

    ``view_root`` must live on the same filesystem as ``master_root`` so the
    hardlinks stay links instead of degrading into full copies.

    Returns the view's parent directory — the layout the restore code expects
    (``<parent>/<udid>/Manifest.db``).
    """
    src_root = Path(master_root) / udid
    if not src_root.is_dir():
        # Tolerate a root pointing directly at the device directory.
        if (Path(master_root) / "Manifest.db").is_file():
            src_root = Path(master_root)
        else:
            raise NuggetException("Cache master is missing its payload.")

    view_parent = Path(view_root)
    view_device = view_parent / udid
    shutil.rmtree(view_device, ignore_errors=True)
    view_device.mkdir(parents=True, exist_ok=True)
    _copy_backup_tree(src_root, view_device)
    return str(view_parent)


def discard_restore_view(view_root: str, udid: str) -> None:
    """Remove a per-apply restore view.

    The view is a disposable hardlink farm over the master, so deleting it
    frees the directory entries without touching a single byte of payload
    data (the master's own files stay exactly where they are).
    """
    if not view_root:
        return
    shutil.rmtree(Path(view_root) / udid, ignore_errors=True)


def verify_backup_payloads(backup_dir: "str | Path", udid: str,
                           manifest_password: str = "") -> list[str]:
    """Return missing paths, raising when verification could not be performed."""
    from src.restore.verification import inspect_backup_payloads
    return inspect_backup_payloads(
        backup_dir, udid, manifest_password, inventory=_payload_inventory,
        is_sqlite=_validate_sqlite_db, is_encrypted=_is_encrypted_backup,
        decrypt=Mobilebackup2Service._decrypt_backup_manifest_db,
    ).require_verified()


def posterboard_structure_version(rel_path: str) -> int:
    """Derive the PosterBoard store structure version from a manifest path.

    The store directory carries a structure version (61, 62, ...) that varies
    between iOS releases (the codebase historically hardcoded 61, which is
    wrong on newer 26.x builds where Apple bumped the store layout — a
    mismatch makes the injected database land in a dead directory the device
    never reads). The version is the numeric chunk right after the store-dir
    name; when the tree name is absent (some iOS 27 upload paths) it falls
    back to 61, the oldest supported layout.
    """
    marker = f"{POSTERBOARD_DB_STORE_DIR}/"
    idx = rel_path.find(marker)
    if idx >= 0:
        num = ""
        for ch in rel_path[idx + len(marker):]:
            if ch.isdigit():
                num += ch
            else:
                break
        if num:
            return int(num)
    return 61


def _require_usable_pb_snapshot(db_path) -> None:
    """Gate a pulled PosterBoard database on the strong snapshot check.

    ``mobilebackup2`` streams the database while PosterBoard keeps writing and
    iOS 26 leaves the ``-wal`` sibling out of the backup, so the payload is a
    plain copy of a live file. When that copy races a checkpoint it is torn and
    every later step (inject, rewrite, restore) would operate on a corrupt
    database — or lose the user's wallpapers to it. Raise instead, so the
    caller can pull the file again.
    """
    from src.tweaks.posterboard.db_validate import require_usable_snapshot
    require_usable_snapshot(str(db_path))


def extract_posterboard_db(backup_root: str, udid: str, dest_path: str) -> Optional[tuple[str, int]]:
    """Pull the PosterBoard sqlite database out of a (refreshed) protective backup.

    Call this AFTER ``ProtectiveBackupCache.refresh(include_posterboard=True)``
    so the extracted database mirrors the live on-device state. Returns
    ``(destination_path, structure_version)`` — the structure version as parsed
    from the database's manifest path, so the restore can write it back to the
    same store directory it came from — or None when the backup does not carry
    the database (e.g. container inclusion was rejected by the device).

    Raises ``IncompletePosterBoardSnapshot`` when the backup *does* carry the
    file but the copy is torn (see ``_require_usable_pb_snapshot``); that one is
    worth retrying, unlike a container that is simply absent.
    """
    device_dir = Path(backup_root) / udid
    if not device_dir.is_dir():
        if (Path(backup_root) / "Manifest.db").is_file():
            device_dir = Path(backup_root)
        else:
            log_debug(f"extract_posterboard_db: no device dir and no Manifest.db under {backup_root}")
            return None
    manifest_db = device_dir / "Manifest.db"
    if _is_encrypted_backup(device_dir):
        from src.exceptions.nugget_exception import PosterBoardBackupEncryptionError
        raise PosterBoardBackupEncryptionError(
            'PosterBoard extraction requires a readable manifest and decrypted payloads. '
            'This backup is encrypted, not proven corrupted. Automatic re-backup will not fix it.')
    if not _validate_sqlite_db(manifest_db):
        log_warn(f"extract_posterboard_db: Manifest.db at {manifest_db} is missing/encrypted/"
                 f"not a valid SQLite db (backup may be incomplete)")
        return None
    log_debug(f"extract_posterboard_db: scanning {manifest_db}")
    conn = sqlite3.connect(str(manifest_db))
    try:
        pb_rows = conn.execute(
            "SELECT fileID, relativePath FROM Files "
            "WHERE relativePath LIKE ? OR relativePath LIKE ? "
            "ORDER BY relativePath",
            (f"%{POSTERBOARD_DB_NAME}%", f"%{POSTERBOARD_DB_STORE_DIR}%"),
        ).fetchall()
        if not pb_rows:
            # Diagnostics: was the container just not uploaded (no Containers/
            # rows and no Poster-ish rows) or uploaded under an unexpected name
            # (Containers exist, but no row matches the DB name)?
            total_rows = conn.execute("SELECT COUNT(*) FROM Files").fetchone()[0]
            container_count = conn.execute(
                "SELECT COUNT(*) FROM Files WHERE relativePath LIKE '%Containers/%'").fetchone()[0]
            poster_rows = conn.execute(
                "SELECT relativePath FROM Files WHERE relativePath LIKE '%Poster%' "
                "ORDER BY relativePath LIMIT 20").fetchall()
            log_warn(
                f"Master manifest has NO PosterBoard rows ({total_rows} rows total, "
                f"{container_count} under Containers/; Poster-ish sample: "
                f"{[r[0] for r in poster_rows]})")
            return None
    finally:
        conn.close()

    # resolve by FILE NAME: the store dir carries a structure version that
    # varies between iOS releases; prefer the highest-versioned match
    candidates = sorted((r for r in pb_rows if r[1].endswith(POSTERBOARD_DB_NAME)),
                        key=lambda r: r[1], reverse=True)
    if not candidates:
        log_warn(f"No {POSTERBOARD_DB_NAME} among the PosterBoard rows; "
                 f"sample rows: {[r[1] for r in pb_rows[:5]]}")
        return None
    file_id, rel_path = candidates[0]
    structure_version = posterboard_structure_version(rel_path)

    def _payload_for(suffix: str) -> Optional[Path]:
        target = rel_path + suffix
        for fid, rp in pb_rows:
            if rp == target:
                p = device_dir / fid[:2] / fid
                return p if p.is_file() else None
        return None

    main_payload = _payload_for("")
    if main_payload is None:
        log_warn(f"extract_posterboard_db: manifest row for {rel_path} exists but its "
                 f"payload file {device_dir / file_id[:2] / file_id} is missing "
                 f"(mid-stream filter dropped it?)")
        return None

    dest = Path(dest_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    log_debug(f"extract_posterboard_db: using {rel_path} (fileID={file_id}) -> {dest}")

    wal_payload = _payload_for("-wal")
    if wal_payload is None:
        # No WAL sibling — which is what iOS 26 actually uploads, so this is the
        # normal path there: a plain copy of a database the device is still
        # writing. A copy that races a checkpoint is torn, so validate before
        # handing it out (see db_validate) and let the caller re-pull.
        shutil.copyfile(main_payload, dest)
        _require_usable_pb_snapshot(dest)
        return str(dest), structure_version

    # The on-device database runs in WAL mode: recent wallpaper data may live
    # in the -wal sibling rather than the main file. Copy main + wal into a
    # scratch directory (NEVER the -shm: a stale shm desyncs against the wal
    # and is a classic source of "database disk image is malformed"), then
    # use SQLite's online-backup API to fold the wal frames into one clean
    # database file. Plain-copying the bare main file would lose that data.
    work_dir = Path(tempfile.mkdtemp(prefix="nugget_pbwal_"))
    try:
        work_main = work_dir / "posterboard.sqlite3"
        shutil.copyfile(main_payload, work_main)
        shutil.copyfile(wal_payload, str(work_main) + "-wal")
        # Consolidate into a scratch file first: the existing dest (possibly a
        # good copy from a previous pull) is only replaced once the new merge
        # actually validates — never destroyed before its replacement exists.
        merged_path = dest.parent / (dest.name + ".merged")
        merged_path.unlink(missing_ok=True)
        try:
            src = sqlite3.connect(str(work_main))
            merged = sqlite3.connect(str(merged_path))
            try:
                src.backup(merged)  # snapshot of main + wal in one atomic file
                merged.execute("PRAGMA journal_mode=DELETE")
                merged.commit()
            finally:
                src.close()
                merged.close()
        except Exception:
            log_warn("WAL consolidation failed — falling back to the plain database file")
        if _validate_sqlite_db(merged_path):
            os.replace(merged_path, dest)
        elif _validate_sqlite_db(dest):
            # The merge failed but the store already holds a good copy from a
            # previous pull — keep it rather than overwrite it with the plain
            # main file, which lost everything that lived in the -wal.
            log_warn("Consolidated PosterBoard DB failed validation — "
                     "keeping the previous extracted database")
        else:
            log_warn("Consolidated PosterBoard DB failed validation — "
                     "falling back to the plain database file")
            merged_path.unlink(missing_ok=True)
            shutil.copyfile(main_payload, dest)
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
    _require_usable_pb_snapshot(dest)

    return str(dest), structure_version


from src.restore.verification import PruneResult


def _delivery_key(domain: str, relative_path: str) -> tuple[str, str]:
    """Manifest identity of an apply target: the (domain, relativePath) pair
    ``concat_regular_file`` builds — relative paths never keep a leading slash."""
    return (domain or "", (relative_path or "").lstrip("/"))


def _keep_protective_entry(domain: str, relative_path: str, include_photos: bool = True,
                           include_keychain: bool = False,
                           exclude_afc_media_trees: bool = False,
                           include_permission_state: bool = True) -> bool:
    """Keep-set predicate shared by the plain and encrypted prune paths."""
    if is_preference_parent(domain, relative_path):
        return True
    if domain and relative_path and (_is_protective_file(domain, relative_path, include_photos, include_keychain,
                                                         exclude_afc_media_trees, include_permission_state)
                                     or domain == "SystemPreferencesDomain"):
        return True
    # the domain root directory row — without it the restore agent may skip
    # the whole domain
    if relative_path == "" and domain in ("SystemPreferencesDomain", "MessagesDomain", "KeyboardDomain"):
        return True
    if include_keychain and relative_path == "" and domain == KEYCHAIN_DOMAIN:
        return True
    return False


def _missing_payload_error(missing_payloads) -> NuggetException:
    """The abort for a manifest row whose payload is not on disk.

    A file row without a payload makes the restore agent fail with
    MBErrorDomain/205, and restoring anyway would silently drop the file —
    so the prune stops instead. The authorization state gets its own line:
    it is the scope most likely to be missing (a cache master taken before
    it was carried), and its message names the fix.
    """
    lost_permissions = [path for path in missing_payloads
                        if path and path.startswith(PERMISSION_STATE_PATH_PREFIXES)]
    detail = ""
    if lost_permissions:
        detail = (f" {len(lost_permissions)} of them are the per-app "
                  f"authorization state (e.g. {lost_permissions[:3]}): the backup "
                  "was taken before it was carried, so refresh the backup cache "
                  "(or take a fresh backup) and retry — restoring anyway would "
                  "come back with an empty permission database and every app "
                  "would ask for camera, photos and notification access again.")
    return NuggetException(
        f'The backup is missing {len(missing_payloads)} protected file payload(s) '
        f'(e.g. {missing_payloads[:5]}).{detail} '
        'No manifest rows were pruned. Do not restore this incomplete backup.')


def _payload_digest_matches(device_dir: Path, file_id: str, blob) -> bool:
    """True when the payload matches the SHA1 recorded in the manifest row.

    A drained payload (the backup filter dropped the upload) leaves a zero-byte
    placeholder behind while the manifest row keeps the digest of the real
    file. If a later keep-set keeps that row, the device rejects the whole
    restore with MBErrorDomain/205 ("Digest didn't match for some files"), so
    such rows must be dropped from the restore copy. Rows without a digest are
    accepted as-is (the device has nothing to verify them against).
    """
    from src.restore.mbfile import MBFileArchive
    try:
        archive = MBFileArchive.decode(blob)
    except Exception:
        return True  # unreadable metadata is handled elsewhere
    reference = archive.fields.get("Digest")
    if hasattr(reference, "data"):
        objects = archive.archive.get("$objects") or []
        if 0 <= reference.data < len(objects):
            expected = objects[reference.data]
        else:
            expected = None
    else:
        expected = reference
    if not isinstance(expected, (bytes, bytearray)) or not expected:
        return True
    payload = device_dir / file_id[:2] / file_id
    if not payload.is_file():
        payload = device_dir / file_id
    if not payload.is_file():
        return False
    digest = hashlib.sha1()
    try:
        with payload.open("rb") as stream:
            while chunk := stream.read(1024 * 1024):
                digest.update(chunk)
    except OSError:
        return False
    return digest.digest() == bytes(expected)


def _prune_manifest_rows(conn, present_ids: set, *, include_photos: bool,
                          include_keychain: bool, exclude_afc_media_trees: bool,
                          include_permission_state: bool = True,
                          live_paths: frozenset = frozenset(),
                          dropped: set | None = None,
                          device_dir: Path | None = None):
    """Prune an open Manifest.db down to the protective keep-set.

    Shared by the plain and the encrypted prune paths so both behave
    identically. A *file* row (flags == 1) whose payload is not on disk is
    an abort: the restore agent rejects a manifest row without a payload
    with MBErrorDomain/205, and such rows appear when a cache master was
    taken with a narrower keep-set than the one in use now (the master keeps
    the full manifest, but payloads the upload filter rejected are not
    stored). Directory rows (flags == 2) have no payload and are kept purely
    on their path — dropping them makes the restore fail with
    renameatx ENOENT.

    ``live_paths`` holds the files THIS apply delivers through the Phase 2
    sparse pass (the only channel open when the prepared backup is encrypted).
    The backup was captured before that pass, so its rows for those exact paths
    are pre-apply state: replaying them undoes the change the sparse pass just
    made (issue #98 — a daemons ``disabled.plist`` reverted while the apply
    reported success). They are always dropped, before the payload check,
    because their pre-apply payload is exactly what the prune deletes.
    ``dropped`` collects the keys found. ``device_dir`` enables the digest
    check for plaintext backups (encrypted payloads hash differently at rest,
    so that path leaves it ``None``).

    Returns ``(keep_ids, removed_rows, missing_payloads)``. Nothing is
    written when any payload is missing.
    """
    keep_ids = set()
    kept_files = []
    missing_payloads = []
    cur = conn.cursor()
    cur.execute("SELECT fileID, domain, relativePath, flags FROM Files")
    for file_id, domain, rel_path, flags in cur:
        key = _delivery_key(domain, rel_path)
        if key in live_paths:
            # Pre-apply copy of a file this apply already delivered through
            # the sparse pass — Phase 3 must not write it back.
            if dropped is not None:
                dropped.add(key)
            continue
        if not _keep_protective_entry(domain, rel_path, include_photos, include_keychain,
                                      exclude_afc_media_trees, include_permission_state):
            continue
        if flags == 1 and file_id not in present_ids:
            missing_payloads.append(rel_path)
            continue
        keep_ids.add(file_id)
        if flags == 1:
            kept_files.append((file_id, rel_path))

    if missing_payloads:
        raise _missing_payload_error(missing_payloads)

    if device_dir is not None and kept_files:
        bad_digests = []
        for file_id, rel_path in kept_files:
            row = conn.execute("SELECT file FROM Files WHERE fileID=?",
                               (file_id,)).fetchone()
            if row is None or not _payload_digest_matches(device_dir, file_id, row[0]):
                keep_ids.discard(file_id)
                bad_digests.append(rel_path)
        if bad_digests:
            log_warn(
                f"Dropped {len(bad_digests)} restore row(s) whose payload does "
                f"not match the manifest digest (e.g. {bad_digests[:5]}) — "
                "the device would reject the restore with MBErrorDomain/205")

    cur.execute("CREATE TEMP TABLE nugget_keep (fileID TEXT PRIMARY KEY)")
    cur.executemany("INSERT INTO nugget_keep (fileID) VALUES (?)",
                    ((fid,) for fid in keep_ids))
    cur.execute("DELETE FROM Files WHERE fileID NOT IN (SELECT fileID FROM nugget_keep)")
    removed_rows = max(cur.rowcount, 0)
    conn.commit()
    return keep_ids, removed_rows, missing_payloads


def clean_backup_for_restore(backup_dir: "str | Path", udid: str,
                             include_photos: bool = True,
                             include_keychain: bool = False,
                             manifest_password: str = "",
                             exclude_afc_media_trees: bool = False,
                             collect_inode: bool = False,
                             include_permission_state: bool = True,
                             live_paths=None,
                             outcome=None) -> PruneResult:
    """Prune a backup directory down to its protective payload.

    1. Deletes every non-protective row from Manifest.db in a single DELETE
       (keep-set staged in a temp table instead of per-row DELETEs).
    2. Deletes payload files not referenced by the keep-set, scanning hash
       subdirectories too (iOS may store payloads as "<aa>/<fileID>").
    3. Removes directories left empty by the pruning.

    Encrypted backups are supported when ``manifest_password`` is given:
    the manifest is decrypted, pruned with the SAME rules as the plain path
    (``_prune_manifest_rows``, including the payload check) and re-encrypted.
    Pruning an encrypted manifest through a different rule set is what used
    to leave rows without payloads behind on an encrypted backup. A cache
    master is never passed here directly — the caller prunes a disposable
    restore *view* of it (``make_restore_view``), whose metadata is
    real-copied, so the master keeps its own full-manifest encrypted state. A
    fresh live backup is pruned in place: the pruned directory IS the restore
    source.

    ``live_paths`` names the (domain, relative path) pairs this apply delivers
    through the Phase 2 sparse pass; their rows are dropped from the restore
    copy so the later protective restore cannot replay the pre-apply state over
    them (issue #98). ``outcome`` is an optional dict filled with what happened
    — ``protected`` / ``absent`` path labels and a ``reason`` string when the
    protection could not be applied (no password, unreadable manifest) — so the
    caller can report the apply as unverified.

    Returns (removed_manifest_rows, removed_payload_files).
    """
    targets = {_delivery_key(domain, path) for domain, path in (live_paths or ())}
    dropped: set = set()

    def _finish(reason: str = "") -> None:
        if outcome is None:
            return
        outcome["protected"] = sorted(f"{domain}/{path}" for domain, path in dropped)
        outcome["absent"] = sorted(f"{domain}/{path}" for domain, path in targets - dropped)
        outcome["reason"] = reason

    device_dir = Path(backup_dir) / udid
    if not device_dir.is_dir():
        # Tolerate backup_dir already pointing at the device directory.
        if (Path(backup_dir) / "Manifest.db").exists():
            device_dir = Path(backup_dir)
        else:
            raise NuggetException(
                f"Backup device directory is missing for {udid}: {device_dir}")

    manifest_db = device_dir / "Manifest.db"
    if not manifest_db.exists():
        raise NuggetException(f"Backup is missing its Manifest.db: {manifest_db}")

    include_keychain = include_keychain or _is_encrypted_backup(device_dir)
    if _is_encrypted_backup(device_dir):
        if not manifest_password:
            log_info("Backup is encrypted and no password was given — skipping local manifest pruning")
            _finish("the prepared backup is encrypted and no backup password was "
                    "available to remove its pre-apply copies")
            return PruneResult()
        # Same prune rules as the plain path below, on the decrypted manifest.
        decrypted = manifest_db.with_name(".Manifest.db.gn-prune")
        manifest_key = Mobilebackup2Service._decrypt_backup_manifest_db(
            device_dir, manifest_password, decrypted)
        try:
            inventory = _payload_inventory(device_dir)
            conn = sqlite3.connect(str(decrypted))
            try:
                keep_ids, removed_rows, _ = _prune_manifest_rows(
                    conn, inventory[3],
                    include_photos=include_photos,
                    include_keychain=include_keychain,
                    exclude_afc_media_trees=exclude_afc_media_trees,
                    include_permission_state=include_permission_state,
                    live_paths=targets,
                    dropped=dropped)
            finally:
                conn.close()
            Mobilebackup2Service._encrypt_backup_manifest_db(
                decrypted, manifest_db, manifest_key)
        finally:
            try:
                decrypted.unlink(missing_ok=True)
            except OSError:
                # Windows can keep the handle alive for a beat after the last
                # reader closed it; a leaked .sqlite3 beside the manifest is
                # harmless (it is never picked up as backup data).
                pass
            # The scratch manifest was inventoried while it still existed —
            # it is not a payload, and counting it would inflate the log.
            inventory = ([payload for payload in inventory[0]
                          if payload.name != decrypted.name],) + tuple(inventory[1:])
        removed_files = _remove_orphan_payloads(inventory, keep_ids)
        _finish()
        log_info(f"Encrypted manifest pruned with password "
                 f"(-{removed_rows} manifest rows, -{removed_files} orphan payloads); "
                 f"{len(dropped)} pre-apply tweak file(s) held out of the restore copy")
        return PruneResult(removed_rows, removed_files)

    if not _validate_sqlite_db(manifest_db):
        log_error(f"Manifest.db at {manifest_db} is not a valid SQLite database. Skipping cleanup.")
        _finish("the restore copy's manifest could not be read")
        return PruneResult()

    inventory = _payload_inventory(device_dir)
    max_inode = None
    conn = sqlite3.connect(str(manifest_db))
    try:
        keep_ids, removed_rows, _ = _prune_manifest_rows(
            conn, inventory[3],
            include_photos=include_photos,
            include_keychain=include_keychain,
            exclude_afc_media_trees=exclude_afc_media_trees,
            include_permission_state=include_permission_state,
            live_paths=targets,
            dropped=dropped,
            device_dir=device_dir)
        if collect_inode:
            # Only read blobs surviving the prune. Reading all original blobs
            # would make a mostly-drained master needlessly expensive to scan.
            from src.restore.inject import _max_inode_in_manifest
            max_inode = _max_inode_in_manifest(conn)
    finally:
        conn.close()

    removed_files = _remove_orphan_payloads(inventory, keep_ids)
    _finish()
    if dropped:
        log_info(f"Held {len(dropped)} pre-apply tweak file(s) out of the restore copy "
                 f"(e.g. {sorted(dropped)[0][0]}/{sorted(dropped)[0][1]})")
    return PruneResult(removed_rows, removed_files, max_inode)

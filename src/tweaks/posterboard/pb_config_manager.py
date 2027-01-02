"""
posterboard config manager.
It's there because posterboard keeps its wallpapers in an sqlite database and the tweak has to
read, validate, update and write that database back.
"""
import json, shutil, sqlite3, time
from os import listdir, path, remove
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Optional

from src.controllers.files_handler import get_bundle_files
from src.devicemanagement.preference_manager import PreferenceManager
from src.exceptions.nugget_exception import NuggetException
from src.utils.i18n import QCoreApplication
from src.utils.log_util import log_warn

# snapshot checks live in a Qt-free module so the restore path can use them too
from .db_validate import (
    DB_FILE_NAME, POSTERBOARD_TABLES, is_encrypted_database, list_tables,
    missing_write_tables, posterboard_db_is_snapshot_ok, snapshot_problem,
)
from .pb_config_item import PBConfigItem

_list_tables = list_tables
_validate_posterboard_db = posterboard_db_is_snapshot_ok
_is_encrypted_database = is_encrypted_database

_SCHEMA = (
    "CREATE TABLE IF NOT EXISTS poster (posterId INTEGER PRIMARY KEY AUTOINCREMENT, UUID TEXT, providerId TEXT)",
    "CREATE TABLE IF NOT EXISTS posterAttributes (posterUUID TEXT, roleId TEXT, attributeIdentifier TEXT, attributePayload BLOB)",
    "CREATE TABLE IF NOT EXISTS posterRoleMembership (posterUUID TEXT, roleId TEXT, roleSortKey INTEGER)",
)


def create_empty_posterboard_db(dest_path: str) -> str:
    # used by full reset: an empty shell so posterboard starts fresh next boot
    conn = sqlite3.connect(dest_path)
    try:
        for sql in _SCHEMA:
            conn.execute(sql)
        conn.commit()  # AUTOINCREMENT on poster creates sqlite_sequence
    finally:
        conn.close()
    if not _validate_posterboard_db(dest_path):
        raise NuggetException(
            "The empty PosterBoard database could not be created correctly. "
            "The reset was stopped before wiping the device.")
    return dest_path


class PBConfigManager:
    def __init__(self):
        self.staging = False
        self._workspaces = []
        self.saved_items: list[PBConfigItem] = []
        self.staged_items: list[PBConfigItem] = []
        self.database = None
        self.staged_database = None
        self.config_files: list[str] = []
        self.config_files_folder: Optional[str] = None
        # store structure version (61, 62, ...); learned from the fetched DB manifest path
        self.structure_version = 61

    def _workspace(self):
        from src.restore.storage import posterboard_dir
        base = Path(posterboard_dir()) / '.work'
        base.mkdir(parents=True, exist_ok=True)
        workspace = TemporaryDirectory(prefix='operation-', dir=base)
        self._workspaces.append(workspace)
        return Path(workspace.name)

    def start_staging(self):
        self.staged_items.clear()
        if self.staged_database != None and path.exists(self.staged_database):
            try:
                remove(self.staged_database)
            except Exception:
                pass
        self.staged_database = None
        self.staging = True

    def cleanup(self):
        self.staged_items.clear()
        self.staging = False
        self.staged_database = None
        retained = []
        for workspace in self._workspaces:
            if self.database and Path(self.database).parent == Path(workspace.name):
                retained.append(workspace)
            else:
                workspace.cleanup()
        self._workspaces = retained

    def add_config(self, uuid: str, ext: str):
        self.staged_items.append(PBConfigItem(uuid, ext, set_selected=True))

    def cache_config_files(self):
        if len(self.config_files) == 0:
            self.config_files_folder = get_bundle_files("files/posterboard/configconversion")
            for item in listdir(self.config_files_folder):
                self.config_files.append(path.basename(item))

    def file_needs_updated(self, filename: str) -> bool:
        if not filename.endswith(".plist"):
            return False
        self.cache_config_files()
        return filename in self.config_files

    def save_staged_ids(self, udid: str):
        if self.staging:
            PreferenceManager.save_pbconfig_ids(self.staged_items, udid)
            self.saved_items = list(self.staged_items)
            self.cleanup()

    def update_for_saved_database(self, udid: str) -> bool:
        db_data = PreferenceManager.get_pbconfig_path(udid)
        if db_data is None:
            self.database = self.staged_database = None
            return False
        if not _validate_posterboard_db(db_data):
            log_warn(f"Saved PosterBoard database for {udid} is corrupted or invalid, removing it")
            PreferenceManager.remove_pbconfig_data(udid)
            PreferenceManager.remove_pbconfig_ids(udid)
            self.database = self.staged_database = None
            return False
        self.database = db_data
        # a broken saved-id list must never take the database down with it
        try:
            self.saved_items = PreferenceManager.get_pbconfig_ids(udid)
        except Exception:
            log_warn(f"Saved PosterBoard ids for {udid} could not be read")
            self.saved_items = []
        return True

    def update_database_file(self, new_db: str, udid: str,
                             structure_version: Optional[int] = None) -> bool:
        if structure_version and structure_version > 0:
            self.structure_version = structure_version
        dbpath = str(self._workspace() / DB_FILE_NAME)
        if _is_encrypted_database(new_db):
            raise NuggetException(
                "The PosterBoard database from the backup appears to be encrypted. "
                "Please disable backup encryption on your device (Settings > General > "
                "Transfer or Reset iPhone > Erase All Content and Settings is NOT needed; "
                "just uncheck 'Encrypt local backup' in Finder/iTunes and create a new backup) "
                "and try again.")
        if not (_validate_posterboard_db(new_db) or _validate_posterboard_db(new_db, strict=False)):
            problem = snapshot_problem(new_db) or snapshot_problem(new_db, strict=False)
            log_warn(f"PosterBoard DB rejected; sqlite_master contains: {_list_tables(new_db)}; reason: {problem}")
            raise NuggetException(
                QCoreApplication.translate("Nugget", "This PosterBoard database is not a usable copy of the one on your device."),
                detailed_text=(
                    f"{QCoreApplication.translate('Nugget', 'Reason:')} {problem}\n\n"
                    + QCoreApplication.translate(
                        "Nugget",
                        "PosterBoard keeps its database open while writing and iOS "
                        "leaves its write-ahead log out of the backup, so a copy "
                        "taken at the wrong moment comes out inconsistent. Use "
                        "\"Get Database from Device\" again — it re-pulls the file "
                        "until it lands between two writes. Picking the same file "
                        "again cannot help, and the backup location has no "
                        "bearing on it.")))
        shutil.copyfile(new_db, dbpath)
        if not _validate_posterboard_db(dbpath):
            raise NuggetException(
                "Failed to create a valid copy of the PosterBoard database. "
                "The backup file may be corrupted. Please create a fresh backup and try again.")
        with sqlite3.connect(dbpath) as db_connection:
            present = {row[0] for row in db_connection.execute("SELECT UUID FROM poster")}
        db_connection.close()
        self.saved_items = [item for item in self.saved_items if item.uuid not in present]
        self.database = dbpath
        if udid is not None:
            PreferenceManager.save_pbconfig_file(dbpath, udid)
            PreferenceManager.save_pbconfig_ids(self.saved_items, udid)
        return True

    def update_sqlite(self) -> str:
        if self.database is None:
            raise NuggetException("PosterBoard database file not selected!")
        problem = snapshot_problem(self.database, strict=False)
        if problem:
            raise NuggetException(
                "The PosterBoard database is corrupted or invalid "
                f"({problem}). "
                "This can happen if the backup was interrupted or the database was modified externally. "
                "Please fetch a fresh database from your device and try again.")
        self.staged_database = str(self._workspace() / f'STAGED-{DB_FILE_NAME}')
        shutil.copyfile(self.database, self.staged_database)
        missing = missing_write_tables(self.staged_database)
        if missing:
            # heal a saved db that only carries some of the tables we write
            log_warn(f"Saved PosterBoard database lacks {missing}; healing the staged copy")
            conn = sqlite3.connect(self.staged_database)
            try:
                for sql in _SCHEMA:
                    conn.execute(sql)
                conn.commit()
            finally:
                conn.close()
        if not _validate_posterboard_db(self.staged_database):
            raise NuggetException(
                "The PosterBoard database is corrupted or invalid "
                "even after repairing its missing tables. "
                "Please fetch a fresh database from your device and try again.")
        conn = sqlite3.connect(self.staged_database, timeout=10)
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT MAX(posterId) FROM poster")
            row = cursor.fetchone()
            max_poster_id = int(row[0]) if row and row[0] is not None else 0
            seq = max_poster_id
            # posterId starts above the real max: the old "seq + 1" scheme collides
            cursor.execute("SELECT roleSortKey FROM posterRoleMembership WHERE roleId = ?",
                           ("PRPosterRoleLockScreen",))
            try:
                curr_role_sort_key = max((key[0] for key in cursor.fetchall()), default=seq)
            except Exception:
                curr_role_sort_key = seq
            # delete the whole role selection; sqlite never coerces BLOB/TEXT "1" to 1
            cursor.execute("DELETE FROM posterAttributes WHERE roleId = ? AND attributeIdentifier = ?",
                           ("PRPosterRoleLockScreen", "SELECTED"))
            self.staged_items = self.saved_items + self.staged_items
            for wallpaper in self.staged_items:
                wallpaper_payload = json.dumps({
                    "creationDate": time.time(),
                    "extensionAvailable": True,
                    "attributeType": "PRPosterRoleAttributeTypeUsageMetadata",
                    "lastActivatedDate": time.time() + 0.0001,
                    "lastSelectedDate": time.time() + 0.00001,
                }, separators=(",", ":"))
                # re-applying a wallpaper updates in place; attributes have a UNIQUE constraint
                cursor.execute("SELECT posterId FROM poster WHERE UUID = ?", (wallpaper.uuid,))
                existing_poster = cursor.fetchone()
                if existing_poster is not None:
                    wallpaper.posterId = existing_poster[0]
                    cursor.execute("UPDATE poster SET providerId = ? WHERE posterId = ?",
                                   (wallpaper.extension, wallpaper.posterId))
                else:
                    seq += 1
                    wallpaper.posterId = seq
                    cursor.execute("INSERT INTO poster (posterId, UUID, providerId) VALUES (?, ?, ?)",
                                   (wallpaper.posterId, wallpaper.uuid, wallpaper.extension))
                cursor.execute(
                    "UPDATE posterAttributes SET attributePayload = ? "
                    "WHERE posterUUID = ? AND roleId = ? AND attributeIdentifier = ?",
                    (wallpaper_payload, wallpaper.uuid, "PRPosterRoleLockScreen",
                     "PRPosterRoleAttributeTypeUsageMetadata"))
                if cursor.rowcount == 0:
                    cursor.execute(
                        "INSERT INTO posterAttributes (posterUUID, roleId, attributeIdentifier, attributePayload) "
                        "VALUES (?, ?, ?, ?)",
                        (wallpaper.uuid, "PRPosterRoleLockScreen",
                         "PRPosterRoleAttributeTypeUsageMetadata", wallpaper_payload))
                if wallpaper.set_selected:
                    cursor.execute(
                        "DELETE FROM posterAttributes WHERE posterUUID = ? AND roleId = ? AND attributeIdentifier = ?",
                        (wallpaper.uuid, "PRPosterRoleLockScreen", "SELECTED"))
                    cursor.execute(
                        "INSERT INTO posterAttributes (posterUUID, roleId, attributeIdentifier, attributePayload) "
                        "VALUES (?, ?, ?, ?)",
                        (wallpaper.uuid, "PRPosterRoleLockScreen", "SELECTED", 1))
                cursor.execute("UPDATE posterRoleMembership SET roleSortKey = ? "
                               "WHERE posterUUID = ? AND roleId = ?",
                               (curr_role_sort_key + 1, wallpaper.uuid, "PRPosterRoleLockScreen"))
                if cursor.rowcount == 0:
                    cursor.execute(
                        "INSERT INTO posterRoleMembership (posterUUID, roleId, roleSortKey) VALUES (?, ?, ?)",
                        (wallpaper.uuid, "PRPosterRoleLockScreen", curr_role_sort_key + 1))
                curr_role_sort_key += 1
            cursor.execute("UPDATE sqlite_sequence SET seq = ? WHERE name = ?", (seq, "poster"))
            if cursor.rowcount == 0:
                cursor.execute("INSERT INTO sqlite_sequence (name, seq) VALUES (?, ?)", ("poster", seq))
            conn.commit()
        finally:
            conn.close()
        return self.staged_database

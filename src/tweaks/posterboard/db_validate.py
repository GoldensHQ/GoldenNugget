"""
posterboard db validation.
It's there because posterboard keeps a live WAL database and mobilebackup2 can catch it torn;
this is the Qt-free gate the restore path uses before accepting a pulled file.
"""
import os, sqlite3
from collections import OrderedDict
from os import path
from threading import RLock
from typing import Optional

from src.exceptions.nugget_exception import NuggetException

DB_FILE_NAME = "PBFPosterExtensionDataStoreSQLiteDatabase.sqlite3"
# the pre-db5 schema; db5+ adds tables on top, which is why the check is a subset
POSTERBOARD_TABLES = ("poster", "posterAttributes", "posterRoleMembership", "sqlite_sequence")


class IncompletePosterBoardSnapshot(NuggetException):
    pass


def list_tables(db_path) -> list[str]:
    try:
        conn = sqlite3.connect(str(db_path))
        try:
            return [r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        finally:
            conn.close()
    except sqlite3.DatabaseError:
        return []


def is_encrypted_database(db_path) -> bool:
    if not path.exists(db_path) or path.getsize(db_path) < 100:
        return False
    try:
        conn = sqlite3.connect(str(db_path))
        conn.execute("SELECT 1 FROM sqlite_master LIMIT 1")
        conn.close()
        return False
    except sqlite3.DatabaseError as e:
        err_msg = str(e).lower()
        return "encrypted" in err_msg or "not a database" in err_msg or "file is not a database" in err_msg
    except Exception:
        return False


def _snapshot_problem_uncached(db_path, strict: bool = True) -> Optional[str]:
    if not path.exists(db_path) or path.getsize(db_path) < 100:
        size = 0 if not path.exists(db_path) else path.getsize(db_path)
        return f"missing or too small ({size} bytes)"
    try:
        conn = sqlite3.connect(str(db_path))
    except sqlite3.DatabaseError as e:
        return f"cannot be opened as SQLite ({e})"
    try:
        try:
            conn.execute("SELECT 1 FROM sqlite_master LIMIT 1")
        except sqlite3.DatabaseError as e:
            return f"not a readable SQLite database ({e})"
        cursor = conn.cursor()
        if strict:
            for tab in POSTERBOARD_TABLES:
                cursor.execute(f"PRAGMA table_info({tab})")
                if cursor.fetchone() is None:
                    return f"missing table '{tab}' (tables present: {list_tables(db_path)})"
        else:
            tables = [t.lower() for t in list_tables(db_path)]
            if not any("poster" in t for t in tables):
                return f"no poster-ish tables (present: {tables})"
        # integrity check is what catches a copy that raced a checkpoint
        try:
            rows = cursor.execute("PRAGMA integrity_check").fetchall()
        except sqlite3.DatabaseError as e:
            return f"integrity check failed to run ({e})"
        if not rows or rows[0][0] != "ok":
            report = "; ".join(str(r[0]).replace("\n", " ").strip() for r in rows[:3])
            return f"integrity check: {report}"
        return None
    except Exception as e:
        return f"unusable ({type(e).__name__}: {e})"
    finally:
        try:
            conn.close()
        except sqlite3.Error:
            pass


_validated_snapshots = OrderedDict()
_validation_lock = RLock()


def _snapshot_signature(db_path):
    parts = []
    for suffix in ("", "-wal", "-shm"):
        try:
            st = os.stat(str(db_path) + suffix)
            parts.append((st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns))
        except FileNotFoundError:
            parts.append(None)
    return tuple(parts)


def snapshot_problem(db_path, strict: bool = True) -> Optional[str]:
    # only successful checks of an unchanged file set are cached
    try:
        before = _snapshot_signature(db_path)
        key = (os.path.abspath(db_path), strict, before)
        with _validation_lock:
            if key in _validated_snapshots:
                _validated_snapshots.move_to_end(key)
                return None
        problem = _snapshot_problem_uncached(db_path, strict)
        if problem is None and before == _snapshot_signature(db_path):
            with _validation_lock:
                _validated_snapshots[key] = True
                while len(_validated_snapshots) > 32:
                    _validated_snapshots.popitem(last=False)
        return problem
    except OSError:
        return _snapshot_problem_uncached(db_path, strict)


def posterboard_db_is_snapshot_ok(db_path, strict: bool = True) -> bool:
    return snapshot_problem(db_path, strict=strict) is None


def missing_write_tables(db_path) -> Optional[str]:
    # update_sqlite only writes these three; sqlite_sequence is not required
    tables = {t.lower() for t in list_tables(db_path)}
    missing = [t for t in ("poster", "posterAttributes", "posterRoleMembership") if t not in tables]
    return ", ".join(missing) if missing else None


def require_usable_snapshot(db_path, strict: bool = True) -> None:
    problem = snapshot_problem(db_path, strict=strict)
    if problem is not None:
        raise IncompletePosterBoardSnapshot(
            "The PosterBoard database copied off the device is incomplete "
            f"({problem}).",
            detailed_text=(
                "PosterBoard keeps its database open while writing, and iOS does "
                "not include its write-ahead log in the backup, so a copy taken "
                "at the wrong moment comes out inconsistent. Fetching the "
                "database again usually lands between two writes."))

"""
AFC-backed parallel media backup/restore channel.

On iOS 27 the three-phase restore wipes the device (security recovery), so
photos/videos must survive on this computer between Phase 2 and Phase 3. They
are normally carried inside the protective mobilebackup2 backup, which is
slow (the whole Media tree uploads through DeviceLink). When
``use_afc_media`` is on, the *bulk* photo trees (``DCIM``,
``PhotoStreamsData`` — the actual photo/video files) are instead pulled over
plain ``com.apple.afc`` in *parallel* with the mobilebackup2 backup of
everything else, and pushed back over the same channel during Phase 5
(after the restore's own reboot and reconnect, on the freshly-booted device).

The scope is deliberately narrow: only the top-level Media trees in
``AFC_MEDIA_TREES`` go over AFC. ``PhotoData`` — the photo library database
(CPLAssets) plus its protected metadata (``PhotoData/UBF`` is NOT listable
over the media AFC service; it fails with AFC error 10 / PERM_DENIED on
iOS 27) — stays inside the mobilebackup2 backup, which reads it natively.
The mobilebackup2 upload filter and the manifest prune both exclude the same
``AFC_MEDIA_TREES`` so the split stays coherent end-to-end (no wasted
uploads, no manifest rows pointing at payloads that were never written).

Design rules:
- Progress is reported as strings only (never numbers): the mobilebackup2
  numbers drive the progress bar, and a concurrent numeric feed would corrupt
  it.
- Pull-side failures are fatal by default: the media dir is the ONLY copy of
  the user's photos after Phase 2 wipes the device, so a silent drop is data
  loss. Callers that need best-effort pass ``on_error="warn"``.
- Symlinks are skipped (never copied as files): following them could escape
  the Media tree and would duplicate content.
"""

# PEP 810: defer operation-only dependencies (Python 3.15+).
__lazy_modules__ = (
    "simpleidevice.services.afc",
)

import asyncio
import os
import posixpath
import sys
import tempfile
import time
from contextlib import AsyncExitStack, asynccontextmanager

from simpleidevice.errors import (
    SID_E_CONNECTION,
    SID_E_IO,
    SID_E_PERMISSION_DENIED,
    SID_E_TIMEOUT,
    SID_E_UNKNOWN,
)
from simpleidevice.services.afc import MAXIMUM_READ_SIZE, async_afc_service

from src.controllers.archive_safety import safe_member
from src.devicemanagement.progress_status import OperationStatus
from src.devicemanagement.session import lockdown_session
from src.exceptions.device_errors import (
    is_connection_error,
    is_device_lock_required_error,
)
from src.exceptions.nugget_exception import NuggetException
from src.utils.async_disk import disk_call as _disk_io
from src.utils.log_util import log_info, log_warn

from .afc_transport import BackupTransferResult, MediaEntry, service_concurrency
from .media_store import (
    AFC_MEDIA_TREES,
    _local_media_path,
    afc_media_dir_for,
    describe_media_store,
    media_inventory,
    media_store_belongs_to,
    recovery_media_dir,
)


def _is_afc_link(stat: dict) -> bool:
    return bool(stat) and stat.get("st_ifmt") == "S_IFLNK"


# ---- media store verification -------------------------------------------
#
# A media store is only trustworthy when a pull ran to completion. That fact is
# recorded in a marker file next to the tree; anything that would exclude the
# media trees from the backup (and therefore delete the only copy of the user's
# photos) has to require this marker.


def _progress_str(action: str, done_files: int, total_files: int,
                  done_bytes: int, total_bytes: int) -> str:
    if total_bytes > 0:
        pct = 100.0 * done_bytes / total_bytes
        mb = done_bytes / (1024 * 1024)
        return (f"{action}... {pct:.0f}% ({done_files}/{total_files} files, "
                f"{mb:.1f} MB)")
    return f"{action}... {done_files}/{total_files} files"


@asynccontextmanager
async def _afc_file_handle(afc, path: str, mode: str = "r"):
    """Close handles on cancellation without replacing a transfer failure."""
    handle = await afc.fopen(path, mode)
    try:
        yield handle
    except BaseException:
        try:
            await afc.fclose(handle)
        except Exception as error:
            log_warn(f"AFC media: could not close {path}: {error}")
        raise
    else:
        # A failed close after a successful write is itself a transfer failure.
        await afc.fclose(handle)


@asynccontextmanager
async def _media_service(client):
    """Clean up even a partially opened AFC service; preserve body failures.

    ``async_afc_service`` (not ``AfcService``) because every call here is
    awaited: a raw native ``Device`` would otherwise dispatch to the
    synchronous class, whose ``__aenter__`` does not exist.
    """
    afc = async_afc_service(client)
    try:
        service = await afc.__aenter__()
        yield service
    finally:
        try:
            await afc.__aexit__(*sys.exc_info())
        except Exception as error:
            log_warn(f"AFC media: could not close service: {error}")


#: A native AFC call that never returns leaves its worker thread stuck in C,
#: where asyncio cannot cancel it. Such a generation is abandoned (never
#: closed under the still-running call, which would be a use-after-free) and
#: the retry runs on a fresh session. Keep the context managers alive so a
#: garbage-collected async generator cannot close the leaked handle either.
_ABANDONED_MEDIA_SERVICES: list = []


class _MediaServicePool:
    """Shared AFC service that can be replaced after a transient failure.

    Workers running in parallel share one service generation. When a transfer
    hits a transient error, :meth:`refresh` swaps in a fresh generation and
    retires the old one. A retired generation is closed only once every worker
    still holding it has released it, so an in-flight native AFC call never
    runs against a freed handle.
    """

    class _Generation:
        __slots__ = ("cm", "service", "users", "retired", "closed", "abandoned")

        def __init__(self, cm, service):
            self.cm = cm
            self.service = service
            self.users = 0
            self.retired = False
            self.closed = False
            self.abandoned = False

    def __init__(self, device):
        self._device = device
        self._lock = asyncio.Lock()
        self._current = None
        self._generations: list = []

    @asynccontextmanager
    async def lease(self):
        async with self._lock:
            if self._current is None:
                cm = _media_service(self._device)
                service = await cm.__aenter__()
                self._current = self._Generation(cm, service)
                self._generations.append(self._current)
            generation = self._current
            generation.users += 1
        try:
            yield generation.service
        finally:
            async with self._lock:
                generation.users -= 1
                should_close = (generation.retired and not generation.abandoned
                                and generation.users == 0
                                and not generation.closed)
                if should_close:
                    generation.closed = True
                    if generation in self._generations:
                        self._generations.remove(generation)
            if should_close:
                await self._close(generation)

    def _find_generation(self, target_service):
        for gen in self._generations:
            if gen.service is target_service:
                return gen
        if self._current is not None and self._current.service is target_service:
            return self._current
        return None

    async def retire(self, broken_service) -> None:
        """Retire a broken generation without immediately reopening one."""
        close_gen = None
        async with self._lock:
            gen = self._find_generation(broken_service)
            if gen is None:
                return
            gen.retired = True
            if self._current is gen:
                self._current = None
            if not gen.abandoned and gen.users == 0 and not gen.closed:
                gen.closed = True
                if gen in self._generations:
                    self._generations.remove(gen)
                close_gen = gen
        if close_gen is not None:
            await self._close(close_gen)

    async def refresh(self, broken_service) -> None:
        close_old = False
        old = None
        async with self._lock:
            if self._current is None or self._current.service is not broken_service:
                # Another worker already opened a fresh generation.
                return
            old = self._current
            old.retired = True
            self._current = None
            close_old = not old.abandoned and old.users == 0 and not old.closed
            if close_old:
                old.closed = True
                if old in self._generations:
                    self._generations.remove(old)
            try:
                cm = _media_service(self._device)
                service = await cm.__aenter__()
            except BaseException:
                if close_old:
                    await self._close(old)
                raise
            self._current = self._Generation(cm, service)
            self._generations.append(self._current)
        if close_old:
            await self._close(old)

    async def abandon(self, stuck_service) -> None:
        """Retire a generation whose native call is still blocked, without freeing it."""
        async with self._lock:
            gen = self._find_generation(stuck_service)
            if gen is None:
                return
            gen.retired = True
            gen.abandoned = True
            if gen in self._generations:
                self._generations.remove(gen)
            _ABANDONED_MEDIA_SERVICES.append(gen.cm)
            if self._current is gen:
                self._current = None

    async def aclose(self) -> None:
        async with self._lock:
            generations = [gen for gen in self._generations if not gen.closed]
            for gen in generations:
                gen.closed = True
                gen.retired = True
            self._generations.clear()
            self._current = None
        for gen in generations:
            await self._close(gen)

    @staticmethod
    async def _close(generation) -> None:
        try:
            await generation.cm.__aexit__(None, None, None)
        except Exception as error:
            log_warn(f"AFC media: could not close service: {error}")


def _afc_mtime(stat: dict) -> str | None:
    value = stat.get("st_mtime")
    return str(value) if value is not None else None


@asynccontextmanager
async def _local_file(factory, *args, temporary=False, **kwargs):
    opening = asyncio.create_task(asyncio.to_thread(factory, *args, **kwargs))
    try:
        stream = await asyncio.shield(opening)
    except BaseException:
        await asyncio.gather(opening, return_exceptions=True)
        if not opening.cancelled() and opening.exception() is None:
            stream = opening.result()
            try:
                await _disk_io(stream.close)
            except Exception as error:
                log_warn(f"AFC media: could not close cancelled local open: {error}")
            if temporary:
                try:
                    await _disk_io(os.remove, stream.name)
                except OSError as error:
                    log_warn(f"AFC media: could not remove cancelled local open: {error}")
        raise
    failed = False
    try:
        yield stream
    except BaseException:
        failed = True
        raise
    finally:
        try:
            await _disk_io(stream.close)
        except Exception as error:
            if not failed:
                raise
            log_warn(f"AFC media: could not close local file: {error}")


def _afc_concurrency(service):
    return service_concurrency(service)


async def _run_workers(items, callback, count):
    iterator = iter(items)
    async def worker():
        for item in iterator:
            await callback(item)
    tasks = [asyncio.create_task(worker()) for _ in range(min(count, len(items)))]
    try:
        await asyncio.gather(*tasks)
    except BaseException:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        raise


def _native_afc_handle(afc, method_name: str):
    """Return the underlying native AFC service if it exposes ``method_name``."""
    raw = getattr(afc, "_afc", None)
    if hasattr(afc, "_require") and callable(getattr(raw, method_name, None)):
        return afc._require()
    return None


async def _pull_one(afc, src: str, dst: str, stat, *,
                    on_temp_path=None, on_bytes=None) -> int:
    """Stream an exact, stable file through a unique temporary file + rename."""
    size = int(stat["st_size"])
    if size < 0:
        raise NuggetException(f"AFC media: invalid size for {src}: {size}")
    tmp = None
    try:
        native = _native_afc_handle(afc, "read_to_file")
        if native is not None:
            holder = await _disk_io(
                tempfile.NamedTemporaryFile,
                dir=os.path.dirname(dst), prefix=".afc-", suffix=".part",
                delete=False)
            tmp = holder.name
            # Close before calling into C so Windows fopen(tmp, "wb") never hits
            # a sharing violation against our own open handle.
            await _disk_io(holder.close)
            if on_temp_path is not None:
                on_temp_path(tmp)
            remote_src = src if src.startswith("/") else "/" + src
            await asyncio.to_thread(native.read_to_file, remote_src, tmp)
            written = await _disk_io(os.path.getsize, tmp)
            if written != size:
                raise NuggetException(
                    f"AFC media: incomplete read on {src} — "
                    f"got {written} of {size} bytes")
        else:
            async with _local_file(tempfile.NamedTemporaryFile, temporary=True,
                    dir=os.path.dirname(dst), prefix=".afc-", suffix=".part",
                    delete=False) as output:
                tmp = output.name
                if on_temp_path is not None:
                    on_temp_path(tmp)
                async with _afc_file_handle(afc, src) as handle:
                    written = 0
                    while written < size:
                        to_read = min(MAXIMUM_READ_SIZE, size - written)
                        chunk = await afc.fread(handle, to_read)
                        if not chunk or len(chunk) > to_read:
                            raise NuggetException(
                                f"AFC media: incomplete read on {src} — "
                                f"got {written} of {size} bytes")
                        await _disk_io(output.write, chunk)
                        written += len(chunk)
                        if on_bytes is not None:
                            on_bytes(written)
        current = await afc.stat(src)
        if (current.get("st_ifmt") != "S_IFREG" or int(current["st_size"]) != size
                or _afc_mtime(current) != _afc_mtime(stat)):
            raise NuggetException(f"AFC media: {src} changed during backup; retry the backup")
        await _disk_io(os.replace, tmp, dst)
        return written
    finally:
        if on_temp_path is not None:
            on_temp_path(None)
        if tmp is not None:
            try:
                await _disk_io(os.remove, tmp)
            except FileNotFoundError:
                pass
            except OSError as error:
                log_warn(f"AFC media: could not remove temporary file {tmp}: {error}")


async def _afc_meta_call(pool, op, description: str, *, timeout: float | None = None):
    """Run a pooled AFC metadata operation with timeout, abandon, and retry."""
    effective_timeout = _AFC_META_TIMEOUT if timeout is None else timeout
    last_error: BaseException | None = None
    for attempt in range(1, _AFC_PULL_ATTEMPTS + 1):
        service = None
        stalled = False
        try:
            async with pool.lease() as service:
                try:
                    return await asyncio.wait_for(op(service), effective_timeout)
                except TimeoutError as error:
                    if getattr(error, "code", None) is not None:
                        raise
                    stalled = True
                    await pool.abandon(service)
                    raise _PullStalled(
                        f"{description} stalled for {effective_timeout:.0f}s"
                    ) from error
        except Exception as e:
            last_error = e
            retryable = stalled or _transient_afc_error(e)
            if attempt >= _AFC_PULL_ATTEMPTS or not retryable:
                raise
            if stalled:
                log_warn(
                    f"AFC media: {e} — abandoning stalled AFC session and "
                    f"retrying ({attempt}/{_AFC_PULL_ATTEMPTS - 1})"
                )
            else:
                log_warn(
                    f"AFC media: {description}: {e} — retrying on a fresh AFC "
                    f"session ({attempt}/{_AFC_PULL_ATTEMPTS - 1})"
                )
                if service is not None:
                    try:
                        await pool.retire(service)
                    except Exception as retire_error:
                        log_warn(
                            f"AFC media: could not close AFC session for "
                            f"{description}: {retire_error}"
                        )
            await asyncio.sleep(min(2 ** (attempt - 1), 5))
    if last_error is not None:
        raise last_error


async def _pull_with_stall_guard(
    pool,
    service,
    src: str,
    dst: str,
    stat: dict,
    *,
    max_timeout: float,
    stall_timeout: float,
    poll_interval: float,
    on_temp_path=None,
    on_live_bytes=None,
) -> int:
    """Run ``_pull_one`` while abandoning the session if written bytes stop growing."""
    started = time.monotonic()
    last_growth = started
    last_bytes = 0
    current_tmp: list[str | None] = [None]
    reported_bytes = [0]

    def _track_tmp(path: str | None) -> None:
        current_tmp[0] = path
        if on_temp_path is not None:
            on_temp_path(path)

    def _track_bytes(count: int) -> None:
        if count > reported_bytes[0]:
            reported_bytes[0] = count

    pull_task = asyncio.create_task(
        _pull_one(
            service, src, dst, stat,
            on_temp_path=_track_tmp,
            on_bytes=_track_bytes,
        )
    )
    step = max(0.02, min(poll_interval, stall_timeout / 3.0, max_timeout))
    try:
        while True:
            done, _ = await asyncio.wait({pull_task}, timeout=step)
            if pull_task in done:
                return pull_task.result()
            live = reported_bytes[0]
            tmp_path = current_tmp[0]
            if tmp_path:
                try:
                    live = max(live, os.path.getsize(tmp_path))
                except OSError:
                    pass
            now = time.monotonic()
            if live > last_bytes:
                last_bytes = live
                last_growth = now
                if on_live_bytes is not None:
                    on_live_bytes(live)
            elif now - last_growth >= stall_timeout:
                pull_task.cancel()
                await pool.abandon(service)
                await asyncio.wait({pull_task}, timeout=2.0)
                raise _PullStalled(
                    f"transfer stalled with no progress for {stall_timeout:.0f}s"
                )
            if now - started >= max_timeout:
                pull_task.cancel()
                await pool.abandon(service)
                await asyncio.wait({pull_task}, timeout=2.0)
                raise _PullStalled(f"transfer exceeded {max_timeout:.0f}s ceiling")
    except asyncio.CancelledError:
        pull_task.cancel()
        await asyncio.wait({pull_task}, timeout=2.0)
        raise


async def _list_afc_tree(afc, dirpath: str, entries: list,
                         on_error: str, failed: list[str], *,
                         pool=None, meta_timeout: float | None = None,
                         concurrency: int | None = None,
                         on_scan=None) -> None:
    """Recursively collect the regular files under ``dirpath`` into ``entries``.

    Mirrors the on-device layout: each item is (src, rel, stat) where ``rel``
    is the path relative to the AFC root (``DCIM/100APPLE/IMG_0001.JPG``).
    A warned enumeration failure still makes the store incomplete: unknown
    directory contents cannot be excluded safely from the native backup.
    """
    try:
        if pool is not None:
            children = await _afc_meta_call(
                pool,
                lambda client: client.listdir(dirpath),
                f"list {dirpath or '/'}",
                timeout=meta_timeout,
            )
        else:
            children = await afc.listdir(dirpath)
    except Exception as e:
        msg = f"AFC media: cannot list {dirpath or '/'}: {e}"
        if on_error == "warn":
            log_warn(msg + " — skipping this directory")
            failed.append(dirpath)
            return
        raise NuggetException(msg) from e
    names = [name for name in sorted(children) if name not in (".", "..")]
    stats = {}

    async def inspect(name):
        if not safe_member(name) or '/' in name:
            raise NuggetException(f"AFC media: unsafe directory entry {name!r}")
        full_path = posixpath.join(dirpath, name)
        try:
            if pool is not None:
                stats[name] = await _afc_meta_call(
                    pool,
                    lambda client, p=full_path: client.stat(p),
                    f"stat {full_path}",
                    timeout=meta_timeout,
                )
            else:
                stats[name] = await afc.stat(full_path)
        except Exception as error:
            stats[name] = error

    worker_count = (
        concurrency if concurrency is not None
        else (_afc_concurrency(afc) if afc is not None else 1)
    )
    await _run_workers(names, inspect, worker_count)
    for name in names:
        src = posixpath.join(dirpath, name)
        rel = src.lstrip("/")
        try:
            st = stats[name]
            if isinstance(st, Exception):
                raise st
            if _is_afc_link(st):
                log_info(f"AFC media: skipping symlink {src}")
                continue
            if st.get("st_ifmt") == "S_IFDIR":
                await _list_afc_tree(
                    afc, src, entries, on_error, failed,
                    pool=pool, meta_timeout=meta_timeout,
                    concurrency=concurrency, on_scan=on_scan,
                )
            elif st.get("st_ifmt") == "S_IFREG":
                if int(st["st_size"]) < 0:
                    raise ValueError("negative file size")
                entries.append(MediaEntry(rel, int(st["st_size"]), _afc_mtime(st)))
                if on_scan is not None:
                    on_scan(len(entries))
            else:
                raise ValueError(f"unsupported file type: {st.get('st_ifmt')}")
        except Exception as e:
            msg = f"AFC media: could not stat {src}: {e}"
            if on_error != "warn":
                raise NuggetException(msg) from e
            log_warn(msg + " — skipping this entry")
            failed.append(src)


async def backup_media_via_afc(lockdown_client, media_root: str,
                               progress_callback=None,
                               on_error: str = "raise",
                               diff: bool = False,
                               on_progress=None) -> dict:
    """Pull the bulk photo trees over AFC into ``media_root``.

    Walks only the top-level Media trees named by ``AFC_MEDIA_TREES`` (DCIM,
    PhotoStreamsData) under the AFC root and mirrors every regular file into
    ``media_root`` preserving the on-device layout. Returns a tally dict
    ``{"files": int, "bytes": int, "skipped": int}``.

    With ``diff=True`` a local file whose size matches the device's copy is
    left untouched — that is the cache refresh path, where ``media_root`` is
    the persistent per-device media store from a previous run (the first pull
    is still a full one).
    Extra local files (deleted on the device) are never removed: the media
    dir is the ONLY copy of the user's photos after a wipe, so deleting
    anything here would be data loss.
    """
    root = os.path.abspath(media_root)
    os.makedirs(root, exist_ok=True)

    def _log(value):
        if progress_callback is not None and not isinstance(value, (int, float)):
            progress_callback(value)

    if os.path.isdir(root) and os.listdir(root):
        log_info(f"AFC media pull: {root} already populated — "
                 f"{'diff refresh (pull only new/changed)' if diff else 'full refresh'}")
    return await _backup_media_tree(afc_lockdown_client=lockdown_client, root=root,
                                    diff=diff, on_error=on_error,
                                    progress_callback=_log,
                                    on_progress=on_progress)


async def _backup_media_tree(afc_lockdown_client, root: str, diff: bool,
                             on_error: str, progress_callback,
                             on_progress=None) -> BackupTransferResult:
    tally = {"files": 0, "bytes": 0, "skipped": 0}
    from simpleidevice.device import Device as _NativeDevice
    serial = (getattr(afc_lockdown_client, "identifier", None)
              or getattr(afc_lockdown_client, "udid", None)
              or getattr(afc_lockdown_client, "serial", None))
    # The caller may hand us a DEDICATED lockdown session (its native device):
    # the media pull then rides that second channel instead of opening an
    # implicit one, so it never shares the mobilebackup2 connection that runs
    # concurrently. Only a device we create here is ours to close.
    afc_device = getattr(afc_lockdown_client, "native_device", None)
    owns_device = afc_device is None
    if afc_device is None:
        afc_device = _NativeDevice(serial=serial)
    pool = _MediaServicePool(afc_device)
    try:
        entries: list = []
        failed: list[str] = []
        concurrency = 1
        scan_last_log = [time.monotonic()]
        scan_last_count = [0]

        def _on_scan(count: int) -> None:
            now = time.monotonic()
            if (count - scan_last_count[0] >= _AFC_SCAN_PROGRESS_STEP
                    or now - scan_last_log[0] >= _AFC_SCAN_LOG_INTERVAL):
                scan_last_count[0] = count
                scan_last_log[0] = now
                msg = f"Scanning photos/videos over AFC... ({count} files found)"
                log_info(f"AFC media scan: {count} files found")
                progress_callback(msg)

        async def _read_root(client):
            nonlocal concurrency
            concurrency = _afc_concurrency(client)
            return await client.listdir("/")

        root_children = await _afc_meta_call(pool, _read_root, "list /")
        for name in sorted(root_children):
            if name in (".", ".."):
                continue
            if name not in AFC_MEDIA_TREES:
                log_info(f"AFC media: leaving {name} to the mobilebackup2 "
                         "backup (out of AFC scope)")
                continue
            st = await _afc_meta_call(
                pool,
                lambda client, p=f"/{name}": client.stat(p),
                f"stat /{name}",
            )
            if _is_afc_link(st):
                log_info(f"AFC media: skipping symlink /{name}")
                continue
            if st.get("st_ifmt") != "S_IFDIR":
                raise NuggetException(f"AFC media: /{name} is not a directory")
            await _list_afc_tree(
                None, f"/{name}", entries, on_error, failed,
                pool=pool, concurrency=concurrency, on_scan=_on_scan,
            )

        total_files = len(entries)
        total_bytes = sum(entry.size for entry in entries)

        done_files = 0
        done_bytes = 0
        bytes_since_report = 0
        last_reported_live_bytes = 0
        skipped = 0
        in_flight: dict[str, str | None] = {}
        in_flight_live_bytes: dict[str, int] = {}
        validated_dirs: set[str] = set()

        def _current_live_bytes() -> int:
            return done_bytes + sum(in_flight_live_bytes.values())

        def _report_progress(delta_bytes: int) -> None:
            nonlocal bytes_since_report, last_reported_live_bytes
            bytes_since_report += delta_bytes
            live = _current_live_bytes()
            if (done_files % 25 == 0 or done_files == total_files
                    or bytes_since_report >= _AFC_PROGRESS_BYTES_STEP):
                bytes_since_report = 0
                last_reported_live_bytes = live
                progress_callback(_progress_str(
                    "Backing up photos/videos over AFC", done_files,
                    total_files, done_bytes, total_bytes))
                if on_progress is not None:
                    on_progress(done_files, total_files, done_bytes, total_bytes)

        def _report_live_progress(rel: str, file_bytes: int) -> None:
            nonlocal last_reported_live_bytes
            in_flight_live_bytes[rel] = file_bytes
            live = _current_live_bytes()
            if live - last_reported_live_bytes >= _AFC_PROGRESS_BYTES_STEP:
                last_reported_live_bytes = live
                progress_callback(_progress_str(
                    "Backing up photos/videos over AFC", done_files,
                    total_files, live, total_bytes))
                if on_progress is not None:
                    on_progress(done_files, total_files, live, total_bytes)

        async def pull(entry):
            nonlocal skipped, done_files, done_bytes
            rel, src = entry.relative, entry.source
            in_flight[rel] = None
            in_flight_live_bytes[rel] = 0
            try:
                st = {"st_size": entry.size, "st_mtime": entry.mtime}
                dst = str(await _disk_io(_local_media_path, root, rel, validated_dirs))
                # A local file already at the device's size is the same photo: the
                # diff only has to pull what is new or was rewritten.
                if diff:
                    try:
                        if os.path.getsize(dst) == int(st.get("st_size", 0)):
                            skipped += 1
                            done_files += 1
                            size_n = int(st["st_size"])
                            done_bytes += size_n
                            _report_progress(size_n)
                            return
                    except OSError:
                        pass  # file missing locally -> pull it
                await _disk_io(os.makedirs, os.path.dirname(dst), exist_ok=True)
                n = 0
                last_error: BaseException | None = None
                for attempt in range(1, _AFC_PULL_ATTEMPTS + 1):
                    service = None
                    stalled = False
                    in_flight_live_bytes[rel] = 0
                    try:
                        async with pool.lease() as service:
                            n = await _pull_with_stall_guard(
                                pool,
                                service,
                                src,
                                dst,
                                st,
                                max_timeout=_pull_timeout(entry.size),
                                stall_timeout=_AFC_PULL_STALL_TIMEOUT,
                                poll_interval=_AFC_PULL_POLL_INTERVAL,
                                on_temp_path=lambda p, _rel=rel: in_flight.__setitem__(_rel, p),
                                on_live_bytes=lambda b, _rel=rel: _report_live_progress(_rel, b),
                            )
                        last_error = None
                        break
                    except Exception as e:
                        last_error = e
                        stalled = isinstance(e, _PullStalled)
                        retryable = stalled or _transient_afc_error(e)
                        if attempt >= _AFC_PULL_ATTEMPTS or not retryable:
                            break
                        if stalled:
                            log_warn(f"AFC media: {src}: {e} — abandoning the "
                                     f"stalled AFC session and retrying "
                                     f"({attempt}/{_AFC_PULL_ATTEMPTS - 1})")
                        else:
                            log_warn(f"AFC media: {src}: {e} — retrying on a fresh "
                                     f"AFC session ({attempt}/"
                                     f"{_AFC_PULL_ATTEMPTS - 1})")
                            if service is not None:
                                try:
                                    await pool.retire(service)
                                except Exception as retire_error:
                                    log_warn(f"AFC media: could not close AFC "
                                             f"session for {src}: {retire_error}")
                        await asyncio.sleep(min(2 ** (attempt - 1), 5))
                if last_error is not None:
                    msg = f"AFC media: failed to pull {src}: {last_error}"
                    if on_error == "warn":
                        log_warn(msg)
                        failed.append(src)
                        n = 0
                    else:
                        raise NuggetException(msg) from last_error
                in_flight_live_bytes.pop(rel, None)
                done_files += 1
                done_bytes += n
                _report_progress(n)
            finally:
                in_flight.pop(rel, None)
                in_flight_live_bytes.pop(rel, None)

        async def heartbeat():
            last_done = -1
            last_bytes = -1
            while True:
                await asyncio.sleep(_AFC_HEARTBEAT_SEC)
                snapshot = list(in_flight.items())
                active = sorted(rel for rel, _tmp in snapshot)
                in_flight_bytes = 0
                for item_rel, tmp_path in snapshot:
                    item_bytes = in_flight_live_bytes.get(item_rel, 0)
                    if tmp_path:
                        try:
                            item_bytes = max(item_bytes, os.path.getsize(tmp_path))
                        except OSError:
                            pass
                    in_flight_bytes += item_bytes
                live_bytes = done_bytes + in_flight_bytes
                detail = (
                    f"{done_files}/{total_files} files, "
                    f"{live_bytes / (1024 * 1024):.1f}/"
                    f"{total_bytes / (1024 * 1024):.1f} MB"
                    + (f" — in flight: {', '.join(active[:3])}"
                       + (" …" if len(active) > 3 else "") if active else "")
                )
                if active and done_files == last_done and live_bytes == last_bytes:
                    log_warn(f"AFC media pull heartbeat (stalled): {detail}")
                else:
                    log_info(f"AFC media pull heartbeat: {detail}")
                last_done = done_files
                last_bytes = live_bytes

        monitor = asyncio.create_task(heartbeat())
        try:
            await _run_workers(entries, pull, concurrency)
        finally:
            monitor.cancel()
            await asyncio.gather(monitor, return_exceptions=True)

        log_info(f"AFC media pull complete: {total_files} files, "
                 f"{total_bytes / (1024 * 1024):.1f} MB"
                 + (f" ({skipped} already present, skipped)" if skipped else ""))
        tally["files"] = total_files
        tally["bytes"] = total_bytes
        tally["skipped"] = skipped
        if failed:
            log_warn(f"AFC media pull: {len(failed)} files skipped on error "
                     f"(e.g. {failed[:3]})")
            tally["failed"] = failed
    finally:
        await pool.aclose()
        # sid_device_free touches usbmux/global state; run it off the event
        # loop so it cannot overlap a concurrent free from the mobilebackup2
        # path (which closes its own device in a worker thread). A device that
        # belongs to the caller's dedicated session is closed by that session.
        if owns_device:
            try:
                await asyncio.to_thread(afc_device.close)
            except Exception as error:
                log_warn(f"AFC media: could not close dedicated device: {error}")
    return tally


async def _device_media_inventory(afc) -> dict:
    """Map the media trees currently on the DEVICE to their sizes.

    The mirror image of :func:`media_inventory`, but read back from the
    device over AFC. Used to decide which files still have to be pushed:
    a file the device already holds at the same size needs no transfer.

    Symlinks are skipped (they are never pushed), and a directory that
    cannot be listed is skipped as well — the caller then pushes the files
    it could not confirm, which is the safe direction (never skip a file
    that might be missing).
    """
    inventory = {}
    entries: list = []
    failed: list = []
    for name in sorted(AFC_MEDIA_TREES):
        try:
            await _list_afc_tree(afc, f"/{name}", entries, "warn", failed)
        except Exception as e:
            log_warn(f"AFC media: could not list /{name} on the device: {e} "
                     f"— files below it will be re-pushed")
    for entry in entries:
        inventory[entry.relative] = entry.size
    return inventory


async def _push_one(afc, src: str, remote_rel: str) -> int:
    """Stream and verify every write, including small and empty files."""
    native = _native_afc_handle(afc, "write_from_file")
    if native is not None:
        before = await _disk_io(os.stat, src)
        size = before.st_size
        remote = remote_rel if remote_rel.startswith("/") else "/" + remote_rel
        await asyncio.to_thread(native.write_from_file, remote, src)
        after = await _disk_io(os.stat, src)
        if after.st_size != size or after.st_mtime_ns != before.st_mtime_ns:
            raise NuggetException(f"AFC media: {src} changed during restoration")
    else:
        async with _local_file(open, src, "rb") as source:
            size = os.fstat(source.fileno()).st_size
            written = 0
            async with _afc_file_handle(afc, remote_rel, "w") as handle:
                while True:
                    chunk = await _disk_io(source.read, MAXIMUM_READ_SIZE)
                    if not chunk:
                        break
                    await afc.fwrite(handle, chunk)
                    written += len(chunk)
            if written != size or os.fstat(source.fileno()).st_size != size:
                raise NuggetException(f"AFC media: {src} changed during restoration")
    # Verify after FILE_CLOSE: the final size may only become visible then.
    st = await afc.stat(remote_rel)
    got = st.get("st_size") if st else None
    if not st or st.get("st_ifmt") != "S_IFREG" or got != size:
        raise NuggetException(
            f"AFC media: {remote_rel} was written short on the device "
            f"({got} of {size} bytes)")
    return size


#: A transfer that dies on a dropped/desynced AFC session (MUX error, timeout,
#: I/O) is repeated on a freshly opened session before the file is reported
#: failed. The same rule applies to pulling media off the device: one timed-out
#: photo must not abort the whole protective backup.
_AFC_PUSH_ATTEMPTS = 3
_AFC_PULL_ATTEMPTS = 4
#: A single-file pull that hangs forever (a native AFC call that never returns)
#: must not freeze the whole photo backup with no progress. Give each file a
#: generous budget scaled by its size: photos time out after a minute, while a
#: multi-GB video is allowed hours before its session is abandoned.
_AFC_PULL_TIMEOUT_BASE = 60.0
_AFC_PULL_MIN_BYTES_PER_SEC = 256 * 1024
_AFC_META_TIMEOUT = 60.0
_AFC_PULL_STALL_TIMEOUT = 90.0
_AFC_PULL_POLL_INTERVAL = 5.0
_AFC_SCAN_PROGRESS_STEP = 250
_AFC_SCAN_LOG_INTERVAL = 15.0
_AFC_HEARTBEAT_SEC = 60.0
_AFC_PROGRESS_BYTES_STEP = 25 * 1024 * 1024


class _PullStalled(Exception):
    """A single-file AFC pull made no progress within its time budget."""


def _pull_timeout(size: int) -> float:
    return _AFC_PULL_TIMEOUT_BASE + max(0, int(size)) / _AFC_PULL_MIN_BYTES_PER_SEC
#: AFC status 1 ("Unknown Error") maps to SID_E_UNKNOWN. The device answers it
#: for a write it could not complete while it was busy (right after the restore
#: reboot, afcd is often still starting up), and the same file goes through on
#: a fresh session -- so it is retried like the connection-class failures.
_TRANSIENT_AFC_CODES = {SID_E_CONNECTION, SID_E_TIMEOUT, SID_E_IO, SID_E_UNKNOWN}


# Phase 5 runs right after a reboot, and lockdownd answers StartService with
# PasswordProtected until the device is unlocked. A *paired* lockdown session
# is established happily while the device still sits at the lock screen, so
# _wait_for_device() returning is NOT evidence that services will start -- the
# first AFC open routinely fails on a device that is not actually broken. The
# media store is the only copy of the user's photos at that point, so give them
# a real window to unlock instead of failing the apply on a locked screen.
_AFC_OPEN_TIMEOUT = 5 * 60
_AFC_OPEN_INITIAL_DELAY = 2.0
_AFC_OPEN_MAX_DELAY = 15.0
# Pure safety net so the wait loop is finite by construction, no matter what
# the clock does. The real budget is the timeout above (~30 attempts at the
# capped delay), so this never fires in practice -- it only stops a runaway
# loop on a hostile/broken timing condition.
_AFC_OPEN_MAX_ATTEMPTS = 400


@asynccontextmanager
async def open_afc_for_media(lockdown_client, progress_callback=None,
                             prompt_choice=None, unlock_prompt=None,
                             timeout: float = _AFC_OPEN_TIMEOUT,
                             refresh_client: bool = False):
    """Open the AFC service, waiting out a locked device.

    Only the *connect* is retried. Once the service is up the caller's body
    runs exactly once, so a failure halfway through a push is never silently
    re-run (that would risk re-writing files the device already has).

    ``prompt_choice``/``unlock_prompt`` are the Abort/Resume escape hatch used
    once the wait budget is spent, mirroring ``_wait_for_device``. They are
    passed in (title, text) rather than built here so this module stays
    importable without Qt -- the offline AFC tests run on a bare interpreter.
    """
    def _log(value):
        if progress_callback is not None and not isinstance(value, (int, float)):
            progress_callback(value)

    reconnect = refresh_client
    while True:
        start = time.monotonic()
        deadline = start + timeout
        delay = _AFC_OPEN_INITIAL_DELAY
        last_error = None
        announced = False
        attempt = 0
        while True:
            attempt += 1
            stack = AsyncExitStack()
            try:
                client = lockdown_client
                if reconnect:
                    # A native Device has no ``identifier``; a pymobiledevice3-
                    # shaped client has no ``udid``. Either names the device.
                    serial = (getattr(lockdown_client, "identifier", None)
                              or getattr(lockdown_client, "udid", None))
                    client = await stack.enter_async_context(lockdown_session(
                        serial=serial, connection_type="USB",
                        autopair=False,
                        usbmux_address=getattr(lockdown_client, "usbmux_address", None)))
                service = await stack.enter_async_context(_media_service(client))
            except BaseException as e:
                await stack.aclose()
                if not isinstance(e, Exception):
                    raise
                locked = is_device_lock_required_error(e)
                if not (locked or is_connection_error(e)):
                    # a real rejection (bad service name, protocol error) --
                    # retrying would just burn the wait
                    raise
                last_error = e
                reconnect = reconnect or is_connection_error(e)
                if locked and not announced:
                    announced = True
                    log_warn("AFC media restore: the device is locked - waiting "
                             "for it to be unlocked")
                    _log(OperationStatus("Your iPhone is locked. Unlock it and enter its passcode to continue restoring your photos and videos.", "authentication"))
                elif not locked:
                    log_warn(f"AFC media restore: {type(e).__name__}: {e} - retrying")
                if (time.monotonic() + delay > deadline
                        or attempt >= _AFC_OPEN_MAX_ATTEMPTS):
                    break
                await asyncio.sleep(delay)
                delay = min(delay * 1.5, _AFC_OPEN_MAX_DELAY)
                continue
            async with stack:
                if announced:
                    _log(OperationStatus("Connected. Continuing the photo and video transfer…", "transfer_ready"))
                yield service
            return

        # wait budget spent: offer Abort/Resume instead of killing the restore
        err = NuggetException(
            f"Could not open the AFC service for the photo restore within "
            f"{int(timeout // 60)} min - the device stayed locked or "
            f"unreachable. Last error: {last_error}"
        )
        if prompt_choice is None or unlock_prompt is None:
            raise err from last_error
        title, text = unlock_prompt
        log_info("AFC media wait timed out; asking the user whether to resume or abort")
        try:
            decision = prompt_choice(title, text)
        except Exception as e:
            log_warn(f"AFC media prompt failed ({e}) - aborting")
            raise err from last_error
        if decision != "resume":
            raise err from last_error
        log_info("User chose to resume - restarting the AFC media wait cycle")


def _transient_afc_error(error: BaseException) -> bool:
    """True for a session that broke mid-transfer and is worth reopening.

    iOS's afcd answers ``MUX error (30)`` (mapped to ``SID_E_CONNECTION``) when
    the AFC connection is dropped or desynchronised, which happens on a device
    that has just rebooted into a fresh iOS and is busy; the connection cannot
    be reused, but the same file goes through on a new one.
    """
    cause = error.__cause__ or error
    return getattr(cause, "code", None) in _TRANSIENT_AFC_CODES


def _permission_denied(error: BaseException) -> bool:
    """True when the device refused access to a path (AFC status 8).

    The native errors carry the C code in ``.code``; they have no ``.status``
    and ``AfcError.PERM_DENIED`` does not exist, so the old comparisons raised
    AttributeError from inside the handler instead of retrying.
    """
    cause = error.__cause__ if isinstance(error, NuggetException) else error
    return getattr(cause, "code", None) == SID_E_PERMISSION_DENIED


async def _ensure_media_directory(afc, directory, confirmed, progress_callback):
    if directory in ("", "/") or directory in confirmed:
        return
    await _ensure_media_directory(afc, posixpath.dirname(directory), confirmed, progress_callback)
    for attempt in range(6):
        try:
            present = await afc.isdir(directory)
            if not present:
                if await afc.exists(directory):
                    # A FILE sits where the photo folder belongs: it cannot be
                    # created, and pushing into it would be wrong.
                    raise NuggetException(
                        f"AFC media: {directory} exists but is not a directory")
                try:
                    await afc.makedirs(directory)
                except Exception as creation_error:
                    # Photos may create the folder between the stat and MAKE_DIR.
                    if not await afc.isdir(directory):
                        raise creation_error
                if not await afc.isdir(directory):
                    raise NuggetException(f"AFC media: could not confirm directory {directory}")
            confirmed.add(directory)
            return
        except Exception as error:
            if not _permission_denied(error):
                raise
            if attempt == 5:
                raise NuggetException(
                    f"AFC media: the device denied access to {directory}. "
                    "Photo restoration is incomplete. Keep the local media backup; "
                    "unlock the device and check the application log before resuming."
                ) from error
            progress_callback("The device denied access to the photo folder. Retrying photo restoration…")
            await asyncio.sleep(min(2 ** attempt, 5))


@asynccontextmanager
async def _pausable_media_connection(lockdown_client, progress_callback, prompt_choice, unlock_prompt):
    from src.restore.pause_control import current_pause_control
    control = current_pause_control.get()
    async with AsyncExitStack() as stack:
        async def connect(refresh=False):
            return await stack.enter_async_context(open_afc_for_media(
                lockdown_client, progress_callback=progress_callback,
                prompt_choice=prompt_choice, unlock_prompt=unlock_prompt,
                refresh_client=refresh))
        async def checkpoint(refresh=False):
            nonlocal service
            if refresh:
                await stack.aclose()
                service = await connect(refresh=True)
            if control and control.requested.is_set():
                await stack.aclose()
                progress_callback("Photo and video restoration paused. Keep your device connected. Select Resume to continue.")
                await control.wait_for_resume()
                service = await connect(refresh=True)
                control.state = "available"
                progress_callback("Resuming photo and video restoration…")
            return service
        try:
            service = await connect()
            if control:
                control.state = "available"
            yield checkpoint
        finally:
            if control:
                control.finish_media()


async def _wait_for_media_directory(checkpoint, directory, confirmed,
                                    progress_callback, prompt_choice):
    deadline = time.monotonic() + _AFC_OPEN_TIMEOUT
    while True:
        afc = await checkpoint()
        try:
            await _ensure_media_directory(afc, directory, confirmed, progress_callback)
            return afc
        except Exception as error:
            if not _permission_denied(error):
                raise
            log_warn(f"AFC media: access denied to {directory}; waiting on a fresh session")
            progress_callback(OperationStatus(
                "iOS is denying access to the photo folder. Unlock your device and keep it connected. Waiting to retry…",
                "authentication"))
            if time.monotonic() >= deadline:
                message = (
                    f"iOS is still denying access to {directory}. Photo restoration is incomplete. "
                    "The local media backup has been kept. Unlock your device before resuming. "
                    "If this continues while unlocked, a service or permission problem may need to be resolved. "
                    "Resume retries photo-folder access; it does not repeat the device wipe.")
                if prompt_choice is None or prompt_choice(
                        "Photo folder access denied", message) != "resume":
                    raise NuggetException(message) from error
                deadline = time.monotonic() + _AFC_OPEN_TIMEOUT
            await asyncio.sleep(_AFC_OPEN_MAX_DELAY)
            await checkpoint(refresh=True)


async def restore_media_via_afc(lockdown_client, media_root: str,
                                progress_callback=None,
                                on_error: str = "raise",
                                prompt_choice=None,
                                unlock_prompt=None,
                                diff: bool = True,
                                udid: str | None = None,
                                inventory: dict | None = None) -> dict:
    """Push a previously pulled Media tree back to the device over AFC.

    Mirrors ``media_root`` (which holds the AFC root layout: DCIM/, PhotoData/,
    ...) back onto the device after the iOS 27 security-recovery wipe. Returns
    a tally dict ``{"files": int, "bytes": int, "skipped": int}``.

    The device has just rebooted, so the AFC open waits out a locked screen
    first (see ``open_afc_for_media``) -- pass ``prompt_choice`` to get the
    Abort/Resume prompt if that wait runs out.

    With ``diff=True`` (the default) only the files the device is actually
    missing (or holds at a different size) are transferred. The device's
    current media tree is inventoried over AFC and compared against the store
    with the same size rule the pull side uses, so a store that is already
    in sync costs one directory listing and no transfer at all. This is what
    makes a repeat apply cheap: the photos are already on the device and do
    not need to go up the cable again.

    A file the device holds at the same size is skipped -- the identical rule
    the pull-side diff uses. A file the device holds at a *different* size is
    still pushed, so the store stays authoritative for anything that differs.

    ``udid`` binds the store to the device it is pushed onto: the store lives
    under a path named after the phone it was pulled from, and a mismatch stops
    the restore before another device receives someone else's photos.
    """
    root = os.path.abspath(media_root)
    if not os.path.isdir(root):
        raise NuggetException(f"AFC media store is missing ({root})")
    if udid and not media_store_belongs_to(root, udid):
        raise NuggetException(
            f"The AFC media store at {root} was not pulled from this device "
            f"({udid}). Refusing to push another device's photos onto it.")

    def _log(value):
        if progress_callback is not None and not isinstance(value, (int, float)):
            progress_callback(value)

    try:
        if inventory is None:
            inventory = await _disk_io(media_inventory, root)
    except (OSError, ValueError) as e:
        raise NuggetException(f"Cannot read AFC media store ({root}): {e}") from e

    total_files = len(inventory)
    if not total_files:
        raise NuggetException(f"AFC media store has no photo/video payloads ({root})")

    entries = sorted(inventory.items())

    async with _pausable_media_connection(lockdown_client, _log, prompt_choice, unlock_prompt) as checkpoint:
        done_files = 0
        done_bytes = 0
        skipped = 0
        failed: list[str] = []
        made_dirs: set = set()

        device_sizes: dict = {}
        if diff:
            try:
                device_sizes = await _device_media_inventory(await checkpoint())
            except Exception as e:
                log_warn(f"AFC media: could not inventory the device media tree "
                         f"({e}) — pushing every file")
                device_sizes = {}

        pending = []
        for rel, size in entries:
            if rel in device_sizes and device_sizes.get(rel) == size:
                skipped += 1
                continue
            pending.append((rel, size))

        if skipped:
            log_info(f"AFC media: {skipped} of {len(entries)} files are already "
                     f"on the device at the same size — not re-transferring them")
        pending_bytes = sum(size for _rel, size in pending)

        validated_dirs: set[str] = set()
        for rel, size in pending:
            src = str(await _disk_io(_local_media_path, root, rel, validated_dirs))
            remote = f"/{rel}"
            n = 0
            pushed = False
            last_error: BaseException | None = None
            for attempt in range(1, _AFC_PUSH_ATTEMPTS + 1):
                try:
                    afc = await _wait_for_media_directory(
                        checkpoint, posixpath.dirname(remote), made_dirs, _log, prompt_choice)
                    n = await _push_one(afc, src, remote)
                    pushed = True
                    break
                except Exception as e:
                    last_error = e
                    if attempt >= _AFC_PUSH_ATTEMPTS or not _transient_afc_error(e):
                        break
                    log_warn(f"AFC media: {remote}: {e} — retrying on a fresh "
                             f"AFC session ({attempt}/"
                             f"{_AFC_PUSH_ATTEMPTS - 1})")
                    await asyncio.sleep(min(2 ** (attempt - 1), 5))
                    await checkpoint(refresh=True)
            if not pushed:
                msg = f"AFC media: failed to restore {remote}: {last_error}"
                if on_error == "warn":
                    log_warn(msg)
                    failed.append(rel)
                    n = 0
                else:
                    raise NuggetException(msg) from last_error
            done_files += 1
            done_bytes += n
            if done_files % 25 == 0 or done_files == len(pending):
                _log(_progress_str("Restoring photos/videos over AFC",
                                   done_files, len(pending), done_bytes, pending_bytes))

        log_info(f"AFC media restore complete: {done_files} files pushed, "
                 f"{skipped} already on the device, "
                 f"{done_bytes / (1024 * 1024):.1f} MB transferred")

    if failed:
        log_warn(f"AFC media restore: {len(failed)} files failed (e.g. {failed[:3]})")
        return {"files": done_files, "bytes": done_bytes, "skipped": skipped,
                "failed": failed}

    return {"files": done_files, "bytes": done_bytes, "skipped": skipped}

"""Wallpaper downloader for the PosterBoard page (QML version).

Embeds ``src/gui/qml/wallpaper_downloader.qml`` in the shared bottom card,
with a Python ``QObject`` controller and a ``QAbstractListModel`` providing
the catalog. All catalog/preview/download logic lives here; the QML file is
only the view.

Built-in sources (Cowabunga, CaPlayground) are always present. Users can add
custom sources (a local folder, GitHub repo, raw base URL or direct
``gnwallpaperrepo.yaml`` URL); see :mod:`src.controllers.wallpaper_repo` for
the repository format.
"""

import collections
import hashlib
import json
import os
import time
import uuid

from PySide6.QtCore import (
    Property,
    QAbstractListModel,
    QCoreApplication,
    QModelIndex,
    QObject,
    Qt,
    QTimer,
    QUrl,
    Signal,
    Slot,
)
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

from src.controllers.wallpaper_api import Wallpaper, register_source, CustomRepoSource
from src.controllers.wallpaper_repo import (
    RepoError,
    add_custom_source,
    custom_source_id,
    join_ref,
    load_custom_sources,
    metadata_sidecar_candidates,
    parse_metadata_text,
    parse_remote_manifest,
    read_local_metadata,
    read_local_repo,
    remove_custom_source,
    resolve_ref,
    set_custom_source_name,
    source_label,
    _stem,
)
from src.gui.qml_support import QmlPage
from src.tweaks.tweaks import TweakID, tweaks
from src.utils.paths import app_data_dir

CARD_W = 150
CARD_H = 300
PREVIEW_H = 200
CATALOG_TTL = 15 * 60
PREVIEW_CONCURRENCY = 10


def _tr(text):
    return QCoreApplication.translate("Nugget", text)


def _local_file(url: str):
    """Local filesystem path for a ``file://`` URL or an existing path."""
    if not url:
        return None
    if url.startswith("file://"):
        path = QUrl(url).toLocalFile()
        return path or None
    if os.path.isabs(url) and os.path.isfile(url):
        return url
    return None


class _WallpaperModel(QAbstractListModel):
    PreviewPathRole = Qt.UserRole + 1
    NameRole = Qt.UserRole + 2
    AuthorRole = Qt.UserRole + 3

    def __init__(self, parent=None):
        super().__init__(parent)
        self._items = []  # list of dicts: name, author, preview_path

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._items)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid() or index.row() >= len(self._items):
            return None
        item = self._items[index.row()]
        if role == self.PreviewPathRole:
            return item.get("preview_path", "")
        if role == self.NameRole:
            return item.get("name", "")
        if role == self.AuthorRole:
            return item.get("author", "")
        return None

    def roleNames(self):
        return {
            self.PreviewPathRole: b"previewPath",
            self.NameRole: b"name",
            self.AuthorRole: b"author",
        }

    def set_items(self, items):
        self.beginResetModel()
        self._items = [dict(item) for item in items]
        self.endResetModel()

    def update_preview_path(self, row, path):
        if 0 <= row < len(self._items):
            self._items[row]["preview_path"] = path
            idx = self.index(row, 0)
            self.dataChanged.emit(idx, idx, [self.PreviewPathRole])


class _WallpaperController(QObject):
    statusTextChanged = Signal(str)
    progressVisibleChanged = Signal(bool)
    progressChanged = Signal(float)
    busyChanged = Signal(bool)
    sourceLabelsChanged = Signal()
    sourceIndexChanged = Signal(int)
    canRemoveSourceChanged = Signal()
    addSourceVisibleChanged = Signal()
    addSourceErrorChanged = Signal()

    def __init__(self, dialog, parent=None):
        super().__init__(parent)
        self._dialog = dialog
        self._window = dialog.window
        self._status_text = _tr("Loading...")
        self._progress_visible = True
        self._progress = -1
        self._busy = False

        self._all_wallpapers = []
        self._visible_wallpapers = []
        self._cards_state = {}  # row -> preview state
        self._preview_replies = []
        self._preview_queue = collections.deque()
        self._catalog_replies = []
        self._catalog_sources = set()
        self._merge_results = {}
        self._catalog_failed = {}
        self._custom_meta = {}  # sid -> remote metadata fetch state
        self._fetch_gen = 0
        self._download_reply = None
        self._download_wallpaper = None
        self._local_download_path = None

        self._nam = QNetworkAccessManager(self)

        from src.controllers.wallpaper_api import (
            CaPlaygroundSource,
            CowabungaSource,
            cached_preview_path,
            wallpaper_cache_root,
        )
        self._cache_root = wallpaper_cache_root()
        self._builtin_sources = {
            "cowabunga": CowabungaSource(),
            "caplayground": CaPlaygroundSource(),
        }
        self._sources = dict(self._builtin_sources)
        self._cached_preview_path = cached_preview_path

        self._custom = []  # list of {"url", "name", "id", "ref"}
        self._entries = []  # list of (sid, label)
        self._source_id = "all"
        self._source_index = 0
        self._category = ""
        self._add_source_visible = False
        self._add_source_error = ""
        self._reload_sources(select_id="all")

        self._model = _WallpaperModel(self)

        # kick off
        QTimer.singleShot(0, self.fetch)

    # --- properties ---
    def get_status_text(self):
        return self._status_text

    def set_status_text(self, v):
        if v != self._status_text:
            self._status_text = v
            self.statusTextChanged.emit(v)

    statusText = Property(str, get_status_text, set_status_text, notify=statusTextChanged)

    def get_progress_visible(self):
        return self._progress_visible

    def set_progress_visible(self, v):
        if v != self._progress_visible:
            self._progress_visible = v
            self.progressVisibleChanged.emit(v)

    progressVisible = Property(bool, get_progress_visible, set_progress_visible, notify=progressVisibleChanged)

    def get_progress(self):
        return self._progress

    def set_progress(self, v):
        if v != self._progress:
            self._progress = v
            self.progressChanged.emit(v)

    progress = Property(float, get_progress, set_progress, notify=progressChanged)

    def get_busy(self):
        return self._busy

    def set_busy(self, v):
        if v != self._busy:
            self._busy = v
            self.busyChanged.emit(v)

    busy = Property(bool, get_busy, set_busy, notify=busyChanged)

    @Property("QVariantList", notify=sourceLabelsChanged)
    def sourceLabels(self):
        return [label for _sid, label in self._entries]

    def _get_source_index(self):
        return self._source_index

    sourceIndex = Property(int, _get_source_index, notify=sourceIndexChanged)

    @Property(bool, notify=sourceIndexChanged)
    def categoryVisible(self):
        return self._source_id == "cowabunga"

    @Property(bool, notify=sourceIndexChanged)
    def canRemoveSource(self):
        if not self._source_id.startswith("custom_"):
            return False
        item = self._custom_by_id(self._source_id)
        return item is not None and not item.get("default")

    @Property(bool, notify=addSourceVisibleChanged)
    def addSourceVisible(self):
        return self._add_source_visible

    @Property(str, notify=addSourceErrorChanged)
    def addSourceError(self):
        return self._add_source_error

    def model(self):
        return self._model

    # --- source registry ---
    def _custom_ids(self):
        return [item["id"] for item in self._custom]

    def _custom_by_id(self, sid):
        for item in self._custom:
            if item["id"] == sid:
                return item
        return None

    def _reload_sources(self, select_id=None):
        self._custom = []
        custom_ids = set()
        for stored in load_custom_sources():
            try:
                ref = resolve_ref(stored["url"])
            except RepoError:
                continue
            sid = custom_source_id(stored["url"])
            entry = {
                "url": stored["url"],
                "name": stored.get("name", ""),
                "id": sid,
                "ref": ref,
                "default": bool(stored.get("default")),
            }
            self._custom.append(entry)
            custom_ids.add(sid)
            self._sources[sid] = register_source(
                CustomRepoSource(sid, source_label(stored)))
        for sid in list(self._sources):
            if sid.startswith("custom_") and sid not in custom_ids:
                del self._sources[sid]
        self._entries = [
            ("all", _tr("All")),
            ("cowabunga", "Cowabunga"),
            ("caplayground", "CaPlayground"),
        ] + [
            (item["id"], source_label({"url": item["url"], "name": item["name"]}))
            for item in self._custom
        ]
        if select_id is None or select_id not in [sid for sid, _ in self._entries]:
            select_id = "all"
        self._source_id = select_id
        self._source_index = [sid for sid, _ in self._entries].index(select_id)
        self.sourceLabelsChanged.emit()
        self.sourceIndexChanged.emit(self._source_index)
        self.canRemoveSourceChanged.emit()

    def _refresh_source_labels(self):
        self._entries = [
            ("all", _tr("All")),
            ("cowabunga", "Cowabunga"),
            ("caplayground", "CaPlayground"),
        ] + [
            (item["id"], source_label({"url": item["url"], "name": item["name"]}))
            for item in self._custom
        ]
        self.sourceLabelsChanged.emit()

    # --- slots ---
    @Slot(int)
    def onSourceChanged(self, index):
        if not (0 <= index < len(self._entries)):
            return
        sid, _label = self._entries[index]
        self._source_index = int(index)
        self._source_id = sid
        self.sourceIndexChanged.emit(self._source_index)
        self.canRemoveSourceChanged.emit()
        self.fetch()

    @Slot()
    def showAddSource(self):
        self._add_source_error = ""
        self.addSourceErrorChanged.emit()
        self._add_source_visible = True
        self.addSourceVisibleChanged.emit()

    @Slot()
    def hideAddSource(self):
        self._add_source_error = ""
        self.addSourceErrorChanged.emit()
        self._add_source_visible = False
        self.addSourceVisibleChanged.emit()

    @Slot(str)
    def addSource(self, text):
        raw = (text or "").strip()
        try:
            add_custom_source(raw)
        except RepoError as error:
            self._add_source_error = str(error)
            self.addSourceErrorChanged.emit()
            return
        sid = custom_source_id(raw)
        self._reload_sources(select_id=sid)
        self.hideAddSource()
        self.sourceLabelsChanged.emit()
        self.fetch()

    @Slot()
    def removeCurrentSource(self):
        if not self._source_id.startswith("custom_"):
            return
        item = self._custom_by_id(self._source_id)
        if item is None or item.get("default"):
            return
        remove_custom_source(item["url"])
        self._reload_sources(select_id="all")
        self.fetch()

    @Slot(str)
    def onCategoryChanged(self, text):
        self._category = text
        self.fetch()

    @Slot(str)
    def applySearch(self, text):
        term = text.strip().lower()
        if not term:
            self._visible_wallpapers = list(self._all_wallpapers)
        else:
            self._visible_wallpapers = [
                w for w in self._all_wallpapers
                if term in w.name.lower() or term in w.author.lower()]
        self._rebuild_model()

    @Slot(int)
    def cardClicked(self, index):
        if self._busy:
            return
        if index < 0 or index >= len(self._visible_wallpapers):
            return
        wp = self._visible_wallpapers[index]
        self._download_wallpaper = wp
        self.set_busy(True)
        self.set_status_text(_tr("Downloading {}...").format(wp.name))
        self.set_progress_visible(True)
        self.set_progress(-1)
        local = _local_file(wp.download_url)
        if local and os.path.isfile(local):
            self._local_download_path = local
            QTimer.singleShot(0, self._on_local_download)
            return
        self._download_reply = self._nam.get(QNetworkRequest(QUrl(wp.download_url)))
        self._download_reply.downloadProgress.connect(self._on_download_progress)
        self._download_reply.finished.connect(self._on_download_finished)

    @Slot(int)
    def requestPreview(self, index):
        if index < 0 or index >= len(self._visible_wallpapers):
            return
        if index in self._cards_state and self._cards_state[index] != "none":
            return
        wp = self._visible_wallpapers[index]
        local = _local_file(wp.preview_url)
        if local and os.path.isfile(local):
            self._model.update_preview_path(index, local)
            self._cards_state[index] = "ready"
            return
        path = self._cached_preview_path(wp.preview_url)
        if os.path.exists(path):
            self._model.update_preview_path(index, path)
            self._cards_state[index] = "ready"
            return
        if len(self._preview_replies) >= PREVIEW_CONCURRENCY:
            self._cards_state[index] = "queued"
            self._preview_queue.append(index)
            return
        self._cards_state[index] = "loading"
        reply = self._nam.get(QNetworkRequest(QUrl(wp.preview_url)))
        self._preview_replies.append((reply, index, path))
        reply.finished.connect(lambda r=reply, i=index, p=path: self._on_preview_reply(r, i, p))

    def shutdown(self):
        """Stop all network work when the card closes."""
        self._abort_inflight()
        if self._download_reply is not None:
            self._download_reply.abort()
            self._download_reply = None
        self._download_wallpaper = None
        self._local_download_path = None

    @Slot()
    def fetch(self):
        self._abort_inflight()
        self._fetch_gen += 1
        gen = self._fetch_gen
        source_id = self._source_id
        category = self._category if source_id == "cowabunga" else ""

        self.set_status_text(_tr("Loading wallpapers..."))
        self.set_progress_visible(True)
        self.set_progress(-1)
        self._merge_results = {}
        self._catalog_failed = {}
        self._catalog_sources = set()
        self._all_wallpapers = []
        self._visible_wallpapers = []
        self._rebuild_model()

        targets = []
        if source_id == "all":
            for sid in ("cowabunga", "caplayground", *self._custom_ids()):
                targets.append((sid, "Custom" if sid == "cowabunga" else ""))
        elif source_id in self._sources:
            targets.append((source_id, category))
        else:
            targets.append(("cowabunga", category))

        for sid, cat in targets:
            custom = self._custom_by_id(sid)
            if custom is not None:
                self._fetch_custom(custom, gen)
                continue
            try:
                url = self._sources[sid].fetch_url(cat)
            except Exception:
                continue
            cached = self._read_catalog_cache(sid, cat)
            if cached is not None:
                self._merge_results[sid] = cached
                self._catalog_sources.add(sid)
                continue
            self._request_catalog(url, sid, cat, gen)

        self._maybe_finish(gen)

    # --- internals ---
    def _abort_inflight(self):
        self._fetch_gen += 1
        for reply, _ in self._catalog_replies:
            reply.abort()
        self._catalog_replies = []
        self._catalog_sources = set()
        self._custom_meta = {}
        for reply, _, _ in self._preview_replies:
            reply.abort()
        self._preview_replies = []
        self._preview_queue = collections.deque()

    def _maybe_finish(self, gen):
        if gen != self._fetch_gen:
            return
        if self._catalog_replies or self._custom_meta:
            return
        if self._catalog_sources or self._merge_results:
            self._finish_catalog_load()
        else:
            self._on_load_failed(
                "; ".join(str(v) for v in self._catalog_failed.values()) or "unknown")

    def _read_catalog_cache(self, source_id, category):
        path = os.path.join(
            self._cache_root, "catalog",
            f"{source_id}_{self._hash_key(category or '')}.json")
        try:
            if time.time() - os.path.getmtime(path) > CATALOG_TTL:
                return None
            with open(path, "r", encoding="utf-8") as f:
                return self._sources[source_id].parse(f.read())
        except Exception:
            return None

    def _write_catalog_cache(self, source_id, category, raw):
        path = os.path.join(
            self._cache_root, "catalog",
            f"{source_id}_{self._hash_key(category or '')}.json")
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(raw if isinstance(raw, str) else raw.decode("utf-8", "replace"))
        except OSError:
            pass

    def _hash_key(self, text):
        return hashlib.md5(text.encode("utf-8")).hexdigest()

    # --- custom sources ---
    def _fetch_custom(self, source, gen):
        sid = source["id"]
        ref = source["ref"]
        cached = self._read_catalog_cache(sid, "")
        if cached is not None:
            self._merge_results[sid] = cached
            self._catalog_sources.add(sid)
            return
        if ref.kind == "local":
            try:
                manifest = read_local_repo(ref)
                wallpapers = self._custom_wallpapers_local(source, ref, manifest)
            except Exception as error:
                self._catalog_failed[sid] = str(error)
                return
            self._store_custom_result(source, manifest, wallpapers)
            return
        reply = self._nam.get(QNetworkRequest(QUrl(ref.manifest_url)))
        self._catalog_replies.append((reply, sid))
        reply.finished.connect(
            lambda r=reply, s=sid, g=gen, src=source:
            self._on_custom_manifest_reply(r, s, g, src))

    def _update_custom_name(self, source, manifest):
        if not manifest.name:
            return
        if source.get("name") == manifest.name:
            return
        source["name"] = manifest.name
        set_custom_source_name(source["url"], manifest.name)
        custom_source = self._sources.get(source["id"])
        if custom_source is not None:
            custom_source.label = manifest.name
        self._refresh_source_labels()

    def _custom_wallpapers_local(self, source, ref, manifest):
        self._update_custom_name(source, manifest)
        label = source.get("name") or source["url"]
        wallpapers = []
        for entry in manifest.wallpapers:
            name, author = read_local_metadata(ref, entry)
            name = name or entry.name or _stem(entry.file)
            author = author or entry.author or manifest.author
            download_path = join_ref(ref, entry.file)
            preview_url = ""
            if entry.preview:
                preview_path = join_ref(ref, entry.preview)
                if os.path.isfile(preview_path):
                    preview_url = QUrl.fromLocalFile(preview_path).toString()
            download_url = (
                QUrl.fromLocalFile(download_path).toString()
                if os.path.isfile(download_path) else "")
            if not download_url:
                continue
            wallpapers.append(Wallpaper(
                name=name,
                preview_url=preview_url,
                download_url=download_url,
                author=author,
                description=manifest.description,
                source=label,
            ))
        return wallpapers

    def _on_custom_manifest_reply(self, reply, sid, gen, source):
        if gen != self._fetch_gen:
            reply.deleteLater()
            return
        self._catalog_replies = [
            (r, s) for (r, s) in self._catalog_replies if r is not reply]
        data = bytes(reply.readAll())
        error = reply.error()
        error_string = reply.errorString()
        reply.deleteLater()
        if error != QNetworkReply.NetworkError.NoError:
            self._catalog_failed[sid] = error_string
            self._maybe_finish(gen)
            return
        try:
            manifest = parse_remote_manifest(data, source["ref"])
        except Exception as exc:
            self._catalog_failed[sid] = str(exc)
            self._maybe_finish(gen)
            return
        self._update_custom_name(source, manifest)
        if manifest.name:
            source["name"] = manifest.name
        entries_state = []
        for entry in manifest.wallpapers:
            entries_state.append({
                "entry": entry,
                "candidates": metadata_sidecar_candidates(entry),
                "idx": 0,
                "name": entry.name,
                "author": entry.author,
            })
        state = {
            "gen": gen,
            "sid": sid,
            "source": source,
            "ref": source["ref"],
            "manifest": manifest,
            "entries_state": entries_state,
            "pending": len(entries_state),
        }
        if not entries_state:
            self._finalize_custom_remote(state)
            return
        self._custom_meta[sid] = state
        for index in range(len(entries_state)):
            self._request_custom_meta(state, index)

    def _request_custom_meta(self, state, index):
        if state["gen"] != self._fetch_gen:
            return
        es = state["entries_state"][index]
        candidates = es["candidates"]
        if es["idx"] >= len(candidates):
            state["pending"] -= 1
            if state["pending"] <= 0:
                self._finalize_custom_remote(state)
            return
        rel = candidates[es["idx"]]
        url = join_ref(state["ref"], rel)
        reply = self._nam.get(QNetworkRequest(QUrl(url)))
        self._catalog_replies.append((reply, state["sid"]))
        reply.finished.connect(
            lambda r=reply, st=state, i=index: self._on_custom_meta_reply(r, st, i))

    def _on_custom_meta_reply(self, reply, state, index):
        if state["gen"] != self._fetch_gen:
            reply.deleteLater()
            return
        self._catalog_replies = [
            (r, s) for (r, s) in self._catalog_replies if r is not reply]
        data = bytes(reply.readAll())
        error = reply.error()
        reply.deleteLater()
        es = state["entries_state"][index]
        if error != QNetworkReply.NetworkError.NoError or not data:
            es["idx"] += 1
            self._request_custom_meta(state, index)
            return
        name, author = parse_metadata_text(
            data.decode("utf-8", "replace"), es["entry"].file)
        if name or author:
            es["name"] = name or es["name"]
            es["author"] = author or es["author"]
            es["idx"] = len(es["candidates"])
        else:
            es["idx"] += 1
        self._request_custom_meta(state, index)

    def _finalize_custom_remote(self, state):
        sid = state["sid"]
        self._custom_meta.pop(sid, None)
        manifest = state["manifest"]
        ref = state["ref"]
        source = state["source"]
        label = source.get("name") or source["url"]
        wallpapers = []
        for es in state["entries_state"]:
            entry = es["entry"]
            name = es["name"] or _stem(entry.file)
            author = es["author"] or manifest.author
            wallpapers.append(Wallpaper(
                name=name,
                preview_url=join_ref(ref, entry.preview) if entry.preview else "",
                download_url=join_ref(ref, entry.file),
                author=author,
                description=manifest.description,
                source=label,
            ))
        self._store_custom_result(source, manifest, wallpapers)
        self._maybe_finish(state["gen"])

    def _store_custom_result(self, source, manifest, wallpapers):
        sid = source["id"]
        label = source.get("name") or source["url"]
        custom_source = self._sources.get(sid)
        if custom_source is not None:
            custom_source.label = label
        for wp in wallpapers:
            wp.source = label
        document = {
            "name": manifest.name,
            "wallpapers": [
                {
                    "name": wp.name,
                    "creator": wp.author,
                    "description": wp.description,
                    "file": wp.download_url,
                    "preview": wp.preview_url,
                }
                for wp in wallpapers
            ],
        }
        self._write_catalog_cache(sid, "", json.dumps(document, ensure_ascii=False))
        self._merge_results[sid] = wallpapers
        self._catalog_sources.add(sid)

    # --- built-in catalog loading ---
    def _request_catalog(self, url, source_id, category, gen):
        reply = self._nam.get(QNetworkRequest(QUrl(url)))
        self._catalog_replies.append((reply, source_id))
        reply.finished.connect(
            lambda r=reply, s=source_id, c=category, g=gen:
            self._on_catalog_reply(r, s, c, g))

    def _on_catalog_reply(self, reply, source_id, category, gen):
        if gen != self._fetch_gen:
            reply.deleteLater()
            return
        self._catalog_replies = [
            (r, s) for (r, s) in self._catalog_replies if r is not reply]
        data = bytes(reply.readAll())
        error = reply.error()
        error_string = reply.errorString()
        reply.deleteLater()
        if error != QNetworkReply.NetworkError.NoError:
            self._catalog_failed[source_id] = error_string
        else:
            try:
                self._merge_results[source_id] = self._sources[source_id].parse(data)
                self._write_catalog_cache(source_id, category, data.decode("utf-8", "replace"))
                self._catalog_sources.add(source_id)
            except Exception as e:
                self._catalog_failed[source_id] = str(e)
        self._maybe_finish(gen)

    def _finish_catalog_load(self):
        self.set_progress_visible(False)
        if not self._merge_results:
            self._on_load_failed(
                "; ".join(str(v) for v in self._catalog_failed.values()) or "unknown")
            return
        if self._source_id == "all":
            wallpapers = self._merge_dedupe()
        else:
            wallpapers = next(iter(self._merge_results.values()))
        self.set_status_text(
            _tr("{} wallpapers").format(len(wallpapers))
            if wallpapers else _tr("No wallpapers found"))
        self._all_wallpapers = list(wallpapers)
        self._visible_wallpapers = list(wallpapers)
        self._cards_state = {}
        self._rebuild_model()

    def _merge_dedupe(self):
        seen = set()
        merged = []
        order = ("cowabunga", "caplayground", *self._custom_ids())
        for sid in order:
            for wp in self._merge_results.get(sid, []):
                key = wp.name.strip().lower()
                if key and key not in seen:
                    seen.add(key)
                    merged.append(wp)
        for sid, items in self._merge_results.items():
            if sid in order:
                continue
            for wp in items:
                key = wp.name.strip().lower()
                if key and key not in seen:
                    seen.add(key)
                    merged.append(wp)
        return merged

    def _on_load_failed(self, message):
        self.set_progress_visible(False)
        self.set_status_text(_tr("Failed to load wallpapers") + f": {message}")

    def _rebuild_model(self):
        items = [{"name": w.name, "author": w.author or " ", "preview_path": ""}
                 for w in self._visible_wallpapers]
        self._model.set_items(items)
        self._cards_state = {}

    def _on_download_progress(self, done, total):
        if total > 0:
            self.set_progress(done / total)
        else:
            self.set_progress(-1.0)

    def _on_local_download(self):
        path = self._local_download_path
        self._local_download_path = None
        if not path:
            self._complete_download(b"", "file not found")
            return
        try:
            with open(path, "rb") as handle:
                data = handle.read()
        except OSError as error:
            self._complete_download(b"", str(error))
            return
        self._complete_download(data, None)

    def _on_download_finished(self):
        reply = self._download_reply
        self._download_reply = None
        if reply is None:
            return
        data = bytes(reply.readAll())
        error = reply.error()
        error_string = reply.errorString()
        reply.deleteLater()
        self._complete_download(
            data,
            None if error == QNetworkReply.NetworkError.NoError else error_string)

    def _complete_download(self, data, error):
        self.set_busy(False)
        self.set_progress_visible(False)
        self._resume_previews()

        wp = self._download_wallpaper
        self._download_wallpaper = None
        if error is not None:
            self.set_status_text(_tr("Download failed") + f": {error}")
            return
        if wp is None:
            return

        path = self._save_tendie(data, wp.name)
        if path is None:
            return

        pb = tweaks[TweakID.PosterBoard]
        try:
            if not pb.add_tendie(path, self._device_version()):
                self.set_status_text(_tr("Import skipped (limit reached)"))
                return
        except Exception as e:
            self.set_status_text(_tr("Failed to import wallpaper") + f": {e}")
            return

        pb_page = getattr(self._window, "ios_posterboard", None)
        if pb_page is not None:
            pb_page.refresh_tendies()

        self.set_status_text(_tr("Imported {}!").format(wp.name))

    def _save_tendie(self, data, name):
        dest_dir = os.path.join(str(app_data_dir()), "downloaded_wallpapers")
        os.makedirs(dest_dir, exist_ok=True)
        safe_name = "".join(c for c in name if c.isalnum() or c in (" ", "-", "_")).strip().replace(" ", "_")
        dest = os.path.join(dest_dir, f"{safe_name or 'wallpaper'}_{uuid.uuid4().hex[:8]}.tendies")
        try:
            with open(dest, "wb") as f:
                f.write(data)
            return dest
        except OSError as e:
            self.set_status_text(_tr("Save Failed") + f": {e}")
            return None

    def _device_version(self):
        try:
            return self._window.device_manager.get_current_device_version()
        except Exception:
            return None

    def _resume_previews(self):
        pass

    def _on_preview_reply(self, reply, index, path):
        self._preview_replies = [(r, i, p) for (r, i, p) in self._preview_replies if r is not reply]
        data = bytes(reply.readAll())
        reply.deleteLater()
        if reply.error() == QNetworkReply.NetworkError.OperationCanceledError:
            if index < len(self._visible_wallpapers):
                self._cards_state[index] = "none"
            self._kick_preview_queue()
            return
        if reply.error() != QNetworkReply.NetworkError.NoError or not data:
            self._cards_state[index] = "failed"
            self._kick_preview_queue()
            return
        try:
            with open(path, "wb") as f:
                f.write(data)
        except OSError:
            self._cards_state[index] = "failed"
            self._kick_preview_queue()
            return
        if index < len(self._visible_wallpapers):
            self._model.update_preview_path(index, path)
            self._cards_state[index] = "ready"
        self._kick_preview_queue()

    def _kick_preview_queue(self):
        while self._preview_queue and len(self._preview_replies) < PREVIEW_CONCURRENCY:
            index = self._preview_queue.popleft()
            if self._cards_state.get(index) != "queued":
                continue
            if index >= len(self._visible_wallpapers):
                continue
            wp = self._visible_wallpapers[index]
            local = _local_file(wp.preview_url)
            if local and os.path.isfile(local):
                self._model.update_preview_path(index, local)
                self._cards_state[index] = "ready"
                continue
            path = self._cached_preview_path(wp.preview_url)
            if os.path.exists(path):
                self._model.update_preview_path(index, path)
                self._cards_state[index] = "ready"
                continue
            self._cards_state[index] = "loading"
            reply = self._nam.get(QNetworkRequest(QUrl(wp.preview_url)))
            self._preview_replies.append((reply, index, path))
            reply.finished.connect(lambda r=reply, i=index, p=path: self._on_preview_reply(r, i, p))


class WallpaperDownloaderDialog(QmlPage):
    """Controller owning the downloader view embedded in the bottom card."""

    def __init__(self, window, parent=None):
        self.window = window
        self._card = None
        self._controller = _WallpaperController(self)
        self._model = self._controller.model()
        super().__init__(
            window.ios_pages.qml_engine(),
            "wallpaper_downloader.qml",
            {
                "controller": self._controller,
                "wallpaperModel": self._model,
            },
            parent=parent,
        )

    def open(self):
        dock = getattr(self.window, "bottom_navigation", None)
        card = getattr(dock, "bottom_card", None)
        if card is None:
            self._controller.shutdown()
            return
        self._card = card
        card.show_content(
            QCoreApplication.translate("Nugget", "Download Wallpapers"),
            self.item,
            on_close=self._on_closed,
        )

    def _on_closed(self):
        self._controller.shutdown()
        self._card = None

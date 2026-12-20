"""Wallpaper downloader dialog for the PosterBoard page (QML version).

Renders ``src/gui/qml/wallpaper_downloader.qml`` through a ``QQuickWidget``
hosted in a ``QDialog``, with a Python ``QObject`` controller and a
``QAbstractListModel`` providing the catalog. All catalog/preview/download
logic lives here; the QML file is only the view.
"""
# QML-MIGRATION (host to be rewritten): content is QML; the QtWidgets host/chrome -> QtQuick/QML. See docs/QML_MIGRATION.md.


import collections
import hashlib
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
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import QDialog, QVBoxLayout

from src.gui.theme import ColorThemeManager
from src.tweaks.tweaks import TweakID, tweaks
from src.utils.paths import app_data_dir

CARD_W = 150
CARD_H = 300
PREVIEW_H = 200
CATALOG_TTL = 15 * 60
PREVIEW_CONCURRENCY = 10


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
        self._items = list(items)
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

    def __init__(self, dialog, parent=None):
        super().__init__(parent)
        self._dialog = dialog
        self._window = dialog.window
        self._status_text = QCoreApplication.translate("Nugget", "Loading...")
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
        self._fetch_gen = 0
        self._download_reply = None
        self._download_wallpaper = None

        self._nam = QNetworkAccessManager(self)

        from src.controllers.wallpaper_api import (
            CaPlaygroundSource,
            CowabungaSource,
            cached_preview_path,
            wallpaper_cache_root,
        )
        self._cache_root = wallpaper_cache_root()
        self._sources = {
            "cowabunga": CowabungaSource(),
            "caplayground": CaPlaygroundSource(),
        }
        self._cached_preview_path = cached_preview_path

        self._model = _WallpaperModel(self)
        self._source_id = "all"
        self._category = ""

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

    def model(self):
        return self._model

    # --- slots ---
    @Slot(int)
    def onSourceChanged(self, index):
        if index == 0:
            self._source_id = "all"
        elif index == 1:
            self._source_id = "cowabunga"
        else:
            self._source_id = "caplayground"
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
        self.set_busy(True)
        self.set_status_text(QCoreApplication.translate("Nugget", "Downloading {}...").format(wp.name))
        self.set_progress_visible(True)
        self.set_progress(-1)
        self._download_wallpaper = wp
        self._download_reply = self._nam.get(QNetworkRequest(QUrl(wp.download_url)))
        self._download_reply.downloadProgress.connect(self._on_download_progress)
        self._download_reply.finished.connect(self._on_download_finished)

    @Slot(int)
    def requestPreview(self, index):
        # map visible index -> row in model (same order)
        if index < 0 or index >= len(self._visible_wallpapers):
            return
        # find model row
        # model rows correspond to _visible_wallpapers order
        if index in self._cards_state and self._cards_state[index] != "none":
            return
        path = self._cached_preview_path(self._visible_wallpapers[index].preview_url)
        if os.path.exists(path):
            self._model.update_preview_path(index, path)
            self._cards_state[index] = "ready"
            return
        if len(self._preview_replies) >= PREVIEW_CONCURRENCY:
            self._cards_state[index] = "queued"
            self._preview_queue.append(index)
            return
        self._cards_state[index] = "loading"
        reply = self._nam.get(QNetworkRequest(QUrl(self._visible_wallpapers[index].preview_url)))
        self._preview_replies.append((reply, index, path))
        reply.finished.connect(lambda r=reply, i=index, p=path: self._on_preview_reply(r, i, p))

    @Slot()
    def closeDialog(self):
        self._dialog.accept()

    @Slot()
    def fetch(self):
        self._abort_inflight()
        self._fetch_gen += 1
        gen = self._fetch_gen
        source_id = self._source_id
        category = self._category if source_id == "cowabunga" else ""

        self.set_status_text(QCoreApplication.translate("Nugget", "Loading wallpapers..."))
        self.set_progress_visible(True)
        self.set_progress(-1)
        self._merge_results = {}
        self._catalog_failed = {}
        self._catalog_sources = set()

        targets = []
        if source_id == "all":
            for sid in ("cowabunga", "caplayground"):
                targets.append((sid, "Custom" if sid == "cowabunga" else ""))
        elif source_id in self._sources:
            targets.append((source_id, category))
        else:
            targets.append(("cowabunga", category))

        for sid, cat in targets:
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

        if self._catalog_sources and not self._catalog_replies:
            self._finish_catalog_load()
        elif not self._catalog_sources and not self._catalog_replies:
            self._on_load_failed("; ".join(str(v) for v in self._catalog_failed.values()) or "unknown")

    # --- internals ---
    def _abort_inflight(self):
        self._fetch_gen += 1
        for reply, _ in self._catalog_replies:
            reply.abort()
        self._catalog_replies = []
        self._catalog_sources = set()
        for reply, _, _ in self._preview_replies:
            reply.abort()
        self._preview_replies = []
        self._preview_queue = collections.deque()

    def _read_catalog_cache(self, source_id, category):
        path = os.path.join(self._cache_root, "catalog", f"{source_id}_{self._hash_key(category or '')}.json")
        try:
            if time.time() - os.path.getmtime(path) > CATALOG_TTL:
                return None
            with open(path, "r", encoding="utf-8") as f:
                return self._sources[source_id].parse(f.read())
        except Exception:
            return None

    def _write_catalog_cache(self, source_id, category, raw):
        path = os.path.join(self._cache_root, "catalog", f"{source_id}_{self._hash_key(category or '')}.json")
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(raw)
        except OSError:
            pass

    def _hash_key(self, text):
        return hashlib.md5(text.encode("utf-8")).hexdigest()

    def _request_catalog(self, url, source_id, category, gen):
        reply = self._nam.get(QNetworkRequest(QUrl(url)))
        self._catalog_replies.append((reply, source_id))
        reply.finished.connect(lambda r=reply, s=source_id, c=category, g=gen: self._on_catalog_reply(r, s, c, g))

    def _on_catalog_reply(self, reply, source_id, category, gen):
        if gen != self._fetch_gen:
            reply.deleteLater()
            return
        self._catalog_replies = [(r, s) for (r, s) in self._catalog_replies if r is not reply]
        data = bytes(reply.readAll())
        reply.deleteLater()
        if reply.error() != QNetworkReply.NetworkError.NoError:
            self._catalog_failed[source_id] = reply.errorString()
        else:
            try:
                self._merge_results[source_id] = self._sources[source_id].parse(data)
                self._write_catalog_cache(source_id, category, data.decode("utf-8", "replace"))
                self._catalog_sources.add(source_id)
            except Exception as e:
                self._catalog_failed[source_id] = str(e)
        if self._catalog_replies:
            return
        if self._catalog_sources:
            self._finish_catalog_load()
        else:
            self._on_load_failed("; ".join(str(v) for v in self._catalog_failed.values()) or "unknown")

    def _finish_catalog_load(self):
        self.set_progress_visible(False)
        if not self._merge_results:
            self._on_load_failed("; ".join(str(v) for v in self._catalog_failed.values()) or "unknown")
            return
        if self._source_id == "all":
            wallpapers = self._merge_dedupe()
        else:
            wallpapers = next(iter(self._merge_results.values()))
        self.set_status_text(
            QCoreApplication.translate("Nugget", "{} wallpapers").format(len(wallpapers))
            if wallpapers else QCoreApplication.translate("Nugget", "No wallpapers found"))
        self._all_wallpapers = list(wallpapers)
        self._visible_wallpapers = list(wallpapers)
        self._cards_state = {}
        self._rebuild_model()

    def _merge_dedupe(self):
        seen = set()
        merged = []
        for sid in ("cowabunga", "caplayground"):
            for wp in self._merge_results.get(sid, []):
                key = wp.name.strip().lower()
                if key and key not in seen:
                    seen.add(key)
                    merged.append(wp)
        return merged

    def _on_load_failed(self, message):
        self.set_progress_visible(False)
        self.set_status_text(QCoreApplication.translate("Nugget", "Failed to load wallpapers"))
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.warning(self._dialog, QCoreApplication.translate("Nugget", "Failed to load wallpapers"), message)

    def _rebuild_model(self):
        items = [{"name": w.name, "author": w.author or " ", "preview_path": ""} for w in self._visible_wallpapers]
        self._model.set_items(items)
        self._cards_state = {}

    def _on_download_progress(self, done, total):
        if total > 0:
            self.set_progress(done / total)
        else:
            self.set_progress(-1.0)

    def _on_download_finished(self):
        reply = self._download_reply
        self._download_reply = None
        if reply is None:
            return
        data = bytes(reply.readAll())
        reply.deleteLater()

        self.set_busy(False)
        self.set_progress_visible(False)
        self._resume_previews()

        if reply.error() != QNetworkReply.NetworkError.NoError:
            self.set_status_text(QCoreApplication.translate("Nugget", "Download failed"))
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.warning(self._dialog, QCoreApplication.translate("Nugget", "Download failed"), reply.errorString())
            return

        path = self._save_tendie(data, self._download_wallpaper.name)
        if path is None:
            self.set_status_text(QCoreApplication.translate("Nugget", "Import failed"))
            return

        pb = tweaks[TweakID.PosterBoard]
        try:
            if not pb.add_tendie(path, self._device_version()):
                from PySide6.QtWidgets import QMessageBox
                QMessageBox.warning(
                    self._dialog,
                    QCoreApplication.translate("Nugget", "Import Failed"),
                    QCoreApplication.translate("Nugget", "Could not import wallpaper: you have reached the maximum of 10 descriptors."),
                )
                self.set_status_text(QCoreApplication.translate("Nugget", "Import skipped (limit reached)"))
                return
        except Exception as e:
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.warning(
                self._dialog,
                QCoreApplication.translate("Nugget", "Import Failed"),
                QCoreApplication.translate("Nugget", "Failed to import wallpaper") + f"\n\n{e}",
            )
            self.set_status_text(QCoreApplication.translate("Nugget", "Import failed"))
            return

        pb_page = getattr(self._window, "ios_posterboard", None)
        if pb_page is not None:
            pb_page.refresh_tendies()

        self.set_status_text(QCoreApplication.translate("Nugget", "Imported {}!").format(self._download_wallpaper.name))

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
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.warning(self._dialog, QCoreApplication.translate("Nugget", "Save Failed"), str(e))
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
            path = self._cached_preview_path(self._visible_wallpapers[index].preview_url)
            if os.path.exists(path):
                self._model.update_preview_path(index, path)
                self._cards_state[index] = "ready"
                continue
            self._cards_state[index] = "loading"
            reply = self._nam.get(QNetworkRequest(QUrl(self._visible_wallpapers[index].preview_url)))
            self._preview_replies.append((reply, index, path))
            reply.finished.connect(lambda r=reply, i=index, p=path: self._on_preview_reply(r, i, p))


class WallpaperDownloaderDialog(QDialog):
    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.window = window
        self.setWindowTitle(QCoreApplication.translate("Nugget", "Download Wallpapers"))
        self.setModal(True)
        self.resize(760, 780)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self._quick = QQuickWidget(self)
        self._quick.setResizeMode(QQuickWidget.SizeRootObjectToView)
        layout.addWidget(self._quick)

        self._controller = _WallpaperController(self, self)
        self._model = self._controller.model()

        ctx = self._quick.rootContext()
        c = ColorThemeManager.instance().colors
        ctx.setContextProperty("themeBgElevated", c.bg_elevated)
        ctx.setContextProperty("themeTextSecondary", c.text_secondary)
        ctx.setContextProperty("themeBgSecondary", c.bg_secondary)
        ctx.setContextProperty("themeTextPrimary", c.text_primary)
        ctx.setContextProperty("controller", self._controller)
        ctx.setContextProperty("wallpaperModel", self._model)

        qml_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "qml", "wallpaper_downloader.qml"))
        self._quick.setSource(QUrl.fromLocalFile(qml_path))

        ColorThemeManager.instance().theme_changed.connect(self._retheme)

    def _retheme(self):
        c = ColorThemeManager.instance().colors
        ctx = self._quick.rootContext()
        ctx.setContextProperty("themeBgElevated", c.bg_elevated)
        ctx.setContextProperty("themeTextSecondary", c.text_secondary)
        ctx.setContextProperty("themeBgSecondary", c.bg_secondary)
        ctx.setContextProperty("themeTextPrimary", c.text_primary)

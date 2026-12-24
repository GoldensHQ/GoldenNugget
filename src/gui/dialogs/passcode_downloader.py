"""Passcode theme downloader fed by custom wallpaper sources.

Reads ``content/passcode`` entries from every custom source added in the
Wallpaper Downloader (manifests + local folders, see
:mod:`src.controllers.wallpaper_repo`), shows their previews from
``contents/preview/passcode`` and downloads the chosen ``.passthm`` into the
app data folder. The view is ``src/gui/qml/passcode_downloader.qml`` embedded
in the shared bottom card.
"""

from __future__ import annotations

import collections
import hashlib
import os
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

from src.controllers.wallpaper_repo import (
    RepoError,
    _stem,
    join_ref,
    load_custom_sources,
    parse_remote_manifest,
    read_local_repo,
    resolve_ref,
    source_label,
)
from src.gui.qml_support import QmlPage
from src.tweaks.passcode_theme import PasscodeThemeError, parse_passthm
from src.utils.paths import app_data_dir, cache_dir

PREVIEW_CONCURRENCY = 4


def _tr(text):
    return QCoreApplication.translate("Nugget", text)


def _local_file(url: str):
    if not url:
        return None
    if url.startswith("file://"):
        path = QUrl(url).toLocalFile()
        return path or None
    if os.path.isabs(url) and os.path.isfile(url):
        return url
    return None


class _PasscodeModel(QAbstractListModel):
    PreviewPathRole = Qt.UserRole + 1
    NameRole = Qt.UserRole + 2
    AuthorRole = Qt.UserRole + 3
    SourceRole = Qt.UserRole + 4

    def __init__(self, parent=None):
        super().__init__(parent)
        self._items = []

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
        if role == self.SourceRole:
            return item.get("source", "")
        return None

    def roleNames(self):
        return {
            self.PreviewPathRole: b"previewPath",
            self.NameRole: b"name",
            self.AuthorRole: b"author",
            self.SourceRole: b"source",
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


class _PasscodeDownloadController(QObject):
    statusTextChanged = Signal(str)
    busyChanged = Signal(bool)

    def __init__(self, dialog, parent=None):
        super().__init__(parent)
        self._dialog = dialog
        self._window = dialog.window
        self._status_text = _tr("Loading passcode themes...")
        self._busy = False
        self._items = []  # dicts: name, author, source, preview_url, download_url
        self._collected = []
        self._cards_state = {}
        self._preview_replies = []
        self._preview_queue = collections.deque()
        self._catalog_replies = []
        self._pending_manifests = 0
        self._errors = []
        self._download_reply = None
        self._download_item = None
        self._local_download_path = None
        self._gen = 0
        self._nam = QNetworkAccessManager(self)
        self._model = _PasscodeModel(self)
        self._preview_root = os.path.join(str(cache_dir()), "passcode_previews")
        os.makedirs(self._preview_root, exist_ok=True)
        QTimer.singleShot(0, self.fetch)

    # --- properties ---
    def get_status_text(self):
        return self._status_text

    def set_status_text(self, value):
        if value != self._status_text:
            self._status_text = value
            self.statusTextChanged.emit(value)

    statusText = Property(str, get_status_text, set_status_text, notify=statusTextChanged)

    def get_busy(self):
        return self._busy

    def set_busy(self, value):
        if value != self._busy:
            self._busy = value
            self.busyChanged.emit(value)

    busy = Property(bool, get_busy, set_busy, notify=busyChanged)

    def model(self):
        return self._model

    # --- catalog ---
    @Slot()
    def fetch(self):
        self._abort_inflight()
        self._gen += 1
        gen = self._gen
        self._items = []
        self._collected = []
        self._cards_state = {}
        self._errors = []
        self._pending_manifests = 0
        self._model.set_items([])
        self.set_status_text(_tr("Loading passcode themes..."))

        sources = []
        for stored in load_custom_sources():
            try:
                ref = resolve_ref(stored["url"])
            except RepoError:
                continue
            sources.append((stored, ref))
        if not sources:
            self.set_status_text(_tr(
                "No sources yet. Add a Wallpaper Source in the Wallpaper Downloader first."))
            return

        for stored, ref in sources:
            if ref.kind == "local":
                try:
                    manifest = read_local_repo(ref)
                except Exception as error:
                    self._errors.append(str(error))
                    continue
                self._collected.extend(self._entries_from_manifest(
                    stored, ref, manifest, local=True))
                continue
            self._pending_manifests += 1
            reply = self._nam.get(QNetworkRequest(QUrl(ref.manifest_url)))
            self._catalog_replies.append(reply)
            reply.finished.connect(
                lambda r=reply, s=stored, rf=ref, g=gen:
                self._on_manifest_reply(r, s, rf, g))
        if self._pending_manifests == 0:
            self._finish_load(gen)

    def _entries_from_manifest(self, stored, ref, manifest, *, local):
        label = source_label(stored)
        items = []
        for entry in manifest.passcodes:
            name = entry.name or _stem(entry.file)
            author = entry.author or manifest.author
            preview_url = ""
            if entry.preview:
                preview_loc = join_ref(ref, entry.preview)
                if local:
                    if os.path.isfile(preview_loc):
                        preview_url = QUrl.fromLocalFile(preview_loc).toString()
                else:
                    preview_url = preview_loc
            download_loc = join_ref(ref, entry.file)
            if local:
                if not os.path.isfile(download_loc):
                    continue
                download_url = QUrl.fromLocalFile(download_loc).toString()
            else:
                download_url = download_loc
            items.append({
                "name": name,
                "author": author or " ",
                "source": label,
                "preview_url": preview_url,
                "download_url": download_url,
            })
        return items

    def _on_manifest_reply(self, reply, stored, ref, gen):
        if gen != self._gen:
            reply.deleteLater()
            return
        self._catalog_replies = [r for r in self._catalog_replies if r is not reply]
        data = bytes(reply.readAll())
        error = reply.error()
        error_string = reply.errorString()
        reply.deleteLater()
        if error != QNetworkReply.NetworkError.NoError:
            self._errors.append(error_string)
        else:
            try:
                manifest = parse_remote_manifest(data, ref)
                self._collected.extend(self._entries_from_manifest(
                    stored, ref, manifest, local=False))
            except Exception as exc:
                self._errors.append(str(exc))
        self._pending_manifests -= 1
        if self._pending_manifests <= 0 and not self._catalog_replies:
            self._finish_load(gen)

    def _finish_load(self, gen):
        if gen != self._gen:
            return
        self._items = list(self._collected)
        self._cards_state = {}
        self._model.set_items([
            {
                "name": item["name"],
                "author": item["author"],
                "source": item["source"],
                "preview_path": "",
            }
            for item in self._items
        ])
        if self._items:
            self.set_status_text(_tr("{} passcode themes").format(len(self._items)))
        else:
            message = _tr("No passcode themes found")
            if self._errors:
                message += ": " + "; ".join(self._errors)
            self.set_status_text(message)

    # --- previews ---
    @Slot(int)
    def requestPreview(self, index):
        if index < 0 or index >= len(self._items):
            return
        if index in self._cards_state and self._cards_state[index] != "none":
            return
        item = self._items[index]
        local = _local_file(item["preview_url"])
        if local and os.path.isfile(local):
            self._model.update_preview_path(index, local)
            self._cards_state[index] = "ready"
            return
        if not item["preview_url"]:
            self._cards_state[index] = "failed"
            return
        path = os.path.join(
            self._preview_root,
            hashlib.md5(item["preview_url"].encode("utf-8")).hexdigest() + ".img")
        if os.path.exists(path):
            self._model.update_preview_path(index, path)
            self._cards_state[index] = "ready"
            return
        if len(self._preview_replies) >= PREVIEW_CONCURRENCY:
            self._cards_state[index] = "queued"
            self._preview_queue.append(index)
            return
        self._start_preview(index, item["preview_url"], path)

    def _start_preview(self, index, url, path):
        self._cards_state[index] = "loading"
        reply = self._nam.get(QNetworkRequest(QUrl(url)))
        self._preview_replies.append((reply, index, path))
        reply.finished.connect(
            lambda r=reply, i=index, p=path: self._on_preview_reply(r, i, p))

    def _on_preview_reply(self, reply, index, path):
        self._preview_replies = [
            (r, i, p) for (r, i, p) in self._preview_replies if r is not reply]
        data = bytes(reply.readAll())
        error = reply.error()
        reply.deleteLater()
        if error != QNetworkReply.NetworkError.NoError or not data:
            if 0 <= index < len(self._items):
                self._cards_state[index] = "failed"
            self._kick_preview_queue()
            return
        try:
            with open(path, "wb") as handle:
                handle.write(data)
        except OSError:
            if 0 <= index < len(self._items):
                self._cards_state[index] = "failed"
            self._kick_preview_queue()
            return
        if 0 <= index < len(self._items):
            self._model.update_preview_path(index, path)
            self._cards_state[index] = "ready"
        self._kick_preview_queue()

    def _kick_preview_queue(self):
        while self._preview_queue and len(self._preview_replies) < PREVIEW_CONCURRENCY:
            index = self._preview_queue.popleft()
            if self._cards_state.get(index) != "queued":
                continue
            if index >= len(self._items):
                continue
            item = self._items[index]
            path = os.path.join(
                self._preview_root,
                hashlib.md5(item["preview_url"].encode("utf-8")).hexdigest() + ".img")
            if os.path.exists(path):
                self._model.update_preview_path(index, path)
                self._cards_state[index] = "ready"
                continue
            self._start_preview(index, item["preview_url"], path)

    # --- download ---
    @Slot(int)
    def themeClicked(self, index):
        if self._busy:
            return
        if index < 0 or index >= len(self._items):
            return
        item = self._items[index]
        self._download_item = item
        self.set_busy(True)
        self.set_status_text(_tr("Downloading {}...").format(item["name"]))
        local = _local_file(item["download_url"])
        if local and os.path.isfile(local):
            self._local_download_path = local
            QTimer.singleShot(0, self._on_local_download)
            return
        self._download_reply = self._nam.get(
            QNetworkRequest(QUrl(item["download_url"])))
        self._download_reply.finished.connect(self._on_download_finished)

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
        item = self._download_item
        self._download_item = None
        if error is not None:
            self.set_status_text(_tr("Download failed") + f": {error}")
            return
        if item is None:
            return
        dest_dir = os.path.join(str(app_data_dir()), "downloaded_passcode_themes")
        try:
            os.makedirs(dest_dir, exist_ok=True)
            safe_name = "".join(
                c for c in item["name"] if c.isalnum() or c in (" ", "-", "_")
            ).strip().replace(" ", "_")
            dest = os.path.join(
                dest_dir,
                f"{safe_name or 'theme'}_{uuid.uuid4().hex[:8]}.passthm")
            with open(dest, "wb") as handle:
                handle.write(data)
        except OSError as exc:
            self.set_status_text(_tr("Save Failed") + f": {exc}")
            return
        try:
            parse_passthm(dest)
        except (PasscodeThemeError, OSError) as exc:
            try:
                os.remove(dest)
            except OSError:
                pass
            self.set_status_text(_tr("Invalid theme") + f": {exc}")
            return
        self.set_status_text(_tr("Imported {}!").format(item["name"]))
        self._dialog.on_theme_picked(dest)

    def shutdown(self):
        self._abort_inflight()
        if self._download_reply is not None:
            self._download_reply.abort()
            self._download_reply = None
        self._download_item = None
        self._local_download_path = None

    def _abort_inflight(self):
        self._gen += 1
        for reply in self._catalog_replies:
            reply.abort()
        self._catalog_replies = []
        self._pending_manifests = 0
        for reply, _, _ in self._preview_replies:
            reply.abort()
        self._preview_replies = []
        self._preview_queue = collections.deque()


class PasscodeDownloaderDialog(QmlPage):
    """Browse passcode themes from custom sources in the bottom card."""

    def __init__(self, window, on_picked, parent=None):
        self.window = window
        self._on_picked = on_picked
        self._card = None
        self._controller = _PasscodeDownloadController(self)
        self._model = self._controller.model()
        super().__init__(
            window.ios_pages.qml_engine(),
            "passcode_downloader.qml",
            {
                "controller": self._controller,
                "themeModel": self._model,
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
            _tr("Download Passcode Themes"),
            self.item,
            on_close=self._on_closed,
        )

    def on_theme_picked(self, path):
        callback = self._on_picked
        self._on_picked = None
        if callback is not None:
            callback(path)
        if self._card is not None:
            self._card.hide_card()

    def _on_closed(self):
        self._controller.shutdown()
        self._card = None

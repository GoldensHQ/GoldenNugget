"""Online icon-pack downloader dialog for the Icon Themes page.

Port of Cowabunga's ``CowabungaAPI`` + ``ThemesExploreView``: fetches
``icon-themes.json`` from the leminlimez/Cowabunga-explore-repo, shows the
available packs with previews, and downloads + imports the chosen one into
the ``IconThemesTweak`` immediately (so it shows on the page ready for Apply),
exactly like the wallpaper downloader does for ``.tendies``.

All network traffic runs through ``QNetworkAccessManager`` so the UI stays
responsive and there are no background ``QThread`` lifetime issues.
"""


import os
import tempfile
from collections import deque

from PySide6.QtCore import (
    Property,
    QCoreApplication,
    QObject,
    QSize,
    QUrl,
    Signal,
    Slot,
)
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtNetwork import (
    QNetworkAccessManager,
    QNetworkDiskCache,
    QNetworkReply,
    QNetworkRequest,
)
from PySide6.QtQuick import QQuickImageProvider

from src.controllers.icon_themes_api import catalog_url, parse_catalog
from src.gui.dialogs.confirmation import ask_confirmation
from src.gui.qml_support import QmlWindow
from src.tweaks.tweaks import TweakID, tweaks
from src.utils.paths import cache_dir


# preview downloads run a few at a time so long grids can't pile up requests
PREVIEW_CONCURRENCY = 4


class _PackPreviewProvider(QQuickImageProvider):
    """``image://packpreview/<index>`` serves downloaded pack previews."""

    def __init__(self):
        super().__init__(QQuickImageProvider.Image)
        self._images = {}
        self._versions = {}

    def set(self, key, pixmap) -> str:
        self._images[key] = pixmap.toImage()
        self._versions[key] = self._versions.get(key, 0) + 1
        return f"image://packpreview/{key}?v={self._versions[key]}"

    def requestImage(self, image_id, size, requested_size=None):
        key = str(image_id).split("?", 1)[0]
        image = self._images.get(key, QImage())
        if isinstance(size, QSize):
            size.setWidth(image.width())
            size.setHeight(image.height())
        return image


class _PackController(QObject):
    changed = Signal()

    def __init__(self, dialog, parent=None):
        super().__init__(parent)
        self._dialog = dialog
        self._status = QCoreApplication.translate("Nugget", "Loading icon packs...")
        self._close_text = QCoreApplication.translate("Nugget", "Close")

    @Property("QVariantList", notify=changed)
    def themes(self):
        return self._dialog._theme_rows()

    @Property(str, notify=changed)
    def statusText(self):
        return self._status

    @Property(str, notify=changed)
    def closeText(self):
        return self._close_text

    def set_status(self, text: str) -> None:
        self._status = text
        self.changed.emit()

    def notify(self) -> None:
        self.changed.emit()

    @Slot(int, int)
    def updateVisible(self, first, last):
        self._dialog._update_visible(first, last)

    @Slot(int)
    def choose(self, index):
        self._dialog._on_card_click(index)

    @Slot()
    def close(self):
        self._dialog.accept()


class IconPackDownloaderDialog(QmlWindow):
    """Browse + download icon packs from the Cowabunga explore repo."""

    def __init__(self, parent=None):
        self._provider = _PackPreviewProvider()
        self._controller = _PackController(self)
        self._themes = []
        self._preview_sources = {}
        self._preview_loaded = set()
        self._preview_requested = set()
        self._preview_queue = deque()
        self._preview_replies = []
        self._download_file = None
        self._download_error = None
        self._download_reply = None
        self._downloading_theme = None
        self._downloading = False
        super().__init__(
            "icon_pack_downloader.qml",
            {"packController": self._controller},
            parent=parent,
            title=QCoreApplication.translate("Nugget", "Download Icon Packs"),
            modal=True,
            size=(760, 560),
            clear_color="bg_primary",
            image_providers={"packpreview": self._provider},
        )
        # themes that got imported by this dialog session
        self.added_bundle_ids: list[str] = []
        self._nam = QNetworkAccessManager(self)
        cache = QNetworkDiskCache(self._nam)
        cache.setCacheDirectory(str(cache_dir() / "icon_previews"))
        cache.setMaximumCacheSize(64 * 1024 * 1024)
        self._nam.setCache(cache)
        self._catalog_reply = None
        self._fetch_catalog()

    def _retheme(self):
        self.apply_theme()

    def _set_status(self, text: str) -> None:
        self._controller.set_status(text)

    def _theme_rows(self):
        loading = QCoreApplication.translate("Nugget", "Loading...")
        rows = []
        for index, theme in enumerate(self._themes):
            meta = " · ".join(part for part in (theme.author, theme.version) if part)
            rows.append({
                "name": theme.name,
                "meta": meta or " ",
                "description": theme.description or "",
                "previewSource": self._preview_sources.get(index, ""),
                "loadingText": loading,
            })
        return rows

    # --- catalog ---

    def _fetch_catalog(self):
        url = QUrl(catalog_url())
        self._catalog_reply = self._nam.get(QNetworkRequest(url))
        self._catalog_reply.finished.connect(self._on_catalog_reply)

    def _on_catalog_reply(self):
        reply = self._catalog_reply
        self._catalog_reply = None
        if reply is None:
            return
        data = bytes(reply.readAll())
        err = reply.error()
        reply.deleteLater()
        if err != QNetworkReply.NetworkError.NoError or not data:
            self._set_status(QCoreApplication.translate(
                "Nugget",
                "Could not load icon packs.\nCheck your internet connection and try again."))
            return
        try:
            themes = parse_catalog(data)
        except Exception as e:
            self._set_status(QCoreApplication.translate(
                "Nugget", "Could not load icon packs: {0}").format(e))
            return
        self._set_status(QCoreApplication.translate(
            "Nugget", "{0} icon packs available — tap one to download it.").format(len(themes)))
        self._populate(themes)

    def _populate(self, themes):
        self._themes = list(themes)
        self._preview_queue.clear()
        self._preview_sources.clear()
        self._preview_loaded.clear()
        self._preview_requested.clear()
        for reply, _index in list(self._preview_replies):
            reply.abort()
        self._preview_replies.clear()
        self._controller.notify()

    # --- previews ---

    def _update_visible(self, first, last):
        if not self._themes:
            return
        wanted = set(range(max(0, first), min(len(self._themes), last + 1)))
        self._preview_queue = deque(
            index for index in self._preview_queue if index in wanted)
        for reply, index in list(self._preview_replies):
            if index not in wanted:
                self._preview_replies.remove((reply, index))
                self._preview_requested.discard(index)
                reply.abort()
                reply.deleteLater()
        for index in sorted(wanted):
            if index in self._preview_loaded or index in self._preview_requested:
                continue
            self._preview_requested.add(index)
            self._preview_queue.append(index)
        self._drain_preview_queue()

    def _drain_preview_queue(self):
        while self._preview_queue and len(self._preview_replies) < PREVIEW_CONCURRENCY:
            index = self._preview_queue.popleft()
            if index >= len(self._themes) or index in self._preview_loaded:
                self._preview_requested.discard(index)
                continue
            theme = self._themes[index]
            request = QNetworkRequest(QUrl(theme.preview_url))
            request.setAttribute(QNetworkRequest.Attribute.CacheLoadControlAttribute,
                                 QNetworkRequest.CacheLoadControl.PreferCache)
            reply = self._nam.get(request)
            self._preview_replies.append((reply, index))
            reply.finished.connect(
                lambda r=reply, i=index: self._on_preview_reply(r, i))

    def _on_preview_reply(self, reply, index):
        if (reply, index) in self._preview_replies:
            self._preview_replies.remove((reply, index))
        data = bytes(reply.readAll())
        reply.deleteLater()
        pixmap = QPixmap()
        if data and pixmap.loadFromData(data):
            self._preview_loaded.add(index)
            self._preview_sources[index] = self._provider.set(index, pixmap)
            self._controller.notify()
        else:
            self._preview_requested.discard(index)
        self._drain_preview_queue()

    # --- download + import ---

    def _on_card_click(self, index):
        if self._downloading or not 0 <= index < len(self._themes):
            return
        theme = self._themes[index]
        confirmed = ask_confirmation(
            self,
            QCoreApplication.translate("Nugget", "Download Icon Pack"),
            QCoreApplication.translate("Nugget", "{0}\n\nAuthor: {1}").format(
                theme.description or QCoreApplication.translate(
                    "Nugget", "Add this pack to your icon theme collection."),
                theme.author or QCoreApplication.translate("Nugget", "Unknown")),
            confirm_text=QCoreApplication.translate("Nugget", "Download"),
            icon=":/icon/brush.svg", subject=theme.name)
        if not confirmed:
            return
        self._download_theme(theme)

    def _download_theme(self, theme):
        self._downloading = True
        self._downloading_theme = theme
        self._set_status(QCoreApplication.translate(
            "Nugget", "Downloading \"{0}\"...").format(theme.name))
        self._download_error = None
        self._download_file = tempfile.NamedTemporaryFile(prefix="icontheme_dl_", suffix=".zip", delete=False)
        self._download_reply = self._nam.get(QNetworkRequest(QUrl(theme.download_url)))
        self._download_reply.readyRead.connect(self._drain_download)
        self._download_reply.finished.connect(self._on_download_reply)

    def _drain_download(self):
        if self._download_reply is None or self._download_file is None:
            return
        try:
            self._download_file.write(bytes(self._download_reply.readAll()))
        except OSError as error:
            self._download_error = error
            self._download_reply.abort()

    def _on_download_reply(self):
        reply = self._download_reply
        if reply is None:
            return
        self._drain_download()
        self._download_reply = None
        output, self._download_file = self._download_file, None
        theme, self._downloading_theme = self._downloading_theme, None
        error = reply.error()
        reply.deleteLater()
        self._downloading = False
        if output is None:
            return
        path = output.name
        try:
            output.close()
            if error != QNetworkReply.NetworkError.NoError or self._download_error is not None:
                raise self._download_error or RuntimeError("Download failed")
            from src.gui.dialogs.file_task import run_file_task
            tweak = tweaks[TweakID.IconThemes]
            added, skipped = run_file_task(self,
                QCoreApplication.translate("Nugget", "Import Icon Pack"),
                lambda: tweak.import_pack_zip(path, theme_name=theme.name if theme else None))
            if added == 0:
                raise RuntimeError("no icons found in archive")
            tweak.set_enabled(True)
        except Exception as exc:
            self._set_status(QCoreApplication.translate(
                "Nugget", "Could not import \"{0}\": {1}").format(theme.name if theme else "", exc))
            return
        finally:
            try:
                os.remove(path)
            except FileNotFoundError:
                pass
        self.added_bundle_ids.extend([theme.name] * added)
        msg = QCoreApplication.translate("Nugget", "Imported {0} icons from \"{1}\".").format(added, theme.name if theme else "")
        if skipped:
            msg += " " + QCoreApplication.translate("Nugget", "({0} bundles skipped — missing icon files).").format(len(skipped))
        self._set_status(msg)

    def done(self, result):
        if self._download_reply is not None:
            self._download_error = RuntimeError("Download cancelled")
            self._download_reply.abort()
        for reply, _index in list(self._preview_replies):
            reply.abort()
        self._preview_replies.clear()
        super().done(result)

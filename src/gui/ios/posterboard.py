"""PosterBoard page: tendies, video loop and preferences.

The whole page chrome and the three tabs are drawn by QML
(``src/gui/qml/posterboard_page.qml``): the tendies list
(``posterboard_tendies.qml``), the video-loop form
(``posterboard_video.qml``) and the preferences tab
(``posterboard_prefs.qml``, sharing ``control_list.qml``). This module keeps
the behavior: the wallpaper store, conversion preferences, package validation,
previews, imports/exports and the preference rows. The Reset PosterBoard dialog
is ``posterboard_reset_dialog.qml`` on a top-level
:class:`~src.gui.qml_support.QmlWindow`; only native file/message prompts stay
QtWidgets.
"""

import os

from PySide6.QtCore import (
    Property,
    QCoreApplication,
    QObject,
    Qt,
    QUrl,
    Signal,
    Slot,
)
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import QFileDialog, QMessageBox

from src.gui.ios.control_model import ControlIconProvider
from src.gui.ios.posterboard_prefs_qml import PosterPrefsContent
from src.gui.ios.posterboard_qml import (
    TendieIconProvider,
    TendieItem,
    TendieListModel,
)
from src.gui.liquid.controls import PAGE_BOTTOM_INSET
from src.gui.qml_support import QmlPage, QmlWindow
from src.tweaks.tweaks import TweakID, tweaks


def _tr(text: str) -> str:
    return QCoreApplication.translate("Nugget", text)


class _PosterboardPageController(QObject):
    """Tab selection and the page-level action of the QML tab bar."""

    changed = Signal()

    def __init__(self, page):
        super().__init__()
        self._page = page
        self._tab = 0

    @Property(int, notify=changed)
    def tabIndex(self):
        return self._tab

    @Slot(int)
    def setTab(self, index: int) -> None:
        index = max(0, min(2, int(index)))
        if index == self._tab:
            return
        self._tab = index
        if index == 2:
            # The fields mirror tweak state that other pages can change.
            self._page.preferences_page.rebuild()
        elif index == 1:
            self._page._update_video_labels()
        self.changed.emit()

    @Slot()
    def checkPackage(self) -> None:
        self._page._choose_package_to_validate()


class _VideoController(QObject):
    """QML-facing state of the video-loop form."""

    changed = Signal()

    def __init__(self, page):
        super().__init__()
        self._page = page
        self._thumb = ""
        self._video = ""
        self._loop = False
        self._reverse = False
        self._foreground = False
        self._calc = 0
        self.refresh(notify=False)

    def refresh(self, notify: bool = True) -> None:
        pb = tweaks[TweakID.PosterBoard]
        self._thumb = pb.videoThumbnail or ""
        self._video = pb.videoFile or ""
        self._loop = bool(pb.loop_video)
        self._reverse = bool(pb.reverse_video)
        self._foreground = bool(pb.use_foreground)
        self._calc = 0 if pb.calculationMode == "linear" else 1
        if notify:
            self.changed.emit()

    # ---------- properties ----------

    @Property(str, notify=changed)
    def thumbText(self):
        return self._thumb or _tr("Choose Freeze Frame (.HEIC)")

    @Property(str, notify=changed)
    def videoText(self):
        return self._video or _tr("Choose Video")

    @Property(bool, notify=changed)
    def loop(self):
        return self._loop

    @Property(bool, notify=changed)
    def reverse(self):
        return self._reverse

    @Property(bool, notify=changed)
    def foreground(self):
        return self._foreground

    @Property(bool, notify=changed)
    def reverseVisible(self):
        return self._loop

    @Property(bool, notify=changed)
    def foregroundVisible(self):
        return self._loop

    @Property(int, notify=changed)
    def calcIndex(self):
        return self._calc

    # ---------- actions from QML ----------

    @Slot()
    def chooseThumb(self) -> None:
        self._page.on_choose_thumb_clicked()

    @Slot()
    def chooseVideo(self) -> None:
        self._page.on_choose_video_clicked()

    @Slot(bool)
    def setLoop(self, checked: bool) -> None:
        self._page.on_loop_toggled(checked)
        self.refresh()

    @Slot(bool)
    def setReverse(self, checked: bool) -> None:
        self._page.on_reverse_toggled(checked)
        self.refresh()

    @Slot(bool)
    def setForeground(self, checked: bool) -> None:
        self._page.on_foreground_toggled(checked)
        self.refresh()

    @Slot(int)
    def setCalcMode(self, index: int) -> None:
        self._page.on_calc_mode_selected(index)
        self.refresh()

    @Slot()
    def exportVideo(self) -> None:
        self._page.on_export_video_clicked()

    @Slot()
    def discover(self) -> None:
        self._page.on_discover_wallpapers()

    @Slot()
    def help(self) -> None:
        self._page.on_help()


class _ResetDialogController(QObject):
    """Checkbox state of the Reset PosterBoard dialog."""

    changed = Signal()

    def __init__(self):
        super().__init__()
        self._dialog = None
        self._full = False
        self._collections = True
        self._suggested = True
        self._gallery = True

    @Property(bool, notify=changed)
    def full(self):
        return self._full

    @Property(bool, notify=changed)
    def collections(self):
        return self._collections

    @Property(bool, notify=changed)
    def suggested(self):
        return self._suggested

    @Property(bool, notify=changed)
    def gallery(self):
        return self._gallery

    @Slot(bool)
    def setFull(self, checked: bool) -> None:
        self._full = bool(checked)
        self.changed.emit()

    @Slot(bool)
    def setCollections(self, checked: bool) -> None:
        self._collections = bool(checked)
        self.changed.emit()

    @Slot(bool)
    def setSuggested(self, checked: bool) -> None:
        self._suggested = bool(checked)
        self.changed.emit()

    @Slot(bool)
    def setGallery(self, checked: bool) -> None:
        self._gallery = bool(checked)
        self.changed.emit()

    @Slot()
    def accept(self) -> None:
        if self._dialog is not None:
            self._dialog.done(1)

    @Slot()
    def cancel(self) -> None:
        if self._dialog is not None:
            self._dialog.done(0)


class _ResetDialog(QmlWindow):
    """Choose what a PosterBoard reset clears."""

    def __init__(self, parent=None):
        self._controller = _ResetDialogController()
        super().__init__(
            "posterboard_reset_dialog.qml",
            {
                "dialogController": self._controller,
                "texts": {
                    "title": _tr("Reset PosterBoard"),
                    "description": _tr(
                        "Select what to reset. This is useful if PosterBoard is behaving "
                        "strangely or the database is corrupted (malformed) after a restore."),
                    "full": _tr("Full Reset (empty database, wipe everything)"),
                    "collections": _tr("Collections"),
                    "suggested": _tr("Suggested Photos"),
                    "gallery": _tr("Gallery Cache"),
                    "cancel": _tr("Cancel"),
                    "reset": _tr("Reset"),
                },
            },
            parent=parent,
            title=_tr("Reset PosterBoard"),
            size=(440, 470),
            clear_color="bg_primary",
        )
        self._controller._dialog = self
        self.setMinimumWidth(350)

    @property
    def full_reset(self) -> bool:
        return self._controller.full

    @property
    def reset_collections(self) -> bool:
        return self._controller.collections

    @property
    def reset_suggested(self) -> bool:
        return self._controller.suggested

    @property
    def reset_gallery(self) -> bool:
        return self._controller.gallery


class PosterboardPreferencesPage(QObject):
    """Preferences tab: search, filter and the shared QML control list."""

    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.window = window
        self.content = PosterPrefsContent(window, self)

    def prepare_content(self, *, finish=True):
        self.content.prepare_content(finish=finish)

    def rebuild(self):
        self.content.rebuild()

    def _retheme(self):
        self.content._retheme()


class IOSPosterboardPage(QmlPage):
    def __init__(self, window, parent=None):
        self.window = window
        self._icon_version = 0
        self._preview_pending = set()
        self._tendie_preview_replies = []

        self.tendie_model = TendieListModel(self)
        self.preferences_page = PosterboardPreferencesPage(window)
        self._page_controller = _PosterboardPageController(self)
        self._video_controller = _VideoController(self)

        super().__init__(
            window.ios_pages.qml_engine(),
            "posterboard_page.qml",
            {
                "tendieModel": self.tendie_model,
                "prefsModel": self.preferences_page.content.model,
                "prefsController": self.preferences_page.content,
                # posterboard_prefs.qml loads the shared control_list.qml.
                "controlModel": self.preferences_page.content.model,
                "pageController": self._page_controller,
                "videoController": self._video_controller,
                "iconVersion": self._icon_version,
                # Shared by posterboard_tendies.qml and control_list.qml.
                "downloadTitle": _tr("Download Wallpapers"),
                "downloadSubtitle": _tr(
                    "Browse and import wallpapers from Cowabunga and CaPlayground"),
                "importTitle": _tr("Import Files (.tendies)"),
                "importSubtitle": _tr("Add a wallpaper loop from a .tendies file"),
                "convertLabel": _tr("Convert"),
                "checkLabel": _tr("Check"),
                "emptyHint": "",
                "guideTitle": "",
                "guideDescription": "",
                "guideFavorite": "",
                "guideCautions": "",
                "guideEnabled": "",
                "guideDisabled": "",
                "bottomInset": PAGE_BOTTOM_INSET,
                "texts": {
                    "tendies": _tr("Tendies"),
                    "video": _tr("Video"),
                    "preferences": _tr("Preferences"),
                    "checkPackage": _tr("Check Package…"),
                    "thumbnail": _tr("Thumbnail"),
                    "videoFile": _tr("Video"),
                    "options": _tr("Options"),
                    "loop": _tr("Loop (use CoreAnimation method)"),
                    "reverse": _tr("Reverse on Loop"),
                    "foreground": _tr("Make Foreground (hides clock)"),
                    "calcMode": _tr("Calculation Mode"),
                    "linear": _tr("Linear"),
                    "discrete": _tr("Discrete"),
                    "exportVideo": _tr("Export Video Loop (.tendies)"),
                    "discover": _tr("Discover Wallpapers"),
                    "help": _tr("Help"),
                    "search": _tr("Search tweaks…"),
                    "all": _tr("All"),
                    "used": _tr("Used"),
                    "unused": _tr("Unused"),
                    "tweakFilter": _tr("Tweak filter"),
                },
            },
            parent=parent,
            clear_color="bg_primary",
            image_providers={
                "pbwall": TendieIconProvider(),
                "tweakicon": ControlIconProvider(),
            },
        )
        self.setObjectName("iosContainer")

        self._tendie_nam = QNetworkAccessManager(self)
        self._retheme()
        self.refresh_tendies()

    def on_shown(self):
        super().on_shown()
        # Device changes alter the Convert switch and the cached thumbnails.
        self.refresh_tendies()

    def prepare_content(self, *, finish=True):
        self.preferences_page.prepare_content(finish=finish)

    def _retheme(self):
        self.apply_theme()
        self.bump_icons()
        self._video_controller.refresh()

    # ---------- tendies ----------

    def _conversion_supported(self) -> bool:
        try:
            version = self.window.device_manager.get_current_device_version()
        except Exception:
            version = ""
        return tweaks[TweakID.PosterBoard]._legacy_convert_supported(version)

    def tendie_caption(self, tendie) -> str:
        posterboard = tweaks[TweakID.PosterBoard]
        if not posterboard.tendie_needs_conversion(tendie):
            return _tr("Modern format")
        if self._conversion_supported() and posterboard.tendie_convert_enabled(tendie):
            return _tr("Converts to the modern format")
        return _tr("Installs as is")

    def tendie_convert_visible(self, tendie) -> bool:
        posterboard = tweaks[TweakID.PosterBoard]
        return (posterboard.tendie_needs_conversion(tendie)
                and self._conversion_supported())

    def on_tendie_convert(self, item, checked: bool):
        tweaks[TweakID.PosterBoard].set_tendie_convert(item.tendie, checked)

    def _tendie_items(self) -> list:
        posterboard = tweaks[TweakID.PosterBoard]
        items = []
        for tendie in posterboard.tendies:
            self._ensure_tendie_preview(tendie.name)
            items.append(TendieItem(
                tendie,
                name=tendie.name.replace(".tendies", ""),
                caption=self.tendie_caption(tendie),
                convert_visible=self.tendie_convert_visible(tendie),
                convert_checked=posterboard.tendie_convert_enabled(tendie)))
        return items

    def refresh_tendies(self):
        self.tendie_model.set_items(self._tendie_items())
        self.bump_icons()

    def bump_icons(self) -> None:
        """Drop the image providers' URL cache after previews or theme change."""
        self._icon_version += 1
        self.set_property("iconVersion", self._icon_version)

    def _ensure_tendie_preview(self, name):
        """Fetch the wallpaper's preview into the shared cache, once."""
        try:
            from src.controllers.wallpaper_api import (
                cached_preview_path,
                find_wallpaper_by_name,
            )
            wallpaper = find_wallpaper_by_name(name)
        except Exception:
            return
        if wallpaper is None:
            return
        path = cached_preview_path(wallpaper.preview_url)
        if os.path.exists(path) or path in self._preview_pending:
            return
        self._preview_pending.add(path)
        reply = self._tendie_nam.get(QNetworkRequest(QUrl(wallpaper.preview_url)))
        self._tendie_preview_replies.append((reply, path))
        reply.finished.connect(
            lambda r=reply, p=path: self._on_tendie_preview(r, p))

    def _on_tendie_preview(self, reply, path):
        self._tendie_preview_replies = [
            (r, p) for (r, p) in self._tendie_preview_replies if r is not reply]
        self._preview_pending.discard(path)
        data = bytes(reply.readAll())
        reply.deleteLater()
        if reply.error() != QNetworkReply.NetworkError.NoError or not data:
            return
        try:
            with open(path, "wb") as f:
                f.write(data)
        except OSError:
            return
        self.bump_icons()

    def _delete_tendie(self, tendie):
        if tendie in tweaks[TweakID.PosterBoard].tendies:
            tweaks[TweakID.PosterBoard].tendies.remove(tendie)
        self.refresh_tendies()

    def _show_tendie_preview(self, tendie):
        from src.gui.dialogs.tendie_preview_dialog import TendiePreviewDialog
        TendiePreviewDialog(tendie, self.window).exec()

    def show_add_tendies_dialog(self):
        from zipfile import BadZipFile

        selected_files, _ = QFileDialog.getOpenFileNames(
            self.window, _tr("Select PosterBoard Files"), "", "Zip Files (*.tendies)"
        )
        if selected_files:
            try:
                device_version = self.window.device_manager.get_current_device_version()
            except Exception:
                device_version = None
            for file in selected_files:
                try:
                    if not tweaks[TweakID.PosterBoard].add_tendie(file, device_version):
                        break
                except (BadZipFile, OSError, ValueError) as error:
                    message = (_tr(
                        "This file is not a valid wallpaper ZIP archive. "
                        "It may be incomplete or damaged. Download the original "
                        ".tendies file again; renaming another file will not convert it.")
                        if isinstance(error, BadZipFile) else str(error))
                    QMessageBox.warning(
                        self.window,
                        _tr("Import Failed"),
                        os.path.basename(file) + "\n\n" + message)
            self.refresh_tendies()

    def _choose_package_to_validate(self):
        path, _ = QFileDialog.getOpenFileName(
            self, _tr("Check Wallpaper Package"), "",
            "Wallpaper packages (*.tendies *.batter *.zip)")
        if path:
            self._validate_package(path)

    def _validate_package(self, path):
        from src.gui.dialogs.wallpaper_validation import WallpaperValidationDialog
        version = self.window.device_manager.get_current_device_version() or None
        WallpaperValidationDialog(path, version, self).exec()

    # ---------- video tab ----------

    def _update_video_labels(self):
        self._video_controller.refresh()

    def on_choose_thumb_clicked(self):
        selected_file, _ = QFileDialog.getOpenFileName(
            self.window, _tr("Select Image File"), "", "Image Files (*.heic)")
        pb = tweaks[TweakID.PosterBoard]
        pb.videoThumbnail = selected_file or None
        self._update_video_labels()

    def on_choose_video_clicked(self):
        selected_file, _ = QFileDialog.getOpenFileName(
            self.window, _tr("Select Video File"), "",
            "Video Files (*.mov *.mp4 *.mkv)")
        pb = tweaks[TweakID.PosterBoard]
        pb.videoFile = selected_file or None
        self._update_video_labels()

    def on_loop_toggled(self, checked: bool):
        tweaks[TweakID.PosterBoard].loop_video = checked
        self._update_video_labels()

    def on_reverse_toggled(self, checked: bool):
        tweaks[TweakID.PosterBoard].reverse_video = checked

    def on_foreground_toggled(self, checked: bool):
        tweaks[TweakID.PosterBoard].use_foreground = checked

    def on_calc_mode_selected(self, index: int):
        tweaks[TweakID.PosterBoard].calculationMode = 'linear' if index == 0 else 'discrete'

    def on_export_video_clicked(self):
        import subprocess
        import uuid
        from shutil import make_archive, rmtree

        directory = QFileDialog.getExistingDirectory(
            self.window, _tr("Select Directory"), "",
            QFileDialog.Option.ShowDirsOnly)
        if not directory:
            return
        try:
            path = os.path.join(directory, f"Nugget-Export-{uuid.uuid4()}")
            zip_path = path + ".tendies"
            from src.gui.dialogs.file_task import run_file_task

            def export():
                try:
                    tweaks[TweakID.PosterBoard].create_video_loop_files(output_dir=path)
                    make_archive(path, 'zip', path)
                    os.rename(path + '.zip', zip_path)
                finally:
                    rmtree(path, ignore_errors=True)
            run_file_task(self.window, _tr("Export Video"), export)
            print(f"Created at {zip_path}")
            if os.name == 'nt':
                subprocess.Popen(f'explorer "{os.path.normpath(zip_path)}"')
            else:
                subprocess.Popen(["open", '-R', zip_path])
        except Exception as e:
            QMessageBox.critical(
                self.window, _tr("Error!"),
                type(e).__name__ + ": " + repr(e))

    def on_discover_wallpapers(self):
        self.open_wallpaper_downloader()

    def open_wallpaper_downloader(self):
        from src.gui.dialogs.wallpaper_downloader import WallpaperDownloaderDialog
        dialog = WallpaperDownloaderDialog(self.window, None)
        dialog.open()

    def on_help(self):
        from src.gui.dialogs import PBHelpDialog
        dialog = PBHelpDialog()
        dialog.exec()

    # ---------- reset ----------

    def _reset_posterboard(self):
        dialog = _ResetDialog(self.window)
        if dialog.exec() != 1:  # QDialog.Accepted
            return
        if dialog.full_reset:
            tweaks[TweakID.PosterBoard].full_reset = True
            tweaks[TweakID.PosterBoard].resetModes = []
            QMessageBox.information(
                self.window,
                _tr("Reset Scheduled"),
                _tr(
                    "A full PosterBoard reset has been scheduled. The "
                    "entire container will be wiped and an empty database "
                    "restored on the next apply. Apply your tweaks to "
                    "execute the reset."))
            return
        selected = []
        if dialog.reset_collections:
            selected.append("Collections")
        if dialog.reset_suggested:
            selected.append("Suggested Photos")
        if dialog.reset_gallery:
            selected.append("Gallery Cache")
        tweaks[TweakID.PosterBoard].resetModes = selected
        QMessageBox.information(
            self.window,
            _tr("Reset Scheduled"),
            _tr(
                "PosterBoard reset has been scheduled. The selected items "
                "will be cleared on the next apply. Apply your tweaks to "
                "execute the reset."))
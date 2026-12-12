import os

from PySide6.QtCore import QCoreApplication, Qt, QUrl
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from awesomeui.controls import IOSSegmentedFilter
from awesomeui.liquid.choice_editor import GlassComboBox as QComboBox  # noqa: F811 (intentional: swap in glass combos)
from awesomeui.liquid.controls import (
    PAGE_BOTTOM_INSET,
    LiquidActionButton,
)
from src.gui.theme import ColorThemeManager, t
from src.tweaks.tweaks import TweakID, tweaks


class PosterboardPreferencesPage(QWidget):
    """PosterBoard tweak fields, drawn by the shared QML control list."""

    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.window = window
        self.setObjectName("iosContainer")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        from src.gui.ios.posterboard_prefs_qml import PosterPrefsContent
        self.content = PosterPrefsContent(window, self)
        layout.addWidget(self.content)

        self._retheme()

    def prepare_content(self, *, finish=True):
        self.content.prepare_content(finish=finish)

    def rebuild(self):
        self.content.rebuild()

    def _retheme(self):
        self.content._retheme()


class IOSPosterboardPage(QWidget):
    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.window = window
        self.setObjectName("iosContainer")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._check_btn = QPushButton(QCoreApplication.translate('Nugget', 'Check Package…'))
        self._check_btn.clicked.connect(self._choose_package_to_validate)

        # Tab bar
        self.tab_stack = QStackedWidget()

        # Tendies tab (QML list, see src/gui/ios/posterboard_qml.py)
        self.tendies_page = self._create_tendies_tab()
        self.tab_stack.addWidget(self.tendies_page)

        # Video tab
        self.video_page = self._create_video_tab()
        self.tab_stack.addWidget(self.video_page)

        self.preferences_page = PosterboardPreferencesPage(window)
        self.tab_stack.addWidget(self.preferences_page)

        # Tab row: the house segmented pill (the same control Tweaks/Daemons
        # use), sharing the row with "Check Package…". A mobile-style bottom
        # bar used to sit mid-window and left the check button floating alone
        # under the header.
        self._tab_bar = QWidget()
        self._tab_bar.setFixedHeight(60)
        tab_layout = QHBoxLayout(self._tab_bar)
        tab_layout.setContentsMargins(16, 10, 16, 6)
        tab_layout.setSpacing(8)

        self._tab_filter = IOSSegmentedFilter([
            (QCoreApplication.translate("Nugget", "Tendies"), 0),
            (QCoreApplication.translate("Nugget", "Video"), 1),
            (self.tr('Preferences'), 2),
        ])
        # Kept as attributes: existing code (and tests) click these buttons.
        self.tendies_tab_btn = self._tab_filter.button(0)
        self.video_tab_btn = self._tab_filter.button(1)
        self.preferences_tab_btn = self._tab_filter.button(2)
        self._tab_filter.currentIndexChanged.connect(self._switch_tab)
        tab_layout.addWidget(self._tab_filter, 1)
        self._check_btn.setFixedHeight(34)
        tab_layout.addWidget(self._check_btn)

        layout.addWidget(self._tab_bar)
        layout.addWidget(self.tab_stack)

        self._tendie_nam = QNetworkAccessManager(self)
        self._tendie_preview_replies = []
        self._preview_pending = set()

        self._retheme()
        self._switch_tab(0)
        self.refresh_tendies()

    def showEvent(self, event):
        super().showEvent(event)
        # Device changes alter the Convert switch and the cached thumbnails.
        self.refresh_tendies()

    def _retheme(self):
        self._check_btn.setStyleSheet(t('mini_button'))
        view = getattr(self, "tendie_view", None)
        if view is not None:
            view.apply_theme()
        self._retheme_video_tab()

    def _retheme_video_tab(self):
        c = ColorThemeManager.instance().colors
        if hasattr(self, '_video_scroll'):
            self._video_scroll.setStyleSheet(
                f"background-color: {c.bg_primary}; border: none;"
            )
        for lbl in getattr(self, '_video_labels', []):
            lbl.setStyleSheet(f"font-size: 15px; color: {c.text_primary}; min-width: 100px; background-color: transparent;")
        for btn in (getattr(self, 'thumb_btn', None), getattr(self, 'video_btn', None)):
            if btn is not None:
                btn.setStyleSheet(t("secondary_button"))
        for chk in (getattr(self, 'loop_chk', None), getattr(self, 'reverse_chk', None),
                     getattr(self, 'foreground_chk', None)):
            if chk is not None:
                chk.setStyleSheet(f"color: {c.text_primary}; font-size: 15px; background-color: transparent;")
        if hasattr(self, 'calc_mode_drp'):
            self.calc_mode_drp.setStyleSheet(f"""
                QComboBox {{
                    background-color: {c.bg_secondary};
                    border: none;
                    border-radius: 10px;
                    color: {c.text_primary};
                    font-size: 10.5pt;
                    padding: 8px 12px;
                }}
                QComboBox::drop-down {{ border: none; width: 24px; }}
                QComboBox QAbstractItemView {{
                    background-color: {c.surface_hover};
                    border: 1px solid {c.border};
                    border-radius: 10px;
                    color: {c.text_primary};
                    selection-background-color: {c.accent};
                }}
            """)

    def _switch_tab(self, index: int):
        self._tab_filter.setCurrentIndex(index)
        self.tab_stack.setCurrentIndex(index)
        if index == 2:
            # The fields mirror tweak state that other pages can change.
            self.preferences_page.rebuild()

    # ---------- Tendies tab (QML) ----------

    def _create_tendies_tab(self) -> QWidget:
        from src.gui.ios.posterboard_qml import TendieListModel, TendieListView

        self.tendie_model = TendieListModel(self)
        self.tendie_view = TendieListView(self.tendie_model, self)
        self.tendie_view.set_texts(
            download_title=QCoreApplication.translate("Nugget", "Download Wallpapers"),
            download_subtitle=QCoreApplication.translate(
                "Nugget",
                "Browse and import wallpapers from Cowabunga and CaPlayground"),
            import_title=QCoreApplication.translate(
                "Nugget", "Import Files (.tendies)"),
            import_subtitle=QCoreApplication.translate(
                "Nugget", "Add a wallpaper loop from a .tendies file"),
            convert_label=QCoreApplication.translate("Nugget", "Convert"),
            check_label=QCoreApplication.translate("Nugget", "Check"))
        return self.tendie_view

    def _conversion_supported(self) -> bool:
        try:
            version = self.window.device_manager.get_current_device_version()
        except Exception:
            version = ""
        return tweaks[TweakID.PosterBoard]._legacy_convert_supported(version)

    def tendie_caption(self, tendie) -> str:
        posterboard = tweaks[TweakID.PosterBoard]
        if not posterboard.tendie_needs_conversion(tendie):
            return QCoreApplication.translate("Nugget", "Modern format")
        if self._conversion_supported() and posterboard.tendie_convert_enabled(tendie):
            return QCoreApplication.translate("Nugget", "Converts to the modern format")
        return QCoreApplication.translate("Nugget", "Installs as is")

    def tendie_convert_visible(self, tendie) -> bool:
        posterboard = tweaks[TweakID.PosterBoard]
        return (posterboard.tendie_needs_conversion(tendie)
                and self._conversion_supported())

    def on_tendie_convert(self, item, checked: bool):
        tweaks[TweakID.PosterBoard].set_tendie_convert(item.tendie, checked)

    def _tendie_items(self) -> list:
        from src.gui.ios.posterboard_qml import TendieItem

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
        view = getattr(self, "tendie_view", None)
        if view is None:
            return
        view.model.set_items(self._tendie_items())
        view.bump_icons()

    def _create_video_tab(self) -> QWidget:
        self._video_scroll = QScrollArea()
        self._video_scroll.setWidgetResizable(True)
        content = QWidget()
        self._video_scroll.setWidget(content)

        v_layout = QVBoxLayout(content)
        v_layout.setContentsMargins(16, 16, 16, PAGE_BOTTOM_INSET)
        v_layout.setSpacing(16)

        self._video_labels = []

        thumb_row = QHBoxLayout()
        thumb_label = QLabel(QCoreApplication.translate("Nugget", "Thumbnail"))
        self._video_labels.append(thumb_label)
        self.thumb_btn = QPushButton(QCoreApplication.translate("Nugget", "Choose Freeze Frame (.HEIC)"))
        self.thumb_btn.setCursor(Qt.PointingHandCursor)
        self.thumb_btn.clicked.connect(self.on_choose_thumb_clicked)
        thumb_row.addWidget(thumb_label)
        thumb_row.addWidget(self.thumb_btn, 1)
        v_layout.addLayout(thumb_row)

        video_row = QHBoxLayout()
        video_label = QLabel(QCoreApplication.translate("Nugget", "Video"))
        self._video_labels.append(video_label)
        self.video_btn = QPushButton(QCoreApplication.translate("Nugget", "Choose Video"))
        self.video_btn.setCursor(Qt.PointingHandCursor)
        self.video_btn.clicked.connect(self.on_choose_video_clicked)
        video_row.addWidget(video_label)
        video_row.addWidget(self.video_btn, 1)
        v_layout.addLayout(video_row)

        v_layout.addWidget(QLabel(QCoreApplication.translate("Nugget", "Options")))
        self.loop_chk = QCheckBox(QCoreApplication.translate("Nugget", "Loop (use CoreAnimation method)"))
        self.loop_chk.setChecked(tweaks[TweakID.PosterBoard].loop_video)
        self.loop_chk.toggled.connect(self.on_loop_toggled)
        v_layout.addWidget(self.loop_chk)

        self.reverse_chk = QCheckBox(QCoreApplication.translate("Nugget", "Reverse on Loop"))
        self.reverse_chk.setChecked(tweaks[TweakID.PosterBoard].reverse_video)
        self.reverse_chk.toggled.connect(self.on_reverse_toggled)
        v_layout.addWidget(self.reverse_chk)

        self.foreground_chk = QCheckBox(QCoreApplication.translate("Nugget", "Make Foreground (hides clock)"))
        self.foreground_chk.setChecked(tweaks[TweakID.PosterBoard].use_foreground)
        self.foreground_chk.toggled.connect(self.on_foreground_toggled)
        v_layout.addWidget(self.foreground_chk)

        calc_row = QHBoxLayout()
        calc_label = QLabel(QCoreApplication.translate("Nugget", "Calculation Mode"))
        self._video_labels.append(calc_label)
        self.calc_mode_drp = QComboBox()
        self.calc_mode_drp.addItem(QCoreApplication.translate("Nugget", "Linear"))
        self.calc_mode_drp.addItem(QCoreApplication.translate("Nugget", "Discrete"))
        self.calc_mode_drp.setCurrentIndex(0 if tweaks[TweakID.PosterBoard].calculationMode == 'linear' else 1)
        self.calc_mode_drp.activated.connect(self.on_calc_mode_selected)
        calc_row.addWidget(calc_label)
        calc_row.addWidget(self.calc_mode_drp, 1)
        v_layout.addLayout(calc_row)

        export_btn = LiquidActionButton(QCoreApplication.translate("Nugget", "Export Video Loop (.tendies)"))
        export_btn.clicked.connect(self.on_export_video_clicked)
        v_layout.addWidget(export_btn)

        ext_row = QHBoxLayout()
        discover_btn = LiquidActionButton(QCoreApplication.translate("Nugget", "Discover Wallpapers"))
        discover_btn.clicked.connect(self.on_discover_wallpapers)
        help_btn = LiquidActionButton(QCoreApplication.translate("Nugget", "Help"))
        help_btn.clicked.connect(self.on_help)
        ext_row.addWidget(discover_btn)
        ext_row.addWidget(help_btn)
        v_layout.addLayout(ext_row)

        v_layout.addStretch()

        self._update_video_labels()

        return self._video_scroll

    def _update_video_labels(self):
        pb = tweaks[TweakID.PosterBoard]
        thumb = pb.videoThumbnail if pb.videoThumbnail else None
        video = pb.videoFile if pb.videoFile else None
        self.thumb_btn.setText(QCoreApplication.translate("Nugget", "Choose Freeze Frame (.HEIC)") if not thumb else thumb)
        self.video_btn.setText(QCoreApplication.translate("Nugget", "Choose Video") if not video else video)
        self.reverse_chk.setVisible(pb.loop_video)
        self.foreground_chk.setVisible(pb.loop_video)

    def on_choose_thumb_clicked(self):
        from PySide6.QtWidgets import QFileDialog
        selected_file, _ = QFileDialog.getOpenFileName(
            self.window, QCoreApplication.translate("Nugget", "Select Image File"), "", "Image Files (*.heic)"
        )
        pb = tweaks[TweakID.PosterBoard]
        if selected_file:
            pb.videoThumbnail = selected_file
        else:
            pb.videoThumbnail = None
        self._update_video_labels()

    def on_choose_video_clicked(self):
        from PySide6.QtWidgets import QFileDialog
        selected_file, _ = QFileDialog.getOpenFileName(
            self.window, QCoreApplication.translate("Nugget", "Select Video File"), "", "Video Files (*.mov *.mp4 *.mkv)"
        )
        pb = tweaks[TweakID.PosterBoard]
        if selected_file:
            pb.videoFile = selected_file
        else:
            pb.videoFile = None
        self._update_video_labels()

    def on_loop_toggled(self, checked: bool):
        tweaks[TweakID.PosterBoard].loop_video = checked
        self.reverse_chk.setVisible(checked)
        self.foreground_chk.setVisible(checked)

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

        from PySide6.QtWidgets import QFileDialog, QMessageBox
        directory = QFileDialog.getExistingDirectory(
            self.window, QCoreApplication.translate("Nugget", "Select Directory"), "",
            QFileDialog.ShowDirsOnly)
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
            run_file_task(self.window, QCoreApplication.translate("Nugget", "Export Video"), export)
            print(f"Created at {zip_path}")
            if os.name == 'nt':
                subprocess.Popen(f'explorer "{os.path.normpath(zip_path)}"')
            else:
                subprocess.Popen(["open", '-R', zip_path])
        except Exception as e:
            QMessageBox.critical(
                self.window, QCoreApplication.translate("QtCore.QCoreApplication", "Error!"),
                type(e).__name__ + ": " + repr(e))

    def on_discover_wallpapers(self):
        self.open_wallpaper_downloader()

    def open_wallpaper_downloader(self):
        from src.gui.dialogs.wallpaper_downloader import WallpaperDownloaderDialog
        dialog = WallpaperDownloaderDialog(self.window, self)
        dialog.exec()

    def on_help(self):
        from src.gui.dialogs import PBHelpDialog
        dialog = PBHelpDialog()
        dialog.exec()

    def show_add_tendies_dialog(self):
        from zipfile import BadZipFile

        from PySide6.QtWidgets import QFileDialog, QMessageBox
        selected_files, _ = QFileDialog.getOpenFileNames(
            self.window, QCoreApplication.translate("Nugget", "Select PosterBoard Files"), "", "Zip Files (*.tendies)"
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
                    message = (QCoreApplication.translate(
                        "Nugget", "This file is not a valid wallpaper ZIP archive. "
                        "It may be incomplete or damaged. Download the original "
                        ".tendies file again; renaming another file will not convert it.")
                        if isinstance(error, BadZipFile) else str(error))
                    QMessageBox.warning(
                        self.window,
                        QCoreApplication.translate("Nugget", "Import Failed"),
                        os.path.basename(file) + "\n\n" + message)
            self.refresh_tendies()

    def _show_tendie_preview(self, tendie):
        from src.gui.dialogs.tendie_preview_dialog import TendiePreviewDialog
        TendiePreviewDialog(tendie, self).exec()

    def _choose_package_to_validate(self):
        from PySide6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getOpenFileName(
            self, QCoreApplication.translate('Nugget', 'Check Wallpaper Package'), '',
            'Wallpaper packages (*.tendies *.batter *.zip)')
        if path:
            self._validate_package(path)

    def _validate_package(self, path):
        from src.gui.dialogs.wallpaper_validation import WallpaperValidationDialog
        version = self.window.device_manager.get_current_device_version() or None
        WallpaperValidationDialog(path, version, self).exec()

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
        view = getattr(self, "tendie_view", None)
        if view is not None:
            view.bump_icons()

    def _delete_tendie(self, tendie):
        if tendie in tweaks[TweakID.PosterBoard].tendies:
            tweaks[TweakID.PosterBoard].tendies.remove(tendie)
        self.refresh_tendies()

    def _reset_posterboard(self):
        c = ColorThemeManager.instance().colors
        from PySide6.QtWidgets import (
            QCheckBox,
            QDialog,
            QDialogButtonBox,
            QLabel,
            QMessageBox,
            QVBoxLayout,
        )

        dialog = QDialog(self.window)
        dialog.setWindowTitle(QCoreApplication.translate("Nugget", "Reset PosterBoard"))
        dialog.setMinimumWidth(350)
        dialog.setStyleSheet(f"""
            QDialog {{ background-color: {c.bg_primary}; }}
            QLabel {{ color: {c.text_primary}; font-size: 15px; }}
            QCheckBox {{ color: {c.text_primary}; font-size: 14px; spacing: 8px; }}
            QCheckBox::indicator {{ width: 20px; height: 20px; }}
        """ + t("buttons"))

        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        desc = QLabel(QCoreApplication.translate(
            "Nugget",
            "Select what to reset. This is useful if PosterBoard is behaving "
            "strangely or the database is corrupted (malformed) after a restore."
        ))
        desc.setWordWrap(True)
        desc.setStyleSheet(f"color: {c.text_secondary}; font-size: 13px; background-color: transparent;")
        layout.addWidget(desc)

        reset_full = QCheckBox(QCoreApplication.translate(
            "Nugget", "Full Reset (empty database, wipe everything)"))
        reset_full.setChecked(False)
        layout.addWidget(reset_full)

        reset_collections = QCheckBox(QCoreApplication.translate("Nugget", "Collections"))
        reset_collections.setChecked(True)
        layout.addWidget(reset_collections)

        reset_suggested = QCheckBox(QCoreApplication.translate("Nugget", "Suggested Photos"))
        reset_suggested.setChecked(True)
        layout.addWidget(reset_suggested)

        reset_gallery = QCheckBox(QCoreApplication.translate("Nugget", "Gallery Cache"))
        reset_gallery.setChecked(True)
        layout.addWidget(reset_gallery)

        btn_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btn_box.accepted.connect(dialog.accept)
        btn_box.rejected.connect(dialog.reject)
        layout.addWidget(btn_box)

        if dialog.exec() == QDialog.Accepted:
            if reset_full.isChecked():
                tweaks[TweakID.PosterBoard].full_reset = True
                tweaks[TweakID.PosterBoard].resetModes = []
                QMessageBox.information(
                    self.window,
                    QCoreApplication.translate("Nugget", "Reset Scheduled"),
                    QCoreApplication.translate(
                        "Nugget",
                        "A full PosterBoard reset has been scheduled. The "
                        "entire container will be wiped and an empty database "
                        "restored on the next apply. Apply your tweaks to "
                        "execute the reset."))
                return
            selected = []
            if reset_collections.isChecked():
                selected.append("Collections")
            if reset_suggested.isChecked():
                selected.append("Suggested Photos")
            if reset_gallery.isChecked():
                selected.append("Gallery Cache")
            tweaks[TweakID.PosterBoard].resetModes = selected
            QMessageBox.information(
                self.window,
                QCoreApplication.translate("Nugget", "Reset Scheduled"),
                QCoreApplication.translate(
                    "Nugget",
                    "PosterBoard reset has been scheduled. The selected items "
                    "will be cleared on the next apply. Apply your tweaks to "
                    "execute the reset.")
            )

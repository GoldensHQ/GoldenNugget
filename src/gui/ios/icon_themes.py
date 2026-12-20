# QML-MIGRATION (host to be rewritten): content is QML; the QtWidgets host/chrome -> QtQuick/QML. See docs/QML_MIGRATION.md.

import os

from PySide6.QtCore import QCoreApplication, Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.gui.dialogs.app_list_dialog import AppListExportDialog
from src.gui.dialogs.confirmation import ask_confirmation
from src.gui.dialogs.icon_pack_downloader import IconPackDownloaderDialog
from src.gui.ios.icon_themes_qml import IconThemeListModel, IconThemeListView
from src.gui.theme import ColorThemeManager, t
from src.tweaks.icon_themes.icon_theme import IconTheme
from src.tweaks.preference_validation import valid_bundle_identifier
from src.tweaks.tweaks import TweakID, tweaks


class IOSIconThemesPage(QWidget):
    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.window = window
        self.setObjectName("iosContainer")

        self._c = ColorThemeManager.instance().colors

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        top = QVBoxLayout()
        top.setContentsMargins(16, 16, 16, 8)
        top.setSpacing(10)

        hint = QLabel(QCoreApplication.translate(
            "Nugget",
            "Theme a home screen icon with a custom image and label without "
            "jailbreaking. Tapping the icon still opens the real app. "
            "WebClips launch \"Add to Home Screen\" shortcuts, so existing "
            "icon shortcuts stay untouched — remove disabled apps before "
            "themes to avoid collisions."))
        hint.setWordWrap(True)
        self._hint = hint
        top.addWidget(hint)

        download_btn = QPushButton(QCoreApplication.translate(
            "Nugget", "Download Icon Packs"))
        download_btn.setObjectName("downloadIconPacks")
        download_btn.setCursor(Qt.PointingHandCursor)
        download_btn.clicked.connect(self.show_download_packs)
        self._download_btn = download_btn

        apps_btn = QPushButton(QCoreApplication.translate(
            "Nugget", "Apps on iPhone"))
        apps_btn.setObjectName("appsOnIphone")
        apps_btn.setCursor(Qt.PointingHandCursor)
        apps_btn.clicked.connect(self.show_app_list_export)
        self._apps_btn = apps_btn
        self._add_btn = QPushButton(QCoreApplication.translate("Nugget", "Add Icon"))
        self._add_btn.setCursor(Qt.PointingHandCursor)
        self._add_btn.clicked.connect(lambda: self.show_add_icon_dialog())
        actions = QHBoxLayout()
        actions.setSpacing(8)
        for button in (self._add_btn, download_btn, apps_btn):
            button.setFixedHeight(42)
            actions.addWidget(button)
        actions.addStretch(1)
        top.addLayout(actions)
        layout.addLayout(top)

        # The cards are drawn by QML (icon_theme_list.qml) with recycled
        # delegates, so only the rows on screen exist.
        self.model = IconThemeListModel(self)
        self.view = IconThemeListView(self.model, self)
        layout.addWidget(self.view, 1)

        self._themes_dirty = True
        self.view.set_empty_hint(QCoreApplication.translate(
            "Nugget", "No icon themes yet. Choose Add Icon or download a pack."))
        self._retheme()

    def showEvent(self, event):
        super().showEvent(event)
        if self._themes_dirty:
            self._fill_list()

    def _reset_themes(self):
        reply = ask_confirmation(self.window,
            QCoreApplication.translate("Nugget", "Reset Icon Themes"),
            QCoreApplication.translate(
                "Nugget",
                "Remove all icon themes from GoldenNugget? The themed "
                "home-screen icons will be reset on the next apply."),
            confirm_text=QCoreApplication.translate("Nugget", "Reset Themes"),
            destructive=True)
        if not reply:
            return
        tweak = tweaks[TweakID.IconThemes]
        # Record the WebClip folders we created so the next apply can wipe
        # them from the device (resetting the icons).
        tweak.reset_webclip_folders = [
            f"Library/WebClips/Cowabunga_{t.bundle_id},{tweak.sanitize_display_name(t.display_name)}.webclip"
            for t in tweak.themes
            if valid_bundle_identifier(t.bundle_id)
        ]
        tweak.themes = []
        tweak.set_enabled(False)
        self.refresh_themes()

    def _retheme(self):
        c = ColorThemeManager.instance().colors
        self._c = c
        self._add_btn.setStyleSheet(t("primary_button"))
        self._hint.setStyleSheet(f"color: {c.text_secondary}; font-size: 13px; background-color: transparent;")
        self._download_btn.setStyleSheet(t("secondary_button"))
        self._apps_btn.setStyleSheet(t("secondary_button"))
        # The QML list repaints itself from the palette it is handed here.
        self.view.apply_theme()

    def refresh_themes(self):
        self._themes_dirty = True
        if self.isVisible():
            self._fill_list()

    def _fill_list(self):
        self._themes_dirty = False
        tweak = tweaks[TweakID.IconThemes]
        self.model.set_themes(tweak.themes)
        self.view.bump_icons()

    def _remove_theme(self, bundle_id: str):
        tweak = tweaks[TweakID.IconThemes]
        tweak.remove_theme(bundle_id)
        tweak.set_enabled(not tweak.is_empty())
        self.refresh_themes()

    def show_app_list_export(self):
        dialog = AppListExportDialog(self.window)
        result = dialog.exec()
        self.refresh_themes()
        if result == QDialog.Accepted:
            app = dialog.selected_app()
            if app is None:
                return
            self.show_add_icon_dialog(bundle_id=app["bundle_id"],
                                      display_name=app["display_name"],
                                      preset=True)

    def show_add_icon_dialog(self, bundle_id: str = "", display_name: str = "",
                             preset: bool = False):
        dialog = IconThemeDialog(self.window, bundle_id=bundle_id,
                                 display_name=display_name, preset=preset)
        if dialog.exec() == QDialog.Accepted:
            theme = dialog.build_theme()
            if theme is None:
                return
            tweak = tweaks[TweakID.IconThemes]
            if not tweak.store_icon(theme):
                QMessageBox.warning(
                    self.window,
                    QCoreApplication.translate("Nugget", "Warning"),
                    QCoreApplication.translate(
                        "Nugget",
                        "Could not store the icon file in the persistent "
                        "folder. The theme may not apply reliably."))
            tweak.add_theme(theme)
            tweak.set_enabled(True)
            self.refresh_themes()

    def show_download_packs(self):
        dialog = IconPackDownloaderDialog(self.window)
        if dialog.exec() == QDialog.Accepted and dialog.added_bundle_ids:
            self.refresh_themes()


class IconThemeDialog(QDialog):
    """Pick an app bundle id, an icon image and an optional label."""

    def __init__(self, parent=None, bundle_id: str = "",
                 display_name: str = "", preset: bool = False):
        super().__init__(parent)
        self.setWindowTitle(QCoreApplication.translate("Nugget", "Add Icon Theme"))
        self.setModal(True)
        self.setMinimumWidth(380)
        self._icon_path = ""
        self._retheme()

        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(24, 20, 24, 20)

        bundle_row = QHBoxLayout()
        bundle_row.setSpacing(8)
        bundle_lbl = QLabel(QCoreApplication.translate("Nugget", "App Bundle ID"))
        bundle_lbl.setObjectName("fieldLbl")
        bundle_row.addWidget(bundle_lbl)
        self.bundle_input = QLineEdit()
        self.bundle_input.setObjectName("fieldInput")
        self.bundle_input.setPlaceholderText("com.apple.mobilesafari")
        if bundle_id:
            self.bundle_input.setText(bundle_id)
            if preset:
                self.bundle_input.setReadOnly(True)
        bundle_row.addWidget(self.bundle_input, 1)
        layout.addLayout(bundle_row)

        name_row = QHBoxLayout()
        name_row.setSpacing(8)
        name_lbl = QLabel(QCoreApplication.translate("Nugget", "Label"))
        name_lbl.setObjectName("fieldLbl")
        name_row.addWidget(name_lbl)
        self.name_input = QLineEdit()
        self.name_input.setObjectName("fieldInput")
        self.name_input.setPlaceholderText(QCoreApplication.translate(
            "Nugget", "Custom label (empty hides it)"))
        if preset and display_name:
            self.name_input.setText(display_name)
        name_row.addWidget(self.name_input, 1)
        layout.addLayout(name_row)

        hint = QLabel(QCoreApplication.translate(
            "Nugget",
            "The app bundle id is the same identifier the app icon uses "
            "under the hood (e.g. com.instagram.instagram)."))
        if preset:
            hint.setText(QCoreApplication.translate(
                "Nugget",
                "Picked from your iPhone: {0}. Type a custom label or "
                "leave it empty to hide it.").format(bundle_id))
        hint.setObjectName("fieldHint")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self.icon_row = QHBoxLayout()
        self.icon_row.setSpacing(8)
        icon_lbl = QLabel(QCoreApplication.translate("Nugget", "Icon"))
        icon_lbl.setObjectName("fieldLbl")
        self.icon_row.addWidget(icon_lbl)
        self.icon_btn = QPushButton(QCoreApplication.translate("Nugget", "Choose Image (.png)"))
        self.icon_btn.setObjectName("fieldInput")
        self.icon_btn.setCursor(Qt.PointingHandCursor)
        self.icon_btn.clicked.connect(self._choose_icon)
        self.icon_row.addWidget(self.icon_btn, 1)
        layout.addLayout(self.icon_row)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _retheme(self):
        c = ColorThemeManager.instance().colors
        self.setStyleSheet(f"""
            QDialog {{ background-color: {c.bg_elevated}; }}
            QLabel[objectName="fieldLbl"] {{ color: {c.text_secondary}; font-size: 13px; }}
            QLabel[objectName="fieldHint"] {{ color: {c.text_secondary}; font-size: 12px; }}
            QLineEdit, QPushButton#fieldInput {{
                background-color: {c.bg_input};
                border: none;
                border-radius: 10px;
                color: {c.text_primary};
                font-size: 14px;
                padding: 10px 12px;
            }}
            QPushButton#fieldInput:hover {{ background-color: {c.surface_hover}; }}
""" + t("buttons"))

    def _choose_icon(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            QCoreApplication.translate("Nugget", "Select Icon Image"),
            "",
            "Images (*.png *.heic *.jpg *.webp)")
        if path:
            self._icon_path = path
            self.icon_btn.setText(os.path.basename(path))

    def _on_accept(self):
        if not self.bundle_input.text().strip():
            QMessageBox.warning(
                self,
                QCoreApplication.translate("Nugget", "Warning"),
                QCoreApplication.translate("Nugget", "Enter the app bundle id."))
            return
        if not self._icon_path:
            QMessageBox.warning(
                self,
                QCoreApplication.translate("Nugget", "Warning"),
                QCoreApplication.translate("Nugget", "Choose an icon image first."))
            return
        self.accept()

    def build_theme(self):
        return IconTheme(
            bundle_id=self.bundle_input.text().strip(),
            display_name=self.name_input.text().strip(),
            icon_path=self._icon_path)

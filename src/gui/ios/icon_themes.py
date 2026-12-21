# QML-MIGRATION (host to be rewritten): content is QML; the QtWidgets host/chrome -> QtQuick/QML. See docs/QML_MIGRATION.md.

import os

from PySide6.QtCore import Property, QCoreApplication, QObject, Signal, Slot
from PySide6.QtGui import QColor
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QMessageBox,
    QVBoxLayout,
    QWidget,
)

from src.gui.dialogs.app_list_dialog import AppListExportDialog
from src.gui.dialogs.confirmation import ask_confirmation
from src.gui.dialogs.icon_pack_downloader import IconPackDownloaderDialog
from src.gui.ios.icon_themes_qml import (
    IconThemeListModel,
    IconThemesController,
    IconThemesView,
    qml_url,
    theme_palette,
)
from src.gui.theme import ColorThemeManager
from src.tweaks.icon_themes.icon_theme import IconTheme
from src.tweaks.preference_validation import valid_bundle_identifier
from src.tweaks.tweaks import TweakID, tweaks


def _tr(text: str) -> str:
    return QCoreApplication.translate("Nugget", text)


class IOSIconThemesPage(QWidget):
    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.window = window
        self.setObjectName("iosContainer")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # The page chrome and the cards are drawn by QML
        # (icon_themes_page.qml) with recycled delegates, so only the rows on
        # screen exist.
        self.model = IconThemeListModel(self, self)
        self.controller = IconThemesController(self, self)
        self.view = IconThemesView(self.model, self.controller, {
            "hintText": _tr(
                "Theme a home screen icon with a custom image and label without "
                "jailbreaking. Tapping the icon still opens the real app. "
                "WebClips launch \"Add to Home Screen\" shortcuts, so existing "
                "icon shortcuts stay untouched — remove disabled apps before "
                "themes to avoid collisions."),
            "addIconText": _tr("Add Icon"),
            "downloadPacksText": _tr("Download Icon Packs"),
            "appsOnIphoneText": _tr("Apps on iPhone"),
        }, self)
        layout.addWidget(self.view)

        self._themes_dirty = True
        self.view.set_empty_hint(_tr(
            "No icon themes yet. Choose Add Icon or download a pack."))
        self._retheme()

    def showEvent(self, event):
        super().showEvent(event)
        if self._themes_dirty:
            self._fill_list()

    def _reset_themes(self):
        reply = ask_confirmation(self.window,
            _tr("Reset Icon Themes"),
            _tr(
                "Remove all icon themes from GoldenNugget? The themed "
                "home-screen icons will be reset on the next apply."),
            confirm_text=_tr("Reset Themes"),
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
        # The QML view repaints itself from the palette it is handed here.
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
                    _tr("Warning"),
                    _tr(
                        "Could not store the icon file in the persistent "
                        "folder. The theme may not apply reliably."))
            tweak.add_theme(theme)
            tweak.set_enabled(True)
            self.refresh_themes()

    def show_download_packs(self):
        dialog = IconPackDownloaderDialog(self.window)
        if dialog.exec() == QDialog.Accepted and dialog.added_bundle_ids:
            self.refresh_themes()


class _IconThemeDialogController(QObject):
    """QML-facing form logic for the Add Icon Theme dialog."""

    iconNameChanged = Signal()
    errorChanged = Signal()

    def __init__(self, dialog, parent=None):
        super().__init__(parent)
        self._dialog = dialog
        self._icon_name = ""
        self._error = ""

    @Property(str, notify=iconNameChanged)
    def iconName(self):
        return self._icon_name

    @Property(str, notify=errorChanged)
    def errorText(self):
        return self._error

    def _set_error(self, text: str):
        self._error = text
        self.errorChanged.emit()

    @Slot()
    def chooseIcon(self):
        path, _ = QFileDialog.getOpenFileName(
            self._dialog,
            _tr("Select Icon Image"),
            "",
            "Images (*.png *.heic *.jpg *.webp)")
        if path:
            self._dialog._icon_path = path
            self._icon_name = os.path.basename(path)
            self._set_error("")
            self.iconNameChanged.emit()

    @Slot(str, str)
    def accept(self, bundle_id: str, display_name: str):
        bundle_id = bundle_id.strip()
        if not bundle_id:
            self._set_error(_tr("Enter the app bundle id."))
            return
        if not self._dialog._icon_path:
            self._set_error(_tr("Choose an icon image first."))
            return
        self._dialog._bundle_id = bundle_id
        self._dialog._display_name = display_name.strip()
        self._dialog.accept()

    @Slot()
    def cancel(self):
        self._dialog.reject()


class IconThemeDialog(QDialog):
    """Pick an app bundle id, an icon image and an optional label."""

    def __init__(self, parent=None, bundle_id: str = "",
                 display_name: str = "", preset: bool = False):
        super().__init__(parent)
        self.setWindowTitle(_tr("Add Icon Theme"))
        self.setModal(True)
        self.resize(460, 380)
        self._icon_path = ""
        self._bundle_id = bundle_id
        self._display_name = display_name

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self._quick = QQuickWidget(self)
        self._quick.setResizeMode(QQuickWidget.ResizeMode.SizeRootObjectToView)
        self._quick.setClearColor(
            QColor(ColorThemeManager.instance().colors.bg_elevated))
        layout.addWidget(self._quick)

        self._controller = _IconThemeDialogController(self, parent=self._quick)

        if preset:
            hint = _tr(
                "Picked from your iPhone: {0}. Type a custom label or "
                "leave it empty to hide it.").format(bundle_id)
        else:
            hint = _tr(
                "The app bundle id is the same identifier the app icon uses "
                "under the hood (e.g. com.instagram.instagram).")

        context = self._quick.engine().rootContext()
        context.setContextProperty("dialogController", self._controller)
        context.setContextProperty("themePalette", theme_palette())
        context.setContextProperty("initialBundleId", bundle_id)
        context.setContextProperty("initialDisplayName",
                                   display_name if preset else "")
        context.setContextProperty("bundleReadOnly", bool(preset and bundle_id))
        context.setContextProperty("texts", {
            "bundleLabel": _tr("App Bundle ID"),
            "labelLabel": _tr("Label"),
            "labelPlaceholder": _tr("Custom label (empty hides it)"),
            "hint": hint,
            "iconLabel": _tr("Icon"),
            "chooseImage": _tr("Choose Image (.png)"),
            "cancel": _tr("Cancel"),
            "accept": _tr("Add"),
        })
        self._quick.setSource(qml_url("icon_theme_dialog.qml"))

    def build_theme(self):
        return IconTheme(
            bundle_id=self._bundle_id,
            display_name=self._display_name,
            icon_path=self._icon_path)

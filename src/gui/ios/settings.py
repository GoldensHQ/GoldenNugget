"""Settings page.

The page content is drawn by QML (``src/gui/qml/settings_list.qml``) from a
:class:`SettingsListModel`; this module owns every behavior: what a switch
does, which dialog opens, which value is persisted. The QML controller in
``src/gui/ios/settings_qml.py`` only forwards the row actions back here.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QCoreApplication, Qt, QTimer
from PySide6.QtWidgets import (
    QFileDialog,
    QLabel,
    QMessageBox,
    QProgressDialog,
    QVBoxLayout,
    QWidget,
)

from src.controllers.hotload import HotLoad
from src.controllers.preset_manager import PresetManager
from src.controllers.video_handler import set_ignore_frame_limit
from src.devicemanagement.device_capabilities import device_os_name
from src.exceptions.nugget_exception import NuggetException
from src.gui.dialogs.confirmation import ask_confirmation
from src.gui.ios.settings_model import (
    ACCENT,
    ACTION,
    BUTTONS,
    COLLAPSE,
    COMBO,
    LIST,
    NOTE,
    SECTION,
    SWITCH,
    TEXTFIELD,
    VALUE,
    SettingsListModel,
    SettingsRow,
)
from src.gui.ios.settings_qml import SettingsController, SettingsListView
from src.gui.pages.main.settings import available_languages
from src.gui.theme import ColorThemeManager
from src.gui.theme.accent_picker import _ACCENT_NAMES
from src.gui.theme.colors import ACCENT_PRESETS
from src.gui.thread_workers.apply_worker import ResetPairingThread
from src.gui.widgets import IOSSearchField
from src.tweaks.tweaks import TweakID, tweaks


def _tr(text: str) -> str:
    return QCoreApplication.translate("Nugget", text)


class IOSSettingsPage(QWidget):
    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.window = window
        self.setObjectName("iosContainer")
        self.setFocusPolicy(Qt.ClickFocus)
        self._first_show = True
        self.lang_indexes: list[str] = []
        self.preset_manager = PresetManager()
        self._tm = ColorThemeManager.instance()
        self._applied_theme_revision = self._tm.revision
        self._hotload = HotLoad(self.window.settings)

        self._all_rows: list[SettingsRow] = []
        self._rows: dict[str, SettingsRow] = {}
        self._advanced_expanded = bool(
            self.window.settings.value("advanced_settings_expanded", False, type=bool))
        self._history_built = False
        self._history_query = ""
        self._history_mode = "all"
        self._history_result = "all"
        self._reset_pairing_thread = None
        self._pb_rebuild_thread = None

        # The PosterBoard wizard writes its status into a QLabel; keep one as
        # an off-screen data holder so the wizard's API stays unchanged.
        self.pb_db_lbl = QLabel(_tr("sqlite: None"), self)
        self.pb_db_lbl.hide()

        self._developer = None
        if not getattr(sys, "frozen", False):
            from src.gui.ios.developer import DeveloperWatcher

            self._developer = DeveloperWatcher(self.window, self)
            self._developer.statusChanged.connect(self._on_developer_status)
            self._developer.autoReloadChanged.connect(self._sync_developer_row)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.search = IOSSearchField(self)
        self.search.setPlaceholderText(_tr("Search settings…"))
        self.search.setAccessibleName(self.search.placeholderText())
        search_wrap = QWidget(self)
        search_layout = QVBoxLayout(search_wrap)
        search_layout.setContentsMargins(16, 16, 16, 8)
        search_layout.addWidget(self.search)
        layout.addWidget(search_wrap)

        self.model = SettingsListModel(self)
        self.controller = SettingsController(self, self)
        self.view = SettingsListView(self.model, self.controller, self)
        layout.addWidget(self.view, 1)
        self.view.set_whole_card_toggle(bool(
            self.window.settings.value("tweak_click_anywhere", False, type=bool)))

        self._build_rows()
        self.model.set_rows(self._all_rows)
        self.search.connect_filter(self._apply_filter)
        self._retheme()

    # ------------------------------------------------------------------
    # rows
    # ------------------------------------------------------------------

    def _add(self, row: SettingsRow) -> SettingsRow:
        self._all_rows.append(row)
        if row.key:
            self._rows[row.key] = row
        return row

    def _add_section(self, title: str, owner: str = "") -> SettingsRow:
        return self._add(SettingsRow(
            SECTION, key="section:" + title, title=title, owner=owner))

    def _add_switch(self, key: str, title: str, checked: bool,
                    owner: str = "", subtitle: str = "") -> SettingsRow:
        return self._add(SettingsRow(
            SWITCH, key=key, title=title, subtitle=subtitle,
            checked=bool(checked), owner=owner))

    def _build_rows(self) -> None:
        """(Re)build every row from the current state.

        Also runs after a language change: the titles are translated when the
        rows are created, and QML has no widget tree for the live-translation
        pass to walk.
        """
        self._all_rows = []
        self._rows = {}
        self.lang_indexes = []

        pref = self.window.device_manager.pref_manager
        settings = self.window.settings

        self._switch_handlers = {
            "simple_glass": self._on_simple_glass_toggled,
            "click_anywhere": self._on_tweak_click_anywhere_toggled,
            "hotload": self._hotload.set_enabled,
            "incompatible_tweaks": self._on_incompatible_tweaks_toggled,
            "auto_reboot": self._setting_handler("auto_reboot"),
            "ignore_pb_frame_limit": self._on_ignore_pb_frame_limit,
            "disable_tendies_limit": self._setting_handler("disable_tendies_limit"),
            "auto_refresh_posterboard": self._setting_handler("auto_refresh_posterboard"),
            "use_backup_cache": self._on_backup_cache_toggled,
            "use_afc_media": self._on_afc_media_toggled,
            "skip_setup": self._setting_handler("skip_setup"),
        }
        if self._developer is not None:
            self._switch_handlers["developer_autoreload"] = self._on_developer_autoreload

        self._action_handlers = {
            "reset_pairing": self._on_reset_pairing_clicked,
            "mobile_helper": self._on_mobile_helper_clicked,
            "pb_get_db": self._on_pb_get_db,
            "pb_select_db": self._on_pb_select_db,
            "pb_rebuild": self._on_pb_rebuild,
            "restore_data": self._on_restore_data_clicked,
            "app_log": self.window.ios_home.open_logs,
            "about": self.show_about,
        }
        if self._developer is not None:
            self._action_handlers["developer_restart"] = self._developer.restart

        self._button_handlers = {
            "backup_location": [self._on_backup_location_browse,
                                self._on_backup_location_reset],
            "data_migration": [self._on_migrate_data_clicked],
            "saved_ids": [self._on_clear_saved_ids, self._on_remove_selected_id],
        }

        self._option_handlers = {
            "language": self._on_lang_selected,
            "accent": self._on_accent_selected,
            "history_mode": self._on_history_mode_selected,
            "history_result": self._on_history_result_selected,
        }

        # --- Appearance ---
        self._add_section(_tr("Appearance"))
        accent_names = list(ACCENT_PRESETS)
        accent_labels = [
            _tr(_ACCENT_NAMES.get(name, name.capitalize())) for name in accent_names]
        current = self._tm.accent_name
        self._add(SettingsRow(
            ACCENT, key="accent", title=_tr("Accent Color"),
            value=accent_labels[accent_names.index(current)]
            if current in accent_names else "",
            items=accent_labels,
            colors=[ACCENT_PRESETS[name][0] for name in accent_names]))

        # --- Interface ---
        self._add_section(_tr("Interface"))
        self._add_switch(
            "simple_glass", _tr("Simple Glass (Experimental)"),
            settings.value("liquid/simple_glass", False, type=bool))
        self._add_switch(
            "click_anywhere", _tr("Tap anywhere on cards to toggle switches"),
            settings.value("tweak_click_anywhere", False, type=bool))

        # --- Safety ---
        self._add_section(_tr("Safety"))
        self._add_switch(
            "hotload", _tr("Apply automatic safety rules (warns on dangerous features)"),
            self._hotload.is_enabled())
        self._add_switch(
            "incompatible_tweaks", _tr("Enable incompatible tweaks"),
            settings.value("enable_incompatible_tweaks", False, type=bool))

        # --- App Language ---
        self._add_section(_tr("App Language"))
        language_options = []
        for language, code in available_languages.items():
            self.lang_indexes.append(code)
            language_options.append(_tr(language))
        if settings.contains("locale_code"):
            try:
                lang_index = self.lang_indexes.index(
                    settings.value("locale_code", "", type=str) or "")
            except ValueError:
                lang_index = 0
        else:
            lang_index = 0
        self._add(SettingsRow(
            COMBO, key="language", title=_tr("App Language"),
            options=language_options,
            value=language_options[lang_index] if language_options else ""))

        # --- Device ---
        self._add_section(_tr("Device"))
        self._add_switch(
            "auto_reboot", _tr("Auto Reboot After Applying"), pref.auto_reboot)
        self._add(SettingsRow(
            ACTION, key="reset_pairing", title=_tr("Reset Device Pairing")))
        self._add(SettingsRow(
            ACTION, key="mobile_helper", title=_tr("GoldenNugget Mobile Helper"),
            subtitle=_tr("Install GoldenNugget Mobile on the iPhone and export the "
                         "pairing file into it.")))

        # --- Backup ---
        self._add_section(_tr("Backup"))
        self._add_switch(
            "use_backup_cache", _tr("Use Fast Backup Cache (Experimental)"),
            pref.use_backup_cache)
        self._add_switch(
            "use_afc_media", _tr("Backup Photos Over AFC (Parallel)"),
            pref.use_afc_media)
        custom_dir = self._custom_backup_dir_value()
        self._add(SettingsRow(
            VALUE, key="backup_location", title=_tr("Backup/Cache Location"),
            value=custom_dir if custom_dir else self._default_backup_dir_text(),
            subtitle=_tr(
                "The protective backup cache, AFC media cache and temporary "
                "backup/restore files for iOS 27 are stored in this folder. "
                "Useful when the system drive is small (e.g. C: 28 GB)."),
            buttons=[_tr("Browse")] + ([_tr("Reset to Default")] if custom_dir else [])))
        from src.gui.dialogs.data_migration import migration_pending

        if migration_pending():
            self._add(SettingsRow(
                BUTTONS, key="data_migration", title=_tr("Move User Data"),
                subtitle=_tr(
                    "Presets, wallpapers, backups and history are still in the old "
                    "GoldenNugget folder. Move them into the new one."),
                buttons=[_tr("Move Now")]))
        self._add(SettingsRow(
            ACTION, key="restore_data", title=_tr("Restore Data From Backup"),
            subtitle=_tr(
                "Restore photos, messages, contacts and settings from the last "
                "protective backup. Applied tweaks and wallpapers are kept.")))

        # --- Setup ---
        self._add_section(_tr("Setup"))
        self._add_switch(
            "skip_setup", _tr("Skip Setup * (non-exploit files only)"), pref.skip_setup)

        # --- Advanced (collapsed) ---
        self._add(SettingsRow(
            COLLAPSE, key="advanced", title=_tr("Advanced"),
            expanded=self._advanced_expanded))
        self._add_section(_tr("PosterBoard"), owner="advanced")
        self._add_switch(
            "ignore_pb_frame_limit", _tr("Ignore Posterboard Frame Limit"),
            settings.value("ignore_pb_frame_limit", False, type=bool), owner="advanced")
        self._add_switch(
            "disable_tendies_limit", _tr("Disable Tendies Limit"),
            pref.disable_tendies_limit, owner="advanced")
        self._add_switch(
            "auto_refresh_posterboard", _tr("Force PosterBoard Refresh"),
            pref.auto_refresh_posterboard, owner="advanced")

        self._add_section(_tr("PosterBoard Database"), owner="advanced")
        self._add(SettingsRow(
            VALUE, key="pb_database", title=_tr("Database"),
            value=self.pb_db_lbl.text(), owner="advanced"))
        self._add(SettingsRow(
            ACTION, key="pb_get_db", title=_tr("Get Database from Device"),
            owner="advanced"))
        self._add(SettingsRow(
            ACTION, key="pb_select_db", title=_tr("Select Database File"),
            owner="advanced"))
        self._add(SettingsRow(
            ACTION, key="pb_rebuild", title=_tr("Rebuild Database (Clownfish)"),
            owner="advanced"))
        saved_ids = tweaks[TweakID.PosterBoard].config_manager.saved_items
        self._add(SettingsRow(
            LIST, key="saved_ids", title=_tr("Saved Configuration IDs"),
            items=[item.to_str() for item in saved_ids] or [
                QCoreApplication.translate("MainWindow", "None")],
            enabled=bool(saved_ids),
            buttons=[_tr("Clear"), _tr("Remove Selected")], owner="advanced"))

        # --- Developer (source builds only) ---
        if self._developer is not None:
            self._add_section(_tr("Developer"))
            self._add_switch(
                "developer_autoreload", _tr("Auto Reload (For changes)"),
                self._developer.autoReload)
            self._add(SettingsRow(
                ACTION, key="developer_restart", title=_tr("Restart app")))
            self._add(SettingsRow(NOTE, key="developer_status", title=""))

        # --- Support / About ---
        self._add_section(_tr("Support"))
        self._add(SettingsRow(ACTION, key="app_log", title=_tr("App Log")))
        self._add_section(_tr("About"))
        self._add(SettingsRow(ACTION, key="about", title=_tr("About GoldenNugget")))

        if self._history_built:
            self._add_history_rows()

    def _rebuild_rows(self) -> None:
        self._build_rows()
        self.model.set_rows(self._all_rows)
        self._apply_filter()
        if self._history_built:
            self._refresh_history()

    # ------------------------------------------------------------------
    # filtering / navigation / theme
    # ------------------------------------------------------------------

    def _apply_filter(self, *_args) -> None:
        query = self.search.text()
        self.model.set_filter(query)
        self.view.set_empty_hint(
            _tr("No settings match your search.") if query.strip() else "")

    def nav_categories(self) -> list:
        categories = []
        for row in self._all_rows:
            if row.kind == COLLAPSE or (row.kind == SECTION and not row.owner):
                categories.append((row.title, lambda key=row.key:
                                   self.jump_to_category(key)))
        return categories

    def jump_to_category(self, key: str) -> None:
        row = self._rows.get(key)
        if row is None:
            return
        if row.kind == COLLAPSE and not row.expanded:
            self._on_section_expanded(key, True)
        for index, candidate in enumerate(self.model.rows()):
            if candidate is row:
                self.view.jump_to_row(index)
                return

    def _retheme(self) -> None:
        self._sync_accent_row()
        self.view.apply_theme()
        self._applied_theme_revision = self._tm.revision

    def _sync_accent_row(self) -> None:
        row = self._rows.get("accent")
        if row is None:
            return
        names = list(ACCENT_PRESETS)
        current = self._tm.accent_name
        row.value = row.items[names.index(current)] if current in names else ""
        self.model.refresh_row(row)

    def showEvent(self, event):
        super().showEvent(event)
        if self._tm.revision != self._applied_theme_revision:
            self._retheme()
        row = self._rows.get("incompatible_tweaks")
        if row is not None:
            checked = self.window.settings.value(
                "enable_incompatible_tweaks", False, type=bool)
            if row.checked != checked:
                row.checked = checked
                self.model.refresh_row(row)
        if self._first_show:
            self._first_show = False
            self.setFocus(Qt.OtherFocusReason)

    # ------------------------------------------------------------------
    # actions coming from QML
    # ------------------------------------------------------------------

    def _on_row_toggled(self, key: str, checked: bool) -> None:
        row = self._rows.get(key)
        handler = self._switch_handlers.get(key)
        if handler is None:
            if row is not None:
                row.checked = not checked
                self.model.refresh_row(row)
            return
        result = handler(checked)
        if row is not None:
            row.checked = bool(checked) if result is not False else not checked
            self.model.refresh_row(row)

    def _on_row_activated(self, key: str) -> None:
        handler = self._action_handlers.get(key)
        if handler is not None:
            handler()

    def _on_row_button(self, key: str, index: int) -> None:
        handlers = self._button_handlers.get(key, [])
        if 0 <= index < len(handlers):
            handlers[index]()

    def _on_option_selected(self, key: str, index: int) -> None:
        handler = self._option_handlers.get(key)
        if handler is not None:
            handler(index)

    def _on_list_item_selected(self, key: str, index: int) -> None:
        row = self._rows.get(key)
        if row is None:
            return
        row.selected = index
        self.model.refresh_row(row)

    def _on_row_text(self, key: str, text: str) -> None:
        if key == "history_search":
            self._history_query = text
            self._refresh_history()

    def _on_section_expanded(self, key: str, expanded: bool) -> None:
        if key != "advanced":
            return
        self._advanced_expanded = bool(expanded)
        self.window.settings.setValue("advanced_settings_expanded", expanded)
        self.window.settings.sync()
        self.model.set_expanded(key, expanded)
        pages = getattr(self.window, "ios_pages", None)
        if pages is not None and hasattr(self.window, "ios_nav"):
            QTimer.singleShot(
                0, lambda: self.window._update_shared_nav(pages.currentIndex()))

    # ------------------------------------------------------------------
    # switch handlers
    # ------------------------------------------------------------------

    def _setting_handler(self, pref_attr: str):
        pref = self.window.device_manager.pref_manager

        def handler(checked: bool):
            setattr(pref, pref_attr, checked)
            self.window.settings.setValue(pref_attr, checked)
            sync_dependencies = getattr(self, "_sync_setting_dependencies", None)
            if callable(sync_dependencies):
                sync_dependencies()
            self.window._sync_settings()

        return handler

    def _on_simple_glass_toggled(self, checked):
        from PySide6.QtWidgets import QApplication

        self.window.settings.setValue("liquid/simple_glass", checked)
        QApplication.instance().setProperty("liquid_simple_glass", checked)
        from awesomeui.liquid.controls import refresh_card_highlights

        refresh_card_highlights()

    def _on_tweak_click_anywhere_toggled(self, checked):
        self.window.settings.setValue("tweak_click_anywhere", checked)
        self.window._sync_settings()
        self.view.set_whole_card_toggle(checked)
        built_page = getattr(self.window, "built_page", None)
        if built_page is None:
            return
        for name in ("ios_tweaks", "ios_daemons", "ios_statusbar"):
            page = built_page(name)
            if page is None:
                continue
            content = getattr(page, "content", None)
            if content is not None and hasattr(content, "set_whole_card_toggle"):
                content.set_whole_card_toggle(checked)

    def _on_incompatible_tweaks_toggled(self, checked):
        from src.gui.ios.tweaks import IOSSectionContent

        self.window.settings.setValue("enable_incompatible_tweaks", checked)
        self.window.settings.setValue("incompatible_tweaks_choice_done", True)
        self.window.settings.sync()
        for content in self.window.findChildren(IOSSectionContent):
            if content._inner is not None:
                content.rebuild()
        # The main Tweaks page renders through QML, not IOSSectionContent.
        built_page = getattr(self.window, "built_page", None)
        tweaks_page = built_page("ios_tweaks") if built_page is not None else None
        if tweaks_page is not None:
            tweaks_page.rebuild()

    def _on_ignore_pb_frame_limit(self, checked):
        set_ignore_frame_limit(checked)
        self.window.settings.setValue("ignore_pb_frame_limit", checked)
        self.window._sync_settings()

    def _on_backup_cache_toggled(self, checked: bool) -> bool:
        pref = self.window.device_manager.pref_manager
        if checked:
            reply = ask_confirmation(
                self.window,
                "Enable Fast Backup Cache?",
                "WARNING: The cached backup feature is experimental and, when it "
                "fails, can leave your device without wallpaper data or on the "
                "Setup screen.\n\n"
                "Enable the fast backup cache anyway?",
                confirm_text=_tr("Enable Cache"),
                destructive=True)
            if not reply:
                return False
        pref.use_backup_cache = checked
        self.window.settings.setValue("use_backup_cache", checked)
        self.window._sync_settings()
        return True

    def _on_afc_media_toggled(self, checked: bool) -> None:
        pref = self.window.device_manager.pref_manager
        if checked and pref.use_backup_cache:
            QMessageBox.warning(
                self.window,
                _tr("Fast Backup Cache is on"),
                _tr("The Fast Backup Cache also uses the AFC (parallel) media "
                    "channel for photos, so this switch has no effect while the "
                    "cache is on. Turn the cache off to use it on the standard "
                    "backup path."))
        pref.use_afc_media = checked
        self.window.settings.setValue("use_afc_media", checked)
        self.window._sync_settings()

    # ------------------------------------------------------------------
    # language / accent
    # ------------------------------------------------------------------

    def _on_lang_selected(self, index: int) -> None:
        if not 0 <= index < len(self.lang_indexes):
            return
        new_lang = self.lang_indexes[index]
        current_choice = self.window.settings.value("locale_code", "", type=str) or ""
        row = self._rows.get("language")
        if row is not None:
            row.value = row.options[index]
            self.model.refresh_row(row)
        if new_lang != current_choice:
            self.window.translator.set_new_language(new_lang)
            # QML strings are translated when the rows are built.
            self._rebuild_rows()

    def _on_accent_selected(self, index: int) -> None:
        names = list(ACCENT_PRESETS)
        if not 0 <= index < len(names):
            return
        self._tm.set_accent(names[index])
        row = self._rows.get("accent")
        if row is not None:
            row.value = row.items[index]
            self.model.refresh_row(row)

    # ------------------------------------------------------------------
    # device rows
    # ------------------------------------------------------------------

    def _on_reset_pairing_clicked(self):
        if self.window.device_manager.data_singleton.current_device is None:
            QMessageBox.information(
                self.window,
                _tr("Pairing Reset"),
                _tr("No device selected."),
            )
            return
        current = getattr(self, "_reset_pairing_thread", None)
        if current is not None and getattr(current, "isRunning", lambda: False)():
            # already resetting — never spawn a second thread over the device
            return
        thread = ResetPairingThread(self.window.device_manager)
        # Hold the thread on this page like the other workers (ApplyThread,
        # RefreshDevicesThread, RestoreCacheThread, PasscodeThemeWriteThread):
        # a bare local reference lets the Python wrapper be garbage-collected
        # while the native thread is still running, which Qt reports as
        # "QThread: Destroyed while thread '' is still running" and aborts.
        self._reset_pairing_thread = thread
        thread.done.connect(self._on_reset_pairing_done)
        thread.finished.connect(self._on_reset_pairing_thread_finished)
        thread.finished.connect(thread.deleteLater)
        thread.start()

    def _on_reset_pairing_thread_finished(self):
        # run() returned, so the native thread is done; drop the page's
        # reference (deleteLater is already queued via the other connection).
        try:
            self._reset_pairing_thread = None
        except Exception:
            pass

    def _on_reset_pairing_done(self, ok: bool, error: str):
        title = _tr("Pairing Reset")
        if ok:
            QMessageBox.information(
                self.window,
                title,
                _tr("Your device's pairing was successfully reset. "
                    "Refresh the device list before applying."))
        else:
            QMessageBox.critical(
                self.window,
                title,
                _tr("Failed to reset device pairing: %1").replace("%1", error))

    def _on_mobile_helper_clicked(self):
        self.window.show_ios_page(16)

    # ------------------------------------------------------------------
    # backup rows
    # ------------------------------------------------------------------

    def _custom_backup_dir_value(self) -> str:
        try:
            return str(self.window.settings.value(
                "backup_storage_dir", "", type=str)).strip()
        except Exception:
            return ""

    def _default_backup_dir_text(self) -> str:
        try:
            from src.restore.storage import cache_base

            return str(cache_base())
        except Exception:
            return _tr("Default (system drive)")

    def _refresh_backup_location_row(self) -> None:
        row = self._rows.get("backup_location")
        if row is None:
            return
        custom = self._custom_backup_dir_value()
        row.value = custom if custom else self._default_backup_dir_text()
        row.buttons = ([_tr("Browse")]
                       + ([_tr("Reset to Default")] if custom else []))
        self.model.refresh_row(row)

    def _on_backup_location_browse(self):
        current = self._custom_backup_dir_value()
        folder = QFileDialog.getExistingDirectory(
            self.window,
            _tr("Choose Backup/Cache Location"),
            current if current else str(Path.home()),
        )
        if not folder:
            return
        self.window.settings.setValue("backup_storage_dir", folder)
        self.window._sync_settings()
        self._refresh_backup_location_row()

    def _on_backup_location_reset(self):
        self.window.settings.remove("backup_storage_dir")
        self.window._sync_settings()
        self._refresh_backup_location_row()

    def _on_restore_data_clicked(self):
        reply = ask_confirmation(
            self.window,
            "Restore Data From Backup?",
            "This restores photos, messages, contacts and settings from the "
            "last protective backup on this computer.\n\n"
            "Applied tweaks and GoldenNugget wallpapers are KEPT.\n\n"
            "Make sure the iPhone is connected, unlocked and awake, "
            "then do you want to continue?",
            confirm_text=_tr("Restore Data"))
        if not reply:
            return
        self.window._start_cache_restore()

    # ------------------------------------------------------------------
    # user data migration
    # ------------------------------------------------------------------

    def _on_migrate_data_clicked(self):
        from src.gui.dialogs.data_migration import migrate_now, restart_application

        if not migrate_now(self.window):
            return
        self.window._sync_settings()
        # The row only describes a pending move; drop it once there is none.
        self.model.remove_row("data_migration")
        self._rows.pop("data_migration", None)
        self._all_rows = [row for row in self._all_rows
                          if row.key != "data_migration"]
        # Every path in this process was resolved against the old folder, so
        # continue in a fresh process rather than half-switched.
        if not restart_application():
            QMessageBox.warning(
                self,
                _tr("Restart GoldenNugget"),
                _tr("Your data was moved. Restart GoldenNugget to use the new "
                    "folder."))

    # ------------------------------------------------------------------
    # PosterBoard database
    # ------------------------------------------------------------------

    def _refresh_pb_database_row(self) -> None:
        row = self._rows.get("pb_database")
        if row is None:
            return
        row.value = self.pb_db_lbl.text()
        self.model.refresh_row(row)

    def _on_pb_get_db(self):
        from src.gui.dialogs import PosterBoardDBWizard

        current = self.window.device_manager.data_singleton.current_device
        if current is None:
            QMessageBox.warning(
                self, _tr("Get Database"),
                QCoreApplication.translate("QCoreApplication", "Please connect a device."))
            return
        wizard = PosterBoardDBWizard(
            current.udid, self.pb_db_lbl, self._refresh_saved_ids)
        wizard.exec()
        self._refresh_pb_database_row()

    def _on_pb_select_db(self):
        from PySide6.QtWidgets import QFileDialog as FD

        selected_file, _ = FD.getOpenFileName(
            self, _tr("Select PBFPosterExtensionDataStoreSQLiteDatabase File"),
            "", "*.sqlite3", options=FD.ReadOnly)
        if selected_file in (None, ""):
            tweaks[TweakID.PosterBoard].config_manager.database = None
            self.pb_db_lbl.setText(_tr("sqlite: None"))
            self._refresh_pb_database_row()
        else:
            # update_database_file RAISES on a rejected database; without this
            # the exception escapes the slot and lands in the crash handler,
            # which is what the user saw instead of an explanation.
            try:
                if not tweaks[TweakID.PosterBoard].config_manager.update_database_file(
                        selected_file, self.window.device_manager.get_current_device_udid()):
                    QMessageBox.critical(
                        self, QCoreApplication.translate("QtCore.QCoreApplication", "Error!"),
                        _tr("The database is not of the correct format!"))
                    return
            except NuggetException as e:
                QMessageBox.critical(self, _tr("Error!"), str(e), e.detailed_text or "")
                return
            self.pb_db_lbl.setText(_tr("sqlite: Selected"))
            self._refresh_pb_database_row()

    def _on_pb_rebuild(self):
        from src.gui.thread_workers.pb_worker import PBRebuildThread

        current = self.window.device_manager.data_singleton.current_device
        if current is None:
            QMessageBox.warning(
                self, _tr("Rebuild Database"),
                QCoreApplication.translate("QCoreApplication", "Please connect a device."))
            return
        confirm = ask_confirmation(
            self,
            _tr("Rebuild Database"),
            _tr("Repack all Marble/Lavender wallpapers already on this device "
                "into the Clownfish format (enables the Depth effect) in place?\n\n"
                "Mercury spatial posters and every other family are left "
                "untouched.\n\nThe device must be unlocked and have Find My "
                "turned off, and it will restart when the rebuild finishes."),
            confirm_text=_tr("Rebuild Database"))
        if not confirm:
            return
        worker = PBRebuildThread(manager=self.window.device_manager, udid=current.udid)
        self._pb_rebuild_thread = worker  # keep a strong ref while running
        prog = QProgressDialog(_tr("Rebuilding wallpapers..."), "", 0, 0, self)
        prog.setWindowTitle(_tr("Rebuild Database"))
        prog.setWindowModality(Qt.WindowModal)
        prog.setCancelButton(None)
        prog.setMinimumDuration(0)

        def _on_finish(ok: bool, msg: str):
            prog.close()
            if ok:
                # Defer past the progress dialog's nested event loop so the
                # modal result box is not opened from inside it.
                QTimer.singleShot(0, lambda: QMessageBox.information(
                    self, _tr("Rebuild Database"), msg or _tr("Done.")))

        worker.progress.connect(prog.setLabelText)
        worker.request_text.connect(self.window.on_password_request)
        worker.choice_prompt.connect(self.window.on_choice_prompt)
        worker.alert.connect(self.window.alert_message)
        worker.finished_with_result.connect(_on_finish)
        worker.finished.connect(worker.deleteLater)
        worker.start()
        prog.exec()

    # ------------------------------------------------------------------
    # saved configuration ids
    # ------------------------------------------------------------------

    def _refresh_saved_ids(self) -> None:
        row = self._rows.get("saved_ids")
        if row is None:
            return
        saved_ids = tweaks[TweakID.PosterBoard].config_manager.saved_items
        row.selected = -1
        row.enabled = bool(saved_ids)
        row.items = ([item.to_str() for item in saved_ids]
                     or [QCoreApplication.translate("MainWindow", "None")])
        self.model.refresh_row(row)

    def _on_clear_saved_ids(self):
        confirm = ask_confirmation(
            self,
            _tr("Clear Saved IDs"),
            _tr("Clear all saved configuration IDs?"),
            confirm_text=_tr("Clear IDs"),
            destructive=True)
        if not confirm:
            return
        tweaks[TweakID.PosterBoard].config_manager.saved_items.clear()
        self._refresh_saved_ids()

    def _on_remove_selected_id(self):
        row = self._rows.get("saved_ids")
        index = row.selected if row is not None else -1
        saved_ids = tweaks[TweakID.PosterBoard].config_manager.saved_items
        if 0 <= index < len(saved_ids):
            saved_ids.pop(index)
            self._refresh_saved_ids()

    # ------------------------------------------------------------------
    # operation history
    # ------------------------------------------------------------------

    def _add_history_rows(self) -> None:
        self._add_section(_tr("Operation History"))
        self._add(SettingsRow(
            TEXTFIELD, key="history_search",
            title=_tr("Search history..."), value=self._history_query))
        self._add(SettingsRow(
            COMBO, key="history_mode",
            options=[_tr("All operations"), _tr("Apply"), _tr("Reset")],
            value=_tr({"all": "All operations", "apply": "Apply",
                       "reset": "Reset"}[self._history_mode])))
        self._add(SettingsRow(
            COMBO, key="history_result",
            options=[_tr("All results"), _tr("Success"), _tr("Failed")],
            value=_tr({"all": "All results", "success": "Success",
                       "failed": "Failed"}[self._history_result])))
        self._add(SettingsRow(
            ACTION, key="history_reset", title=_tr("Reset Filters")))
        self._add(SettingsRow(NOTE, key="history_count", title=""))
        self._add(SettingsRow(
            LIST, key="history_entries", title="", items=[]))
        self._add(SettingsRow(
            ACTION, key="history_clear", title=_tr("Clear History")))
        self._action_handlers["history_reset"] = self._reset_history_filters
        self._action_handlers["history_clear"] = self._clear_history

    def _make_history_section(self):
        """Append the (optional) Operation History section."""
        if self._history_built:
            return
        before = len(self._all_rows)
        self._history_built = True
        self._add_history_rows()
        # The model holds its own copy of the rows; hand it the new tail so
        # the section appears without rebuilding the whole page.
        self.model.append_rows(self._all_rows[before:])
        self._refresh_history()

    def _on_history_mode_selected(self, index: int) -> None:
        values = ("all", "apply", "reset")
        if 0 <= index < len(values):
            self._history_mode = values[index]
            row = self._rows.get("history_mode")
            if row is not None:
                row.value = row.options[index]
                self.model.refresh_row(row)
            self._refresh_history()

    def _on_history_result_selected(self, index: int) -> None:
        values = ("all", "success", "failed")
        if 0 <= index < len(values):
            self._history_result = values[index]
            row = self._rows.get("history_result")
            if row is not None:
                row.value = row.options[index]
                self.model.refresh_row(row)
            self._refresh_history()

    def _refresh_history(self, *_args):
        from datetime import datetime

        from src.controllers.apply_history import load_history

        count_row = self._rows.get("history_count")
        entries_row = self._rows.get("history_entries")
        if count_row is None or entries_row is None:
            return
        query = self._history_query.strip().casefold()
        mode_filter = self._history_mode
        result_filter = self._history_result
        matches = []
        for item in reversed(load_history()):
            if mode_filter != "all" and item.get("mode") != mode_filter:
                continue
            if result_filter == "success" and not item.get("success"):
                continue
            if result_filter == "failed" and item.get("success"):
                continue
            haystack = " ".join(str(item.get(key, "")) for key in
                                ("timestamp", "mode", "device", "model", "ios", "error"))
            if query and query not in haystack.casefold():
                continue
            matches.append(item)
        entries = matches[:10]
        if matches:
            if len(matches) > len(entries):
                count_row.title = _tr("Showing {0} of {1} operations").format(
                    len(entries), len(matches))
            else:
                count_row.title = _tr("{0} operations found").format(len(matches))
        elif query or mode_filter != "all" or result_filter != "all":
            count_row.title = _tr("No matching operations")
        else:
            count_row.title = _tr("No operations recorded yet")
        texts = []
        for item in entries:
            try:
                when = datetime.fromisoformat(
                    item.get("timestamp", "")).astimezone().strftime("%Y-%m-%d %H:%M")
            except (ValueError, TypeError):
                when = item.get("timestamp", "")
            mode = _tr("Apply") if item.get("mode") == "apply" else _tr("Reset")
            result = _tr("Success") if item.get("success") else _tr("Failed")
            text = (f"{when}  •  {mode}  •  {item.get('device', 'Unknown device')}"
                    f"  •  {device_os_name(item.get('model', ''))} {item.get('ios', '?')}"
                    f"  •  {result}")
            if item.get("error"):
                text += f"\n{item['error']}"
            texts.append(text)
        entries_row.selected = -1
        entries_row.items = texts or [_tr(
            "No matching operations." if (query or mode_filter != "all"
                                          or result_filter != "all")
            else "No operations recorded yet.")]
        self.model.refresh_row(count_row)
        self.model.refresh_row(entries_row)

    def _reset_history_filters(self):
        self._history_query = ""
        self._history_mode = "all"
        self._history_result = "all"
        search_row = self._rows.get("history_search")
        if search_row is not None:
            search_row.value = ""
        for key, index in (("history_mode", 0), ("history_result", 0)):
            row = self._rows.get(key)
            if row is not None:
                row.value = row.options[index]
        self._refresh_history()

    def _clear_history(self):
        from src.controllers.apply_history import clear_history

        clear_history()
        self._refresh_history()

    # ------------------------------------------------------------------
    # developer
    # ------------------------------------------------------------------

    def _on_developer_autoreload(self, checked: bool) -> None:
        if self._developer is not None:
            self._developer.setAutoReload(checked)

    def _sync_developer_row(self, enabled: bool) -> None:
        row = self._rows.get("developer_autoreload")
        if row is None:
            return
        row.checked = bool(enabled)
        self.model.refresh_row(row)

    def _on_developer_status(self, text: str) -> None:
        row = self._rows.get("developer_status")
        if row is None:
            return
        row.title = text
        self.model.refresh_row(row)

    # ------------------------------------------------------------------
    # about
    # ------------------------------------------------------------------

    def show_about(self):
        from src.gui.dialogs import AboutProgramDialog

        dialog = AboutProgramDialog(self.window)
        dialog.exec()

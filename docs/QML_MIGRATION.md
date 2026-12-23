# QML Migration Tracker

The GUI is being moved from **QtWidgets** to **QtQuick/QML**. This file is the
inventory of everything that still builds UI with QtWidgets, so the migration
can be tracked instead of rediscovered.

Every GoldenNugget-owned module that still builds QtWidgets UI carries a
marker comment near the top:

```python
# QML-MIGRATION (to be rewritten): QtWidgets UI -> QtQuick/QML. See docs/QML_MIGRATION.md.
# QML-MIGRATION (host to be rewritten): content is QML; the QtWidgets host/chrome -> QtQuick/QML. See docs/QML_MIGRATION.md.
```

When a module is fully migrated, **delete its marker and update its row here**.
`grep -rn "QML-MIGRATION" src/` lists what is left. Do not add markers to the
vendored `awesomeui/` package (see below).

## Status legend

| Status | Meaning |
|---|---|
| `REWRITE` | The UI is built with QtWidgets (widgets/layouts/dialogs). Full rewrite to QML. |
| `HOST` | Page content is already drawn by QML (through `QQuickWidget`). Only the QtWidgets host wrapper, page chrome and native dialogs remain. |
| `QML` | Already QtQuick/QML. Done. |
| `GLUE` | QtWidgets is only used for app bootstrap, the tray icon, native `QMessageBox`/`QFileDialog` prompts, clipboard or thread-worker dialogs. Not a page; no marker. |

Current snapshot: **1 `REWRITE`**, **12 `HOST`**, **73 QML views**, **25 vendored
awesomeUI widget modules**, and the QtWidgets glue listed below.

## Shell / window layer

| Module | Status | Notes |
|---|---|---|
| `src/gui/main_window.py` | `HOST` | `QMainWindow` shell, page stack, lazy pages, chrome install. |
| `src/gui/main_window_mixins.py` | `HOST` | Device bar, settings/apply mixins, `QMessageBox` alerts. |
| `src/gui/experience.py` | `HOST` | `LiquidExperience`: nav bar, workspace panel, dock frames, glass panels. |
| `src/gui/window_chrome.py` | `HOST` | Frameless title strip, caption buttons, drag/resize edges, rounded-corner mask. |
| `src/gui/loading_screen.py` | `HOST` | `LoadingOverlay` widget hosting `loading_overlay.qml`. |
| `src/gui/crash_ui.py` | `QML` | `CrashDialog` is a `QQuickView` (`crash_dialog.qml`); the `QApplication` presenter is bootstrap glue. |

`src/gui/page_stack.py` is the transitional single-scene stack: one
`QQuickWidget` holds every migrated page as a QML item, and the legacy widget
stack inside it is deleted once the last page is ported.

## Pages (`src/gui/ios`)

| Module | Status | Notes |
|---|---|---|
| `home.py` | `QML` | `IOSHomePage`: device selector, feature tile grid, preset banner. |
| `apply.py` | `QML` | `IOSApplyPage`. |
| `catalog.py` | `QML` | `IOSCatalogPage` widget embedding the QML-backed `CatalogDialog` (embedded mode). |
| `connect_placeholder.py` | `HOST` | `ConnectDevicePlaceholder` around `connect_placeholder.qml`. |
| `passcode_theme.py` | `QML` | `IOSPasscodeThemePage`. |
| `presets.py` | `QML` | `IOSPresetsPage` (`presets.qml`) with a Python controller and list model. |
| `support_panel.py` | `QML` | `SupportPanel` + `CommunityLinks` in QML; credit/avatar models stay in Python. |
| `device_twin.py` | `QML` | `DeviceTwinDialog` (`device_twin_dialog.qml`) on a `QmlWindow`. |
| `device_details.py` | `QML` | Storage/battery metrics in `device_details.qml`. |
| `device_preview.py` | `QML` | `DevicePreview` around `device_preview.qml`; the device fetch worker stays in Python. |
| `risk_panel.py` | `HOST` | `RiskPanel` around `risk_panel.qml`. |
| `operation_result.py` | `QML` | `OperationResultCard` around `operation_result.qml`. |
| `restore_progress.py` | `QML` | `RestoreProgressCard` around `restore_progress.qml`; stage/status state machine and widget proxies stay in Python. |
| `find_my_warning.py` | `QML` | `FindMyWarningCard` around `find_my_warning.qml`. |
| `control_guide.py` | `HOST` | `ControlGuideCard` around `control_guide.qml`. |
| `feature_news.py` | `HOST` | `NewBadge` around `new_badge.qml`; `control_title` helper. |
| `nugget_logo.py` | `QML` | `NuggetLogo` around `nugget_logo.qml`. |
| `components.py` | `REWRITE` | Shared input dialogs (QtWidgets) and compatibility exports; `IOSSummaryDialog` is QML (`apply_summary.qml`). |
| `preset_menu.py` | `QML` | `PresetPopup` child panel and the shared preset action helpers. |
| `settings.py` | `QML` | Page shell + `SettingsListView` (QML); remaining dialogs and chrome. |
| `settings_qml.py` | `QML` | `QQuickWidget` host for `settings_list.qml`. |
| `tweaks.py` | `QML` | Page + section pages hosting the QML tweak list. |
| `tweaks_qml.py` | `QML` | `QQuickWidget` host for `tweak_list.qml` plus the guide card. |
| `daemons.py` | `QML` | Thin page wrapper over `QmlDaemonsContent`. |
| `daemons_qml.py` | `QML` | Master switch/search + `ControlListView`; QtWidgets dialogs. |
| `statusbar.py` | `QML` | Thin page wrapper over `QmlStatusBarContent`. |
| `statusbar_qml.py` | `QML` | Status bar rows via `ControlListView`; QtWidgets dialogs. |
| `templates.py` | `QML` | Page + QML template list; QtWidgets dialogs. |
| `templates_qml.py` | `QML` | `QQuickWidget` host for `template_list.qml`. |
| `supervision.py` | `QML` | Page + QML supervision list; QtWidgets dialogs. |
| `supervision_qml.py` | `QML` | `QQuickWidget` host for `supervision_list.qml`. |
| `icon_themes.py` | `QML` | Page + `QDialog` hosts around the QML icon-theme page and Add Icon form. |
| `icon_themes_qml.py` | `QML` | `QQuickWidget` host for `icon_themes_page.qml` + shared palette. |
| `posterboard.py` | `QML` | Page chrome/tabs/dialogs + QML tendie list and preferences. |
| `posterboard_prefs_qml.py` | `QML` | `ControlListView` host plus choice/color dialogs. |
| `posterboard_qml.py` | `QML` | `QQuickWidget` host for `posterboard_tendies.qml`. |
| `control_list_view.py` | `HOST` | Shared `QQuickWidget` host for `control_list.qml`. |

## Dialogs (`src/gui/dialogs`)

| Module | Status | Notes |
|---|---|---|
| `app_list_dialog.py` | `QML` | `AppListExportDialog` (`app_list_dialog.qml`) on a `QmlWindow`; model, controller and device fetch stay in Python. |
| `apply_preview.py` | `QML` | `ApplyPreviewDialog` (`apply_preview.qml`) on a `QmlWindow`; no QtWidgets host. |
| `bug_report_dialog.py` | `QML` | `BugReportDialog` (`bug_report_dialog.qml`) on a `QmlWindow`; native file/message prompts remain. |
| `confirmation.py` | `QML` | `ConfirmationDialog` (`confirmation_dialog.qml`; base of `update_dialog.py`). |
| `data_migration.py` | `QML` | `DataMigrationDialog` (`data_migration.qml`) on a `QmlWindow`; the move itself stays Qt-free. |
| `device_support.py` | `QML` | `DeviceSupportDialog` (`device_support.qml`) on a `QmlWindow`. |
| `device_twin.py` | `QML` | `DeviceTwinDialog` (`device_twin_dialog.qml`) on a `QmlWindow`. |
| `diagnostics.py` | `QML` | `DiagnosticsDialog` (`diagnostics.qml`) on a `QmlWindow`; native file/message prompts remain. |
| `dialogs.py` | `QML` | `PBHelpDialog` (`pb_help.qml`) and `AboutProgramDialog` (`about_dialog.qml`) on `QmlWindow`s. |
| `file_task.py` | `QML` | `_FileTaskDialog` (`file_task.qml`) on a `QmlWindow`; the worker stays in Python. |
| `icon_pack_downloader.py` | `QML` | `IconPackDownloaderDialog` (`icon_pack_downloader.qml`) on a `QmlWindow`; preview/download logic stays in Python. |
| `linux_deps_dialog.py` | `QML` | Dependency install UI (`linux_deps_dialog.qml`) on a `QmlWindow`; native password/message prompts remain. |
| `log_viewer.py` | `QML` | `LogViewerDialog` (`log_viewer.qml`) on a `QmlWindow`; tail/filter logic stays in Python. |
| `pb_dialog.py` | `QML` | `PosterBoardDBWizard` (`pb_dialog.qml`) on a `QmlWindow`; native message prompts remain. |
| `preset_catalog.py` | `QML` | `CatalogDialog`. |
| `preset_partial_export.py` | `QML` | `PartialExportDialog` (`preset_partial_export.qml`) on a `QmlWindow`. |
| `reset_dialog.py` | `QML` | `ResetDialog` (`reset_dialog.qml`) on a `QmlWindow`. |
| `share_preset.py` | `QML` | `ShareCodeDialog`/`ImportCodeDialog` on `QmlWindow`s; native file/message prompts remain. |
| `tendie_preview_dialog.py` | `HOST` | `TendiePreviewDialog`. |
| `tweak_info.py` | `QML` | `TweakInfoDialog` (`tweak_info.qml`) on a `QmlWindow`. |
| `wallpaper_validation.py` | `QML` | `WallpaperValidationDialog` (`wallpaper_validation.qml`) on a `QmlWindow`; native prompts remain. |
| `whats_new.py` | `QML` | `WhatsNewDialog` (`whats_new_dialog.qml`) on a `QmlWindow`. |
| `mobile_helper_dialog.py` | `QML` | `IOSMobileHelperPage` (`QWidget`) around the QML helper view. |
| `wallpaper_downloader.py` | `QML` | `WallpaperDownloaderDialog` (`wallpaper_downloader.qml`) on a `QmlWindow`. |

`src/gui/dialogs/update_dialog.py` has no QtWidgets import of its own: it
inherits `ConfirmationDialog`, so it migrates together with `confirmation.py`.

## Shared widgets and theme

| Module | Status | Notes |
|---|---|---|
| `src/gui/theme/accent_picker.py` | `QML` | `AccentPicker` around `accent_picker.qml`. |
| `src/gui/widgets.py` | adapter | No QtWidgets import; binds the vendored awesomeUI widgets to the theme. Follows awesomeUI. |
| `src/gui/theme/styles.py` | `GLUE` | QSS templates for QtWidgets; retires with the migration. |
| `src/gui/theme/theme_manager.py` | `GLUE` | Builds the native `QPalette`; retires with the migration. |

## Already QML (`src/gui/qml`)

| File | Used by |
|---|---|
| `GlassCard.qml` | shared QML component (Liquid Glass card surface: tint, sheen, rim, pointer highlight) |
| `SegmentedFilter.qml` | shared QML component (the QML port of the legacy QtWidgets `IOSSegmentedFilter`; used by the tweaks, daemons and PosterBoard pages) |
| `SmoothWheel.qml` | shared QML component |
| `SupportAvatar.qml` | shared QML component |
| `about_dialog.qml` | `dialogs/dialogs.py` |
| `accent_picker.qml` | `theme/accent_picker.py` |
| `app_list_dialog.qml` | `dialogs/app_list_dialog.py` |
| `apply_page.qml` | `ios/apply.py` |
| `apply_preview.qml` | `dialogs/apply_preview.py` |
| `apply_summary.qml` | `ios/components.py` |
| `bug_report_dialog.qml` | `dialogs/bug_report_dialog.py` |
| `community_links.qml` | `ios/support_panel.py` |
| `confirmation_dialog.qml` | `dialogs/confirmation.py` |
| `connect_placeholder.qml` | `ios/connect_placeholder.py` |
| `control_guide.qml` | `ios/control_guide.py` |
| `control_list.qml` | `ios/control_list_view.py`, `ios/daemons_qml.py`, `ios/posterboard.py`, `ios/posterboard_prefs_qml.py`, `ios/statusbar_qml.py` |
| `crash_dialog.qml` | `crash_ui.py` |
| `daemons_page.qml` | `ios/daemons.py`, `ios/daemons_qml.py` |
| `data_migration.qml` | `dialogs/data_migration.py` |
| `device_details.qml` | `ios/device_details.py` |
| `device_preview.qml` | `ios/device_preview.py` |
| `device_support.qml` | `dialogs/device_support.py` |
| `device_twin.qml` | `ios/device_twin.py` |
| `device_twin_dialog.qml` | `dialogs/device_twin.py` |
| `diagnostics.qml` | `dialogs/diagnostics.py` |
| `experience_device_pill.qml` | `experience.py` |
| `experience_update_border.qml` | `experience.py` |
| `file_task.qml` | `dialogs/file_task.py` |
| `find_my_warning.qml` | `ios/find_my_warning.py` |
| `home_cards.qml` | `ios/home.py` |
| `icon_pack_downloader.qml` | `dialogs/icon_pack_downloader.py` |
| `icon_theme_dialog.qml` | `ios/icon_themes.py` |
| `icon_themes_page.qml` | `ios/icon_themes.py`, `ios/icon_themes_qml.py` |
| `import_code_dialog.qml` | `dialogs/share_preset.py` |
| `linux_deps_dialog.qml` | `dialogs/linux_deps_dialog.py` |
| `loading_overlay.qml` | `loading_screen.py` |
| `log_viewer.qml` | `dialogs/log_viewer.py` |
| `mobile_helper.qml` | `dialogs/mobile_helper_dialog.py` |
| `new_badge.qml` | `ios/feature_news.py` |
| `nugget_logo.qml` | `ios/nugget_logo.py` |
| `operation_result.qml` | `ios/operation_result.py` |
| `page_loading.qml` | `main_window.py` |
| `pb_dialog.qml` | `dialogs/pb_dialog.py` |
| `pb_help.qml` | `dialogs/dialogs.py` |
| `posterboard_page.qml` | `ios/posterboard.py` |
| `posterboard_prefs.qml` | `ios/posterboard.py`, `ios/posterboard_prefs_qml.py` |
| `posterboard_reset_dialog.qml` | `ios/posterboard.py` |
| `posterboard_tendies.qml` | `ios/posterboard.py`, `ios/posterboard_qml.py` |
| `posterboard_video.qml` | `ios/posterboard.py` |
| `preset_catalog.qml` | `dialogs/preset_catalog.py` |
| `preset_partial_export.qml` | `dialogs/preset_partial_export.py` |
| `presets.qml` | `ios/presets.py` |
| `progress_dialog.qml` | `main_window_mixins.py` |
| `reset_dialog.qml` | `dialogs/reset_dialog.py`, `ios/posterboard.py` |
| `restore_progress.qml` | `ios/restore_progress.py` |
| `risk_panel.qml` | `ios/risk_panel.py` |
| `settings_list.qml` | `ios/settings.py`, `ios/settings_model.py`, `ios/settings_qml.py` |
| `share_preset.qml` | `dialogs/share_preset.py` |
| `shell_message.qml` | `main_window_mixins.py` |
| `statusbar_choice_dialog.qml` | `ios/statusbar_qml.py` |
| `statusbar_page.qml` | `ios/statusbar.py`, `ios/statusbar_qml.py` |
| `statusbar_value_editor.qml` | `ios/statusbar_qml.py` |
| `submit_preset.qml` | `dialogs/preset_catalog.py` |
| `supervision_list.qml` | `ios/supervision.py`, `ios/supervision_model.py`, `ios/supervision_qml.py` |
| `supervision_text_prompt.qml` | `ios/supervision.py` |
| `support_panel.qml` | `ios/support_panel.py` |
| `template_list.qml` | `ios/templates.py`, `ios/templates_model.py`, `ios/templates_qml.py` |
| `templates_color_picker.qml` | `ios/templates.py` |
| `tendie_preview.qml` | `dialogs/tendie_preview_dialog.py` |
| `tweak_info.qml` | `dialogs/tweak_info.py` |
| `tweak_list.qml` | `ios/control_model.py`, `ios/tweaks_qml.py` |
| `wallpaper_downloader.qml` | `crash_ui.py`, `dialogs/wallpaper_downloader.py` |
| `wallpaper_validation.qml` | `dialogs/wallpaper_validation.py` |
| `whats_new_dialog.qml` | `dialogs/whats_new.py` |
| `window_chrome.qml` | `window_chrome.py` |
| `page_stack.qml` | `page_stack.py` (root of the single QML page stack) |

Their Python models/controllers (`settings_model.py`, `tweaks_model.py`,
`control_model.py`, `templates_model.py`, `supervision_model.py`, …) stay
QtCore-only and are not migration targets.

## QtWidgets glue (no page, no marker)

| Module | QtWidgets use |
|---|---|
| `main_app.py` | `QMessageBox` |
| `src/gui/translator.py` | `QApplication` to install the translator |
| `src/gui/notifications.py` | `QSystemTrayIcon` |
| `src/gui/window_activation.py` | `QApplication`; re-activates embedded `QQuickWidget`s |
| `src/gui/live_translation.py` | Walks the QtWidgets tree to re-translate live; obsolete once pages are QML |
| `src/gui/thread_workers/apply_worker.py` | `QMessageBox` |
| `src/gui/thread_workers/pb_worker.py` | `QMessageBox` |
| `src/gui/ios/contributor_media.py` | `QApplication` (clipboard) |
| `src/gui/ios/developer.py` | `QMessageBox` |
| `src/gui/dialogs/hotload_warning.py` | `QMessageBox` |
| `src/gui/dialogs/posterboard_prompts.py` | Native `QMessageBox`/`QInputDialog` prompts; becomes QML when the pages are |

## Vendored awesomeUI (`awesomeui/`)

`awesomeui/` is imported from the separate awesomeUI project
(`awesomeui/upstream.json` records the source hashes). Its widgets are still
PySide6 QtWidgets and are **also to be rewritten**, but the rewrite belongs
upstream there; do not add markers or local edits here.

- Widget modules to rewrite: `widgets.py`, `controls.py`, `phone_frame.py`,
  `multicombobox.py`, `resizable_image_label.py`,
  `liquid/appearance.py`, `liquid/cards.py`, `liquid/choice_editor.py`,
  `liquid/circle_palette.py`, `liquid/color_editor.py`, `liquid/controls.py`,
  `liquid/dock.py`, `liquid/dock_flight.py`, `liquid/dock_hint.py`,
  `liquid/favorite_feedback.py`, `liquid/navigation.py`, `liquid/panels.py`,
  `liquid/poster_preferences.py`, `liquid/pulse_overlay.py`,
  `liquid/restore_changes_panel.py`, `liquid/reveal.py`,
  `liquid/selection_card.py`, `liquid/value_editor.py`, `liquid/value_entry.py`.
- `liquid/qml_glass_checkbox.py` is already a `QQuickWidget` subclass
  (`GlassCheckBox`); only its host type is QtWidgets.
- `liquid/motion.py` is glue (`QApplication` only).

## Scripts and developer tools (not shipped UI)

| Module | Status | Notes |
|---|---|---|
| `apply_wallpaper.py` | `GLUE` | Standalone script (`QApplication`, `QFileDialog`). |
| `restore_cache.py` | `GLUE` | Standalone recovery script (`QApplication`). |
| `tools/benchmark_simple_glass.py` | `GLUE` | Benchmark harness. |
| `tools/smoke_macos.py` | `GLUE` | Smoke test; imports `QQuickWidget`. |

## How to migrate a module

1. Put the view in a `.qml` file (usually under `src/gui/qml/`) and keep the
   model/controller in Python. Backend logic must stay Qt-free where the
   architecture requires it.
2. Replace the QtWidgets widgets; keep the existing public class/method names
   so callers in `main_window.py` do not change.
3. Delete the `QML-MIGRATION` marker from the module.
4. Update the row here (`REWRITE`/`HOST` → `QML`).

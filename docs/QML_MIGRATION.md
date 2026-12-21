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

Current snapshot: **48 `REWRITE`**, **21 `HOST`**, **11 QML views**, **25 vendored
awesomeUI widget modules**, and the QtWidgets glue listed below.

## Shell / window layer

| Module | Status | Notes |
|---|---|---|
| `src/gui/main_window.py` | `REWRITE` | `QMainWindow` shell, page stack, lazy pages, chrome install. |
| `src/gui/main_window_mixins.py` | `REWRITE` | Device bar, settings/apply mixins, `QMessageBox` alerts. |
| `src/gui/experience.py` | `REWRITE` | `LiquidExperience`: nav bar, workspace panel, dock frames, glass panels. |
| `src/gui/window_chrome.py` | `REWRITE` | Frameless title strip, caption buttons, drag/resize edges, rounded-corner mask. |
| `src/gui/loading_screen.py` | `REWRITE` | `LoadingOverlay` widget. |
| `src/gui/crash_ui.py` | `REWRITE` | `CrashDialog` + the `QApplication` subclass that presents it. |

## Pages (`src/gui/ios`)

| Module | Status | Notes |
|---|---|---|
| `home.py` | `REWRITE` | `IOSHomePage`: device selector, feature tile grid, preset banner. |
| `apply.py` | `REWRITE` | `IOSApplyPage`. |
| `catalog.py` | `REWRITE` | `IOSCatalogPage` embedding `CatalogDialog`. |
| `connect_placeholder.py` | `REWRITE` | `ConnectDevicePlaceholder`. |
| `passcode_theme.py` | `REWRITE` | `IOSPasscodeThemePage`. |
| `presets.py` | `REWRITE` | `IOSPresetsPage` (list, import/export, selection). |
| `support_panel.py` | `REWRITE` | Contributor credit and community links. |
| `device_twin.py` | `REWRITE` | `DeviceTwinView`. |
| `device_details.py` | `REWRITE` | Battery indicator and device details. |
| `device_preview.py` | `REWRITE` | `DevicePreview` (`QLabel`). |
| `risk_panel.py` | `REWRITE` | `RiskPanel`. |
| `operation_result.py` | `REWRITE` | `OperationResultCard`. |
| `restore_progress.py` | `REWRITE` | `RestoreProgressCard`. |
| `find_my_warning.py` | `REWRITE` | `FindMyWarningCard`. |
| `control_guide.py` | `REWRITE` | `ControlGuideCard`. |
| `feature_news.py` | `REWRITE` | Badge/`control_title` helpers on widget layouts. |
| `nugget_logo.py` | `REWRITE` | `NuggetLogo` (`QLabel`). |
| `viewport_rows.py` | `REWRITE` | Viewport-based row helpers for widget lists. |
| `components.py` | `REWRITE` | Shared input/summary dialogs and compatibility exports. |
| `preset_menu.py` | `REWRITE` | `PresetPopup` child panel and the shared preset action helpers. |
| `settings.py` | `HOST` | Page shell + `SettingsListView` (QML); remaining dialogs and chrome. |
| `settings_qml.py` | `HOST` | `QQuickWidget` host for `settings_list.qml`. |
| `tweaks.py` | `HOST` | Page + section pages hosting the QML tweak list. |
| `tweaks_qml.py` | `HOST` | `QQuickWidget` host for `tweak_list.qml` plus the guide card. |
| `daemons.py` | `HOST` | Thin page wrapper over `QmlDaemonsContent`. |
| `daemons_qml.py` | `HOST` | Master switch/search + `ControlListView`; QtWidgets dialogs. |
| `statusbar.py` | `HOST` | Thin page wrapper over `QmlStatusBarContent`. |
| `statusbar_qml.py` | `HOST` | Status bar rows via `ControlListView`; QtWidgets dialogs. |
| `templates.py` | `HOST` | Page + QML template list; QtWidgets dialogs. |
| `templates_qml.py` | `HOST` | `QQuickWidget` host for `template_list.qml`. |
| `supervision.py` | `HOST` | Page + QML supervision list; QtWidgets dialogs. |
| `supervision_qml.py` | `HOST` | `QQuickWidget` host for `supervision_list.qml`. |
| `icon_themes.py` | `HOST` | Page + `QDialog` hosts around the QML icon-theme page and Add Icon form. |
| `icon_themes_qml.py` | `HOST` | `QQuickWidget` host for `icon_themes_page.qml` + shared palette. |
| `posterboard.py` | `HOST` | Page chrome/tabs/dialogs + QML tendie list and preferences. |
| `posterboard_prefs_qml.py` | `HOST` | `ControlListView` host plus choice/color dialogs. |
| `posterboard_qml.py` | `HOST` | `QQuickWidget` host for `posterboard_tendies.qml`. |
| `control_list_view.py` | `HOST` | Shared `QQuickWidget` host for `control_list.qml`. |

## Dialogs (`src/gui/dialogs`)

| Module | Status | Notes |
|---|---|---|
| `app_list_dialog.py` | `HOST` | `QDialog` host around `app_list_dialog.qml`; model, controller and device fetch stay in Python. |
| `apply_preview.py` | `REWRITE` | `ApplyPreviewDialog` (`QTreeWidget`). |
| `bug_report_dialog.py` | `REWRITE` | `BugReportDialog`. |
| `confirmation.py` | `REWRITE` | `ConfirmationDialog` (base of `update_dialog.py`). |
| `data_migration.py` | `REWRITE` | `DataMigrationDialog`. |
| `device_support.py` | `REWRITE` | `DeviceSupportDialog`. |
| `device_twin.py` | `REWRITE` | `DeviceTwinDialog`. |
| `diagnostics.py` | `REWRITE` | `DiagnosticsDialog`. |
| `dialogs.py` | `REWRITE` | `PBHelpDialog`, `AboutProgramDialog`. |
| `file_task.py` | `REWRITE` | `_FileTaskDialog`. |
| `icon_pack_downloader.py` | `REWRITE` | `IconPackDownloaderDialog` + `_ThemeCard`. |
| `linux_deps_dialog.py` | `REWRITE` | Dependency install UI + `_ProgressDialog`. |
| `log_viewer.py` | `REWRITE` | `LogViewerDialog`. |
| `pb_dialog.py` | `REWRITE` | `PosterBoardDBWizard` (`QWizard`). |
| `preset_catalog.py` | `REWRITE` | `CatalogDialog`. |
| `preset_partial_export.py` | `REWRITE` | `PartialExportDialog`. |
| `reset_dialog.py` | `REWRITE` | `ResetDialog`. |
| `share_preset.py` | `REWRITE` | `_ThemedDialog` and the share/import UI. |
| `tendie_preview_dialog.py` | `REWRITE` | `TendiePreviewDialog`. |
| `tweak_info.py` | `REWRITE` | `TweakInfoDialog`. |
| `wallpaper_validation.py` | `REWRITE` | `WallpaperValidationDialog`. |
| `whats_new.py` | `REWRITE` | `WhatsNewDialog`. |
| `mobile_helper_dialog.py` | `HOST` | `IOSMobileHelperPage` (`QWidget`) around the QML helper view. |
| `wallpaper_downloader.py` | `HOST` | `QDialog` host around `wallpaper_downloader.qml`. |

`src/gui/dialogs/update_dialog.py` has no QtWidgets import of its own: it
inherits `ConfirmationDialog`, so it migrates together with `confirmation.py`.

## Shared widgets and theme

| Module | Status | Notes |
|---|---|---|
| `src/gui/theme/accent_picker.py` | `REWRITE` | `AccentPicker` widget (row of preset buttons). |
| `src/gui/widgets.py` | adapter | No QtWidgets import; binds the vendored awesomeUI widgets to the theme. Follows awesomeUI. |
| `src/gui/theme/styles.py` | `GLUE` | QSS templates for QtWidgets; retires with the migration. |
| `src/gui/theme/theme_manager.py` | `GLUE` | Builds the native `QPalette`; retires with the migration. |

## Already QML (`src/gui/qml`)

| File | Used by |
|---|---|
| `settings_list.qml` | `settings_qml.py` |
| `tweak_list.qml` | `tweaks_qml.py` |
| `control_list.qml` | `control_list_view.py` (daemons, status bar, PosterBoard prefs) |
| `template_list.qml` | `templates_qml.py` |
| `supervision_list.qml` | `supervision_qml.py` |
| `icon_themes_page.qml` | `icon_themes_qml.py` |
| `icon_theme_dialog.qml` | `icon_themes.py` (`IconThemeDialog`) |
| `app_list_dialog.qml` | `app_list_dialog.py` (`AppListExportDialog`) |
| `posterboard_tendies.qml` | `posterboard_qml.py` |
| `mobile_helper.qml` | `mobile_helper_dialog.py` |
| `wallpaper_downloader.qml` | `wallpaper_downloader.py` |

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

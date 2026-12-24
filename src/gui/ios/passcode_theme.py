"""Passcode Themes: import a ``.passthm`` keypad theme and write it to the
device through the cross-platform AirLift driver (``src.airlift``).

The page stages the theme images (``src.tweaks.passcode_theme``) into the
exact file names the passcode keypad expects and pushes them into
``/var/mobile/Library/Caches/TelephonyUI-10`` (or the 9/8 variant for older
iOS). AirLift can only create **new** files — existing names are reported as
skipped, so re-applying the same theme over itself is a no-op.

The view lives in ``src/gui/qml/passcode_theme.qml``; this module keeps the
write thread and every decision (which theme, which options, which device).
"""


from __future__ import annotations

import asyncio
import logging
import os
import traceback
from typing import Optional

from PySide6.QtCore import Property, QCoreApplication, QObject, QThread, Signal, Slot
from PySide6.QtWidgets import QFileDialog, QMessageBox

from simpleidevice.exceptions import (
    FatalPairingError,
    NotPairedError,
    PairingDialogResponsePendingError,
    PasswordRequiredError,
    UserDeniedPairingError,
)
from awesomeui.liquid.controls import PAGE_BOTTOM_INSET
from src.devicemanagement.passcode_support import (
    current_passcode_theme_reason,
    passcode_theme_unavailable_reason,
)
from src.gui.qml_support import QmlPage

# NOTE: ``src.airlift`` and ``src.devicemanagement.session`` are imported lazily
# inside PasscodeThemeWriteThread.run(). Together they pull the whole
# pymobiledevice3 lockdown stack (plus IPython/questionary) — ~400 ms — and this
# page module is imported at startup, before any theme is ever written.
from src.tweaks.passcode_theme import (
    KEYPAD_LOCALES_ALL,
    PASSTHME_TARGETS_ALL,
    PasscodeThemeError,
    parse_passthm,
    stage_files,
    theme_size,
)
from src.utils.thread_affinity import pin_backend_thread

_NUGGET = "Nugget"


class PasscodeThemeWriteThread(QThread):
    """Background writer: AirLift the staged theme onto the device."""

    progress = Signal(str)
    done = Signal(bool, str)

    def __init__(self, udid: str, theme_path: str, key_digits: int,
                 locale: str, lang_opt: str, bold: str, target_opt: str,
                 parent=None):
        super().__init__(parent)
        self.udid = udid
        self.theme_path = theme_path
        self.key_digits = key_digits
        self.locale = locale
        self.lang_opt = lang_opt
        self.bold = bold
        self.target_opt = target_opt

    def _emit(self, message: str):
        # Mirror every ATC/airlift line into the session log too — the status
        # label's last line alone doesn't tell whether the sync observed a
        # tolerated SyncFailed and then completed, or was rejected.
        try:
            logging.getLogger("GoldenNugget.passthme").info("atc: %s", message)
        except Exception:
            pass
        self.progress.emit(message)

    def _targets(self) -> list[str]:
        if self.target_opt == "all":
            return list(PASSTHME_TARGETS_ALL)
        return [f"/var/mobile/Library/Caches/TelephonyUI-{self.target_opt}"]

    def _languages(self):
        if self.lang_opt == "all":
            return "all"
        if self.lang_opt:
            return [self.lang_opt]
        return None

    def run(self):
        # Backend/device work runs on core 1; UI stays on core 0.
        pin_backend_thread()
        # Heavy stack, imported only when a theme is actually written (see the
        # module header). Kept as function-locals so the nested coroutine and
        # the except clauses below see them.
        from src.airlift import AirliftError, write_files
        from src.devicemanagement.session import lockdown_session
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            self.progress.emit(QCoreApplication.translate("Nugget", "Parsing theme…"))
            keys = parse_passthm(self.theme_path)
            staged = stage_files(
                keys, locale=self.locale, langs=self._languages(), bold=self.bold)
            targets = self._targets()

            self.progress.emit(
                QCoreApplication.translate("Nugget", "Staged {0} key files, {1} targets").format(len(staged), len(targets)))

            written: list[str] = []
            failures: list[str] = []
            try:
                async def apply_all():
                    self.progress.emit(QCoreApplication.translate("Nugget", 
                        "Step 1/3 — Trust check: opening a device session. If "
                        "this computer isn't trusted yet, unlock your iPhone "
                        "and tap \u201cTrust This Computer\u201d now."))
                    async with lockdown_session(self.udid) as lockdown:
                        values = lockdown.all_values
                        reason = passcode_theme_unavailable_reason(
                            values.get("ProductVersion"), values.get("BuildVersion"), values.get("ProductType"))
                        if reason:
                            raise AirliftError(reason)
                        if not getattr(lockdown, "paired", True):
                            # lockdown_session already refuses unpaired clients,
                            # but keep the belt-and-suspenders check so we
                            # never sync against a half-trusted device.
                            raise AirliftError(QCoreApplication.translate("Nugget", 
                                "the iPhone did not confirm this computer as "
                                "trusted — tap \u201cTrust This Computer\u201d "
                                "on the device and try again"))
                        self.progress.emit(QCoreApplication.translate("Nugget", 
                            "Step 2/3 — Device trust confirmed; staging the "
                            "theme…"))
                        for target in targets:
                            self.progress.emit(
                                QCoreApplication.translate("Nugget", "Writing {0} files to {1}…").format(len(staged), target))
                            result = await write_files(
                                lockdown, target, staged, log_cb=self._emit)
                            written.extend(result["written"])
                            failures.extend(result["failures"])
                        self.progress.emit(QCoreApplication.translate("Nugget", "Step 3/3 — Done."))
                try:
                    loop.run_until_complete(apply_all())
                except PasswordRequiredError:
                    raise RuntimeError(QCoreApplication.translate("Nugget", 
                        "The device is locked. Unlock your iPhone, then tap "
                        "\u201cTrust This Computer\u201d when the dialog appears "
                        "and try again."))
                except UserDeniedPairingError:
                    raise RuntimeError(QCoreApplication.translate("Nugget", 
                        "You declined the trust request on the device. Connect "
                        "your iPhone, tap \u201cTrust This Computer\u201d and "
                        "try again."))
                except (PairingDialogResponsePendingError, NotPairedError, FatalPairingError):
                    raise RuntimeError(QCoreApplication.translate("Nugget", 
                        "The device did not confirm this computer as trusted — "
                        "the Apple\u00ae sync service (ATC) refuses an untrusted "
                        "host and the write would fail. Unlock your iPhone and "
                        "tap \u201cTrust This Computer\u201d, then try again."))
            except (AirliftError, OSError, TimeoutError, ConnectionError) as error:
                raise RuntimeError(f"{type(error).__name__}: {error}") from error

            lines = [
                QCoreApplication.translate("Nugget", "Wrote {0} file(s) to the device.").format(len(written)),
            ]
            if failures:
                lines.append(
                    QCoreApplication.translate("Nugget", "{0} file(s) skipped — they already exist (AirLift only "
                        "writes new names). Remove the old keypad cache first to "
                        "replace an existing theme.").format(len(failures)))
            self.done.emit(True, "\n".join(lines))
        except Exception as error:
            logging.getLogger("GoldenNugget.passthme").error(
                "Passcode theme write failed: %s\n%s", error, traceback.format_exc())
            self.done.emit(False, f"{type(error).__name__}: {error}")
        finally:
            loop.close()


class _PasscodeThemeController(QObject):
    """QML-facing adapter: state of the page plus the actions it offers."""

    changed = Signal()

    def __init__(self, page, parent=None):
        super().__init__(parent)
        self._page = page
        self._languages = []
        self._bolds = []
        self._targets = []
        self._language_index = 0
        self._bold_index = 0
        self._target_index = 0
        self._has_theme = False
        self._theme_name = ""
        self._theme_detail = ""
        self._device_text = ""
        self._device_is_error = False
        self._write_enabled = False
        self._status_text = ""
        self._status_visible = False
        self._status_kind = "info"

    def _update(self, **fields):
        for key, value in fields.items():
            setattr(self, "_" + key, value)
        self.changed.emit()

    @Property("QVariantList", notify=changed)
    def languages(self):
        return self._languages

    @Property("QVariantList", notify=changed)
    def bolds(self):
        return self._bolds

    @Property("QVariantList", notify=changed)
    def targets(self):
        return self._targets

    @Property(int, notify=changed)
    def languageIndex(self):
        return self._language_index

    @Property(int, notify=changed)
    def boldIndex(self):
        return self._bold_index

    @Property(int, notify=changed)
    def targetIndex(self):
        return self._target_index

    @Property(bool, notify=changed)
    def hasTheme(self):
        return self._has_theme

    @Property(str, notify=changed)
    def themeName(self):
        return self._theme_name

    @Property(str, notify=changed)
    def themeDetail(self):
        return self._theme_detail

    @Property(str, notify=changed)
    def deviceText(self):
        return self._device_text

    @Property(bool, notify=changed)
    def deviceIsError(self):
        return self._device_is_error

    @Property(bool, notify=changed)
    def writeEnabled(self):
        return self._write_enabled

    @Property(str, notify=changed)
    def statusText(self):
        return self._status_text

    @Property(bool, notify=changed)
    def statusVisible(self):
        return self._status_visible

    @Property(str, notify=changed)
    def statusKind(self):
        return self._status_kind

    @Slot(int)
    def setLanguageIndex(self, index):
        self._language_index = max(0, int(index))

    @Slot(int)
    def setBoldIndex(self, index):
        self._bold_index = max(0, int(index))

    @Slot(int)
    def setTargetIndex(self, index):
        self._target_index = max(0, int(index))

    @Slot()
    def chooseTheme(self):
        self._page.choose_theme_dialog()

    @Slot()
    def browseThemes(self):
        self._page.browse_themes()

    @Slot()
    def removeTheme(self):
        self._page._remove_theme()

    @Slot()
    def writeTheme(self):
        self._page.start_write()


class IOSPasscodeThemePage(QmlPage):
    """iOS-style page to import a ``.passthm`` and push it to the device."""

    LANG_DEVICE = ""
    LANG_ALL = "all"

    def __init__(self, window, parent=None):
        self.window = window
        self._theme_path: Optional[str] = None
        self._key_digits = 0
        self._worker: Optional[PasscodeThemeWriteThread] = None
        self._downloader = None
        self._lang_values = [self.LANG_DEVICE, self.LANG_ALL, *KEYPAD_LOCALES_ALL]
        self._bold_values = ["both", "regular", "bold"]
        self._target_values = ["10", "9", "8", "all"]
        self._controller = _PasscodeThemeController(self)
        self._controller._languages = [
            QCoreApplication.translate("Nugget", "Device Language"),
            QCoreApplication.translate("Nugget", "All Languages"),
            *(self._lang_label(code) for code in KEYPAD_LOCALES_ALL),
        ]
        self._controller._bolds = [
            QCoreApplication.translate("Nugget", "Both (Regular + Bold)"),
            QCoreApplication.translate("Nugget", "Regular only"),
            QCoreApplication.translate("Nugget", "Bold only"),
        ]
        self._controller._targets = [
            "TelephonyUI-10 (iOS 27)",
            "TelephonyUI-9 (iOS 26.x)",
            "TelephonyUI-8 (older)",
            QCoreApplication.translate("Nugget", "All (8, 9, 10)"),
        ]
        super().__init__(
            window.ios_pages.qml_engine(),
            "passcode_theme.qml",
            {
                "passcodeController": self._controller,
                "texts": self._texts(),
                "bottomInset": PAGE_BOTTOM_INSET,
            },
            parent=parent,
            clear_color="bg_primary",
        )
        self.setObjectName("iosContainer")
        self._load_settings()
        self._refresh_device_line()

    def _texts(self):
        return {
            "hint": QCoreApplication.translate("Nugget",
                "Customize the Passcode keypad with a theme package (.passthm) — "
                "images, sub-labels and bold keys. Themes are written straight to "
                "the device over USB/Wi-Fi (no reboot).\n\n"
                "AirLift only creates NEW files on the device: re-applying the "
                "same theme is a no-op, and replacing an existing theme with "
                "different art requires removing the old keypad cache first."),
            "themeSection": QCoreApplication.translate("Nugget", "Theme"),
            "noTheme": QCoreApplication.translate("Nugget", "No theme selected yet."),
            "removeTheme": QCoreApplication.translate("Nugget", "Remove"),
            "chooseTheme": QCoreApplication.translate("Nugget", "Choose .passthm…"),
            "browseThemes": QCoreApplication.translate("Nugget", "Browse Themes…"),
            "optionsSection": QCoreApplication.translate("Nugget", "Options"),
            "languageLabel": QCoreApplication.translate("Nugget", "Keypad Language"),
            "boldLabel": QCoreApplication.translate("Nugget", "Bold Keys"),
            "targetLabel": QCoreApplication.translate("Nugget", "Target TelephonyUI"),
            "writeSection": QCoreApplication.translate("Nugget", "Write to device"),
            "writeButton": QCoreApplication.translate("Nugget", "Write Theme to Device"),
        }

    @staticmethod
    def _lang_label(code: str) -> str:
        names = {
            "en": "English", "other": QCoreApplication.translate("Nugget", "Others"),
            "ru": "Русский", "uk": "Українська",
            "es": "Español", "fr": "Français", "de": "Deutsch", "it": "Italiano",
            "pt": "Português", "tr": "Türkçe", "pl": "Polski", "nl": "Nederlands",
            "ja": "日本語", "ko": "한국어", "zh": "中文", "ar": "العربية", "he": "עברית",
        }
        return f"{code} — {names.get(code, code)}"

    @staticmethod
    def _index_of(values, value, default) -> int:
        try:
            return values.index(value)
        except ValueError:
            try:
                return values.index(default)
            except ValueError:
                return 0

    @staticmethod
    def _value_at(values, index, default) -> str:
        if 0 <= index < len(values):
            return values[index]
        return default

    def _lang_value(self) -> str:
        return self._value_at(self._lang_values,
                              self._controller.languageIndex, self.LANG_DEVICE)

    def _bold_value(self) -> str:
        return self._value_at(self._bold_values,
                              self._controller.boldIndex, "both")

    def _target_value(self) -> str:
        return self._value_at(self._target_values,
                              self._controller.targetIndex, "10")

    # ---- theme lifecycle -------------------------------------------------

    def _load_settings(self):
        settings = self.window.settings
        path = settings.value("passcode_theme_path", "", type=str)
        if path and os.path.isfile(path):
            try:
                keys = parse_passthm(path)
                self._apply_theme(path, keys)
            except (PasscodeThemeError, OSError):
                settings.setValue("passcode_theme_path", "")
        lang = settings.value("passcode_theme_lang", self.LANG_DEVICE, type=str)
        bold = settings.value("passcode_theme_bold", "both", type=str)
        target = settings.value("passcode_theme_target", "10", type=str)
        self._controller._update(
            languageIndex=self._index_of(self._lang_values, lang, self.LANG_DEVICE),
            boldIndex=self._index_of(self._bold_values, bold, "both"),
            targetIndex=self._index_of(self._target_values, target, "10"),
        )
        self._refresh_theme_area()

    def _save_options(self):
        settings = self.window.settings
        settings.set_many({
            "passcode_theme_lang": self._lang_value(),
            "passcode_theme_bold": self._bold_value(),
            "passcode_theme_target": self._target_value(),
        })
        self.window._sync_settings()

    def choose_theme_dialog(self):
        path, _ = QFileDialog.getOpenFileName(
            self.window, QCoreApplication.translate("Nugget", "Choose a Passcode Theme"), "", QCoreApplication.translate("Nugget", "passthemes (*.passthm)"))
        if not path:
            return
        try:
            keys = parse_passthm(path)
        except PasscodeThemeError as error:
            QMessageBox.warning(self.window, QCoreApplication.translate("Nugget", "Invalid Theme"),
                                f"{type(error).__name__}: {error}")
            return
        self._apply_theme(path, keys)
        self.window.settings.setValue("passcode_theme_path", path)
        self.window._sync_settings()

    def browse_themes(self):
        from src.gui.dialogs.passcode_downloader import PasscodeDownloaderDialog
        self._downloader = PasscodeDownloaderDialog(
            self.window, self._on_downloaded_theme, None)
        self._downloader.open()

    def _on_downloaded_theme(self, path: str):
        try:
            keys = parse_passthm(path)
        except (PasscodeThemeError, OSError):
            return
        self._apply_theme(path, keys)
        self.window.settings.setValue("passcode_theme_path", path)
        self.window._sync_settings()

    def _apply_theme(self, path: str, keys: dict[str, bytes]):
        self._theme_path = path
        self._key_digits = len(keys)
        self._refresh_theme_area()

    def _remove_theme(self):
        self._theme_path = None
        self._key_digits = 0
        self.window.settings.setValue("passcode_theme_path", "")
        self.window._sync_settings()
        self._refresh_theme_area()

    def _refresh_theme_area(self):
        has_theme = self._theme_path is not None
        name = detail = ""
        if has_theme:
            name = os.path.basename(self._theme_path) or self._theme_path
            size = theme_size(self._theme_path)
            size_hint = ""
            if size == 1:
                size_hint = QCoreApplication.translate("Nugget", ", small keys")
            elif size == 2:
                size_hint = QCoreApplication.translate("Nugget", ", big keys")
            detail = QCoreApplication.translate("Nugget", "{0} key images{1}").format(self._key_digits, size_hint)
        self._controller._update(
            hasTheme=has_theme, themeName=name, themeDetail=detail)

    # ---- write flow ------------------------------------------------------

    def _device_locale(self) -> str:
        try:
            device = self.window.device_manager.data_singleton.current_device
            return getattr(device, "locale", "") or ""
        except Exception:
            return ""

    def on_shown(self):
        super().on_shown()
        self._refresh_device_line()

    def _refresh_device_line(self):
        reason = current_passcode_theme_reason(self.window.device_manager)
        busy = self._worker is not None and self._worker.isRunning()
        write_enabled = not reason and not busy
        if reason:
            self._controller._update(
                deviceText=reason, deviceIsError=True, writeEnabled=write_enabled)
            return
        dm = self.window.device_manager
        device = None
        try:
            device = dm.data_singleton.current_device
        except Exception:
            pass
        if device is None:
            self._controller._update(
                deviceText=QCoreApplication.translate("Nugget", 
                    "No trusted iPhone connected. Plug it in, unlock it, tap "
                    "\u201cTrust This Computer\u201d when iOS asks, and wait for it "
                    "to appear here."),
                deviceIsError=True, writeEnabled=write_enabled)
            return
        version = getattr(device, "version", "")
        build = getattr(device, "build", "")
        model = getattr(device, "model", "")
        text = QCoreApplication.translate("Nugget", 
            "Device: {0} — iOS {1} ({2}). This computer is trusted by it, so "
            "the write runs immediately — no \u201cTrust This Computer\u201d "
            "pop-up will appear.").format(
                model or QCoreApplication.translate("Nugget", "iPhone"), version or "?", build or "?")
        error = False
        if not dm.data_singleton.device_available:
            text = QCoreApplication.translate("Nugget", 
                "Device present, but it is not supported for AirLift (needs an "
                "iPhone on iOS 26.2+).")
            error = True
        self._controller._update(
            deviceText=text, deviceIsError=error, writeEnabled=write_enabled)

    def start_write(self):
        reason = current_passcode_theme_reason(self.window.device_manager)
        if reason:
            self._show_status(reason, "error")
            return
        self._save_options()
        self._refresh_device_line()
        if not self._theme_path:
            self._show_status(QCoreApplication.translate("Nugget", "Choose a theme first."), "error")
            return
        udid = self.window.device_manager.get_current_device_udid()
        if not udid:
            self._show_status(
                QCoreApplication.translate("Nugget", "No trusted iPhone is listed. Plug it in, unlock it, tap "
                    "\u201cTrust This Computer\u201d when iOS asks, then wait "
                    "for it to appear."),
                "error")
            return
        if not self.window.device_manager.data_singleton.device_available:
            self._show_status(
                QCoreApplication.translate("Nugget", "This device is not supported for AirLift (needs an "
                    "iPhone on iOS 26.2+)."),
                "error")
            return

        if self._worker is not None and self._worker.isRunning():
            self._show_status(QCoreApplication.translate("Nugget", "A write is already running."), "info")
            return

        locale = self._device_locale()
        self._controller._update(writeEnabled=False)
        self._show_status(QCoreApplication.translate("Nugget", "Starting…"), "info")

        self._worker = PasscodeThemeWriteThread(
            udid=udid,
            theme_path=self._theme_path,
            key_digits=self._key_digits,
            locale=locale,
            lang_opt=self._lang_value(),
            bold=self._bold_value(),
            target_opt=self._target_value(),
        )
        self._worker.progress.connect(self._on_progress)
        self._worker.done.connect(self._on_done)
        # Clean teardown: deleteLater after run() returns, and only drop our
        # reference once the native thread is finished (clearing it in
        # ``_on_done`` would free the QThread object while run() is still
        # winding down -> "QThread: Destroyed while thread '...' is still
        # running" hard abort at app shutdown).
        self._worker.finished.connect(self._on_write_thread_finished)
        self._worker.finished.connect(self._worker.deleteLater)
        self._worker.start()

    def _on_progress(self, message: str):
        self._show_status(message, "info")

    def _on_done(self, success: bool, message: str):
        self._controller._update(
            writeEnabled=not current_passcode_theme_reason(self.window.device_manager))
        self._show_status(message, "success" if success else "error")
        try:
            if self.window.isVisible():
                QMessageBox.information(
                    self.window,
                    QCoreApplication.translate("Nugget", "Passcode Theme"),
                    message if success else QCoreApplication.translate("Nugget", "Apply failed:\n\n{0}").format(message),
                )
        except RuntimeError:
            pass

    def _on_write_thread_finished(self):
        # run() returned, so the native thread is done; drop the reference
        # (deleteLater is already queued via the other connection).
        try:
            self._worker = None
        except Exception:
            pass

    def _show_status(self, text: str, kind: str):
        self._controller._update(
            statusText=text, statusKind=kind, statusVisible=bool(text))

    # ---- theme reactivity --------------------------------------------------

    def _retheme(self):
        self.apply_theme()
        self._refresh_theme_area()
        self._refresh_device_line()
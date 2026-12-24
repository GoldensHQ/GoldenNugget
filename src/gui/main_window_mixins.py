"""Mixins for :class:`MainWindow`, breaking the monolithic GUI shell into
focused pieces: device-bar handling, settings/presets/theme, navigation and
the apply/reset flow. Each mixin only reaches ``self`` attributes that
``MainWindow.__init__`` installs, so they stay plain objects mixed into
``class MainWindow(QtWidgets.QMainWindow, DeviceBarMixin, SettingsMixin,
NavigationMixin, ApplyMixin)``.
"""
# QML-MIGRATION (host to be rewritten): content is QML; the QtWidgets host/chrome -> QtQuick/QML. See docs/QML_MIGRATION.md.


import os
import time
from typing import TYPE_CHECKING, Any, Optional

from PySide6 import QtCore, QtWidgets
from PySide6.QtCore import QCoreApplication
from shiboken6 import isValid as _shiboken_is_valid

from awesomeui.controls import IOSSectionHeader
from src.controllers.video_handler import set_ignore_frame_limit
from src.devicemanagement.constants import Version
from src.devicemanagement.device_capabilities import device_text
from src.devicemanagement.progress_status import is_waiting_after_reboot
from src.gui.autosave import AutosaveMixin
from src.gui.dialogs.reset_dialog import ResetDialog
from src.gui.logger import get_logger
from src.gui.notifications import notify
from src.gui.qml_support import QmlWindow
from src.gui.theme import ColorThemeManager
from src.gui.thread_workers.apply_worker import (
    ApplyAlertMessage,
    ApplyThread,
    RefreshDevicesThread,
    get_sudo_pwd,
    set_sudo_pwd,
)
from src.gui.widgets import IOSCollapsibleSection
from src.tweaks.hidden import current_hidden_feature_names as _hidden_feature_names
from src.tweaks.tweaks import TweakID, tweaks
from src.utils.alerts import AlertIcon


def _qt_alert_icon(icon):
    """Map a backend ``AlertIcon`` (or a Qt icon) to a ``QMessageBox.Icon``.

    Backend alerts carry :class:`src.utils.alerts.AlertIcon` because they may
    not import Qt; the GUI's own messages still pass a
    ``QMessageBox.Icon``, which is returned unchanged.
    """
    if icon is None:
        return QtWidgets.QMessageBox.Critical
    if isinstance(icon, AlertIcon):
        return {
            AlertIcon.CRITICAL: QtWidgets.QMessageBox.Critical,
            AlertIcon.WARNING: QtWidgets.QMessageBox.Warning,
            AlertIcon.INFORMATION: QtWidgets.QMessageBox.Information,
        }.get(icon, QtWidgets.QMessageBox.Critical)
    return icon


def _right_action_list(entry):
    """Normalise a page's header action entry into ``(text, callback[, style])``
    tuples.

    A page registers either one action (``(text, callback)``) or several
    (``((text, callback), (text, callback, 'danger'))``), so the first element
    decides: a string is a single action, a pair is a group.
    """
    if isinstance(entry[0], str):
        return (entry,)
    return tuple(entry)


#: Icons the shell message dialog uses per message kind.
_MESSAGE_ICONS = {
    "info": ":/icon/questionmark.circle.svg",
    "question": ":/icon/questionmark.circle.svg",
    "warning": ":/icon/restore-warning.svg",
    "critical": ":/icon/restore-warning.svg",
}


class _ShellMessageController(QtCore.QObject):
    """QML-facing state of ``shell_message.qml`` (see ``_ShellMessage``)."""

    changed = QtCore.Signal()
    chosen = QtCore.Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._title = ""
        self._text = ""
        self._informative = ""
        self._detail = ""
        self._detail_open = False
        self._icon_url = ""
        self._buttons: list[dict] = []
        self._check_text = ""
        self._check_checked = False
        self._input_label = ""
        self._input_text = ""
        self._input_password = False
        self.cancel_index = -1

    # ---- properties ------------------------------------------------------

    @QtCore.Property(str, notify=changed)
    def title(self):
        return self._title

    @QtCore.Property(str, notify=changed)
    def text(self):
        return self._text

    @QtCore.Property(str, notify=changed)
    def informative(self):
        return self._informative

    @QtCore.Property(str, notify=changed)
    def detail(self):
        return self._detail

    @QtCore.Property(bool, notify=changed)
    def detailOpen(self):
        return self._detail_open

    @QtCore.Property(str, notify=changed)
    def iconUrl(self):
        return self._icon_url

    @QtCore.Property(str, notify=changed)
    def buttonsJson(self):
        import json
        return json.dumps(self._buttons)

    @QtCore.Property(str, notify=changed)
    def checkText(self):
        return self._check_text

    @QtCore.Property(bool, notify=changed)
    def checkVisible(self):
        return bool(self._check_text)

    @QtCore.Property(bool, notify=changed)
    def checkChecked(self):
        return self._check_checked

    @QtCore.Property(bool, notify=changed)
    def inputVisible(self):
        return bool(self._input_label)

    @QtCore.Property(str, notify=changed)
    def inputLabel(self):
        return self._input_label

    @QtCore.Property(bool, notify=changed)
    def inputPassword(self):
        return self._input_password

    # ---- slots -----------------------------------------------------------

    @QtCore.Slot(int)
    def choose(self, index: int) -> None:
        self.chosen.emit(int(index))

    @QtCore.Slot()
    def cancel(self) -> None:
        self.chosen.emit(self.cancel_index)

    @QtCore.Slot()
    def acceptDefault(self) -> None:
        default = next((i for i, item in enumerate(self._buttons)
                        if item.get("default")), 0)
        self.chosen.emit(default)

    @QtCore.Slot()
    def toggleDetail(self) -> None:
        self._detail_open = not self._detail_open
        self.changed.emit()

    @QtCore.Slot(bool)
    def setChecked(self, checked: bool) -> None:
        self._check_checked = bool(checked)
        self.changed.emit()

    @QtCore.Slot(str)
    def setInputText(self, text: str) -> None:
        self._input_text = text or ""


class _ShellMessage(QmlWindow):
    """One generic message prompt, drawn by ``shell_message.qml``.

    ``buttons`` is a sequence of labels / ``(label, danger)`` / dicts with
    ``label``, ``danger`` and ``default``. After :meth:`exec` the chosen button
    index is in :attr:`choice` (-1 when dismissed by Escape), the checkbox in
    :attr:`checked` and the text field in :attr:`input_text`.
    """

    def __init__(self, parent, *, title: str, text: str, informative: str = "",
                 detail: str = "", icon: str = "info", buttons=("OK",),
                 check_text: str = "", input_label: str = "",
                 password: bool = False, default_index: int | None = None,
                 cancel_index: int = -1):
        self._controller = _ShellMessageController()
        self._controller._title = title or ""
        self._controller._text = text or ""
        self._controller._informative = informative or ""
        self._controller._detail = detail or ""
        self._controller._check_text = check_text or ""
        self._controller._input_label = input_label or ""
        self._controller._input_password = bool(password)
        self._controller.cancel_index = cancel_index
        normalized = []
        for item in buttons:
            if isinstance(item, str):
                normalized.append({"label": item})
            elif isinstance(item, (tuple, list)):
                label, danger = (item + (False,))[:2] if len(item) < 2 else item[:2]
                normalized.append({"label": label, "danger": bool(danger)})
            else:
                normalized.append(dict(item))
        if default_index is not None and 0 <= default_index < len(normalized):
            normalized[default_index]["default"] = True
        elif normalized:
            normalized[0]["default"] = True
        self._controller._buttons = normalized
        path = _MESSAGE_ICONS.get(icon, "")
        if path:
            colors = ColorThemeManager.instance().colors
            color = colors.error if icon == "critical" else (
                colors.warning if icon == "warning" else colors.text_primary)
            from src.gui.qml_support import QmlIcons
            self._controller._icon_url = QmlIcons().url(path, color, 28)
        self.choice = -1
        self._controller.chosen.connect(self._on_chosen)
        super().__init__("shell_message.qml",
                         {"dialogController": self._controller},
                         parent=parent, title=title, size=(560, 380),
                         clear_color="bg")

    def _on_chosen(self, index: int) -> None:
        self.choice = int(index)
        self.done(self.choice)

    @property
    def checked(self) -> bool:
        return self._controller._check_checked

    @property
    def input_text(self) -> str:
        return self._controller._input_text


def _show_message(parent, **kwargs) -> _ShellMessage:
    """Build, run and return a :class:`_ShellMessage`."""
    dialog = _ShellMessage(parent, **kwargs)
    dialog.exec()
    dialog.deleteLater()
    return dialog


class _ProgressController(QtCore.QObject):
    """QML-facing state of ``progress_dialog.qml``."""

    changed = QtCore.Signal()

    def __init__(self, title: str, label: str, parent=None):
        super().__init__(parent)
        self._title = title or ""
        self._label = label or ""

    @QtCore.Property(str, notify=changed)
    def title(self):
        return self._title

    @QtCore.Property(str, notify=changed)
    def label(self):
        return self._label

    @QtCore.Property(bool, constant=True)
    def reduceMotion(self):
        app = QtWidgets.QApplication.instance()
        return bool(app.property("liquid_reduce_motion")) if app is not None else False

    def set_label(self, text: str) -> None:
        self._label = text or ""
        self.changed.emit()


class _ProgressWindow(QmlWindow):
    """Indeterminate progress window, drawn by ``progress_dialog.qml``."""

    def __init__(self, parent, *, title: str, label: str = ""):
        self._controller = _ProgressController(title, label)
        super().__init__("progress_dialog.qml",
                         {"progressController": self._controller},
                         parent=parent, title=title, size=(440, 190),
                         clear_color="bg")

    def setLabelText(self, text: str) -> None:
        self._controller.set_label(text)




if TYPE_CHECKING:
    class _WindowBase:
        """Attributes/methods ``MainWindow.__init__`` installs for its mixins.

        Type-checking-only namespace (the mixins mix into ``MainWindow`` at
        runtime); declared ``Any`` so the checker resolves every ``self.*``
        handshake between the mixins without dragging Qt types in.
        """
        device_manager: Any
        translator: Any
        settings: Any
        content_stack: Any
        ios_pages: Any
        ios_home: Any
        ios_apply: Any
        ios_nav: Any
        ios_tweaks: Any
        ios_daemons: Any
        ios_settings: Any
        preset_manager: Any
        bottom_navigation: Any
        connect_placeholder: Any
        apply_in_progress: Any
        refresh_in_progress: Any
        _color_theme: Any
        _device_refresh_timer: Any
        _ios_page_titles: Any
        _nav_right_actions: Any
        _mobile_promo_shown: Any
        _posterboard_waiting: Any
        _posterboard_selection_error: Any
        _expect_device_reboot: Any
        _update_shared_nav: Any
        _schedule_device_event_refresh: Any
        _defer_until_posterboard_ready: Any
        built_page: Any
        page_at: Any
        show_ios_page: Any
        toggle_thread_btns: Any
        tr: Any
        sender: Any
else:
    _WindowBase = object


def is_ios_beta_build(version: str, build: str) -> bool:
    """True when the device is running an Apple iOS beta.

    Apple beta builds carry a lowercase-letter suffix ("24B5099f" = 27.2
    beta 3); every release build is uppercase+digits ("24A435" = 27.0.1).
    A missing/odd build string is treated as release so a stale empty value
    can never warn — the version qualifier keeps the gate on the post-26
    era where the beta backup/restore workflow applied.
    """
    try:
        if not (version and build and Version(version) > Version("26.0")):
            return False
        return build[-1].isalpha() and build[-1].islower()
    except Exception:  # malformed version strings must never crash startup
        return False


class DeviceBarMixin(_WindowBase):
    """Device refresh, selection and per-device interface updates."""

    _browsing_without_phone = False

    def continue_without_phone(self):
        if self.content_stack.currentWidget() is not self.connect_placeholder:
            return
        self._browsing_without_phone = not self.device_manager.devices
        self.show_ios_page(0)

    def _expect_device_reboot(self):
        self._reconnecting_udid = self.device_manager.get_current_device_udid()
        self._device_reconnect_until = time.monotonic() + 90
        self._device_change_refresh_pending = True

    def _device_reconnect_expected(self):
        return time.monotonic() < getattr(self, "_device_reconnect_until", 0)

    def _update_device_gate(self):
        """Show the connect-device placeholder while no iPhone is available.

        The placeholder lives on its own in ``content_stack`` (index 1), so it
        replaces the whole iOS shell — no nav bar, no feature cards — until a
        supported device shows up or the user chooses to browse without one.

        Only routed to once the first device scan has finished
        (``device_scan_completed``): the scan runs on a worker thread and the
        device list is empty until it returns, so gating on that list right away
        flashed the "No device connected" screen for the whole scan even when a
        supported phone was already connected.
        """
        placeholder = getattr(self, "connect_placeholder", None)
        stack = getattr(self, "content_stack", None)
        if placeholder is None or stack is None:
            return
        apply_page = self.built_page("ios_apply")
        if apply_page is not None:
            apply_page.set_busy(self.apply_in_progress or getattr(self, '_cache_restore_in_progress', False))
        no_device = len(self.device_manager.devices) == 0
        if not no_device:
            self._browsing_without_phone = False
        keep_operation_visible = (self.apply_in_progress or getattr(self, '_cache_restore_in_progress', False)
                                  or getattr(self, "_operation_result_visible", False))
        if (no_device and not self._browsing_without_phone and not keep_operation_visible
                and getattr(self, "device_scan_completed", False)):
            if stack.currentWidget() is not placeholder:
                self._device_gate_return_page = self.ios_pages.currentIndex()
            stack.setCurrentWidget(placeholder)
        elif stack.currentWidget() is placeholder:
            stack.setCurrentIndex(0)
            page = getattr(self, '_device_gate_return_page', 0)
            self.set_ios_page(page, animate=False)
            self._update_shared_nav(page)

    def updateInterfaceForNewDevice(self):
        device = self.device_manager.data_singleton.current_device
        if device is None:
            return
        signature = (getattr(device, "udid", None), getattr(device, "model", None), getattr(device, "version", None),
                     getattr(device, "build", None))
        if signature == getattr(self, "_section_device_signature", None):
            return
        self._section_device_signature = signature
        # built_page keeps the page lazy: a device change never builds the
        # whole PosterBoard page just to refresh its Preferences tab.
        posterboard = self.built_page("ios_posterboard")
        if posterboard is not None:
            posterboard.refresh_tendies()
            preferences = getattr(posterboard, "preferences_page", None)
            if preferences is not None:
                preferences.rebuild()
        for page in ("ios_tweaks", "ios_springboard", "ios_internal", "ios_liquidglass"):
            section_page = self.built_page(page)
            if section_page is not None:
                section_page._device_rebuild_pending = True
                if page == 'ios_tweaks' or self.ios_pages.currentWidget() is section_page:
                    section_page.rebuild()
                    section_page._device_rebuild_pending = False


    def _apply_hidden_feature_gating(self):
        """Hide the Sidebar buttons and iOS home cards for HotLoad-hidden
        features on this device. Kept central so the gating survives every
        re-apply point (device refresh / selection).

        Only ever HIDES — it never re-shows a button that HotLoad hid. The
        Status Bar page used to be force-hidden on iOS 27 because the Speakeasy
        feature flag could not be written; it now delivers the carrier name
        through StatusBarOverrides.archive, so the page stays reachable there
        (trimmed down to the carrier rows by the page itself).
        """
        hidden = _hidden_feature_names()
        if hidden:
            print(f"[HotLoad] Hiding feature pages: {', '.join(sorted(hidden))}")
        statusbar_hidden = "Status Bar" in hidden
        # iOS home cards
        card_map = {
            "PosterBoard": self.ios_home.posterboard_card,
            "Daemons": self.ios_home.daemons_card,
        }
        for feat, card in card_map.items():
            card.setVisible(feat not in hidden)
        dock=getattr(self,'bottom_navigation',None)
        if dock is not None and hasattr(dock,'set_hidden_features'):
            dock.set_hidden_features(hidden)
        self.ios_home.set_statusbar_visible(not statusbar_hidden)
        self.ios_home.update_passcode_support()
        from src.devicemanagement.passcode_support import current_passcode_theme_reason
        reason = current_passcode_theme_reason(self.device_manager)
        if reason and self.ios_pages.currentIndex() == 11:
            self.show_ios_page(0)


    def _maybe_show_mobile_promo(self):
        """One-shot "did you know" pop-up when a phone connects.

        GoldenNugget Mobile runs on the iPhone itself, so a freshly connected
        phone is exactly the moment to mention it. Shown once per session, and
        never again after the user picked "Don't show me this again"
        (``mobile_helper/promo_dismissed``). Kept out of the way while an apply
        or restore runs — those re-connect the phone on their own.
        """
        connected_now = bool(self.device_manager.devices)
        try:
            prev = self._mobile_promo_prev_connected
        except AttributeError:
            prev = None
        self._mobile_promo_prev_connected = connected_now
        # Dev/test hook: GOLDENNUGGET_SHOW_MOBILE_PROMO=1 reveals the pop-up on
        # the FIRST device scan (no unplug/replug dance, no session/persisted
        # dismissal) without altering the production trigger logic.
        debug_force = os.environ.get("GOLDENNUGGET_SHOW_MOBILE_PROMO") == "1"
        if debug_force:
            if getattr(self, "_mobile_promo_shown", False):
                return
        elif not connected_now or prev is not False:
            return
        if getattr(self, "_mobile_promo_shown", False):
            return
        if self.settings.value("mobile_helper/promo_dismissed", False, type=bool):
            return
        if (self.apply_in_progress or getattr(self, "_cache_restore_in_progress", False)):
            if not debug_force:
                return

        def _show():
            self._mobile_promo_shown = True
            # singleShot belongs to the app, not this window: closing the app
            # within the 800 ms window would build a dialog on a deleted
            # C++ object and crash through the handler.
            if not _shiboken_is_valid(self):
                return
            dock = getattr(self, "bottom_navigation", None)
            card = getattr(dock, "bottom_card", None)
            if card is None:
                return

            def _choice(index):
                if index == 2:
                    self.settings.setValue("mobile_helper/promo_dismissed", True)
                    self.settings.sync()
                elif index == 0:
                    self.show_ios_page(16)

            card.show_card(
                title=QCoreApplication.translate("Nugget", "GoldenNugget Mobile"),
                placeholder=QCoreApplication.translate(
                    "Nugget",
                    "Did you know that GoldenNugget has a mobile version?\n\n"
                    "You can use it right on your iPhone without even touching "
                    "the PC."),
                buttons=[
                    {"label": QCoreApplication.translate("Nugget", "Install")},
                    {"label": QCoreApplication.translate("Nugget", "Later")},
                    {"label": QCoreApplication.translate(
                        "Nugget", "Don't show me this again")},
                ],
                on_choice=_choice,
            )

        # Let the shell finish re-drawing around the new device first; the
        # pop-up should feel like a nudge, not a race with the device pages.
        QtCore.QTimer.singleShot(800, _show)

    @QtCore.Slot()
    def refresh_devices(self):
        if not self.refresh_in_progress:
            self.refresh_in_progress = True
            self._refresh_previous_device_udid = self.device_manager.get_current_device_udid()
            self._last_connection_error = ""
            self._connection_action = None
            self.connect_placeholder.set_scan_status(
                QCoreApplication.translate("Nugget", "Checking connected devices…"), busy=True)
            self.refresh_worker_thread = RefreshDevicesThread(manager=self.device_manager, settings=self.settings)
            self.refresh_worker_thread.alert.connect(self._connection_alert)
            self.refresh_worker_thread.finished.connect(self.refresh_devices_finished)
            self.refresh_worker_thread.finished.connect(self.refresh_worker_thread.deleteLater)
            self.refresh_worker_thread.start()


    @QtCore.Slot(object)
    def _on_usb_devices_changed(self, udids):
        from src.devicemanagement.constants import normalize_udid
        self._usb_event_generation = getattr(self, "_usb_event_generation", 0) + 1
        self._usb_monitor_ready = True
        self._connected_usb_udids = frozenset(udids)
        connected = {normalize_udid(udid) for udid in udids}
        self._device_change_refresh_pending = True
        if self.apply_in_progress or getattr(self, "_cache_restore_in_progress", False):
            return
        current = self.device_manager.get_current_device_udid()
        if current and normalize_udid(current) not in connected:
            self.device_manager.set_current_device(index=None)
            self._posterboard_selection_generation = getattr(self, "_posterboard_selection_generation", 0) + 1
            self._posterboard_selection_udid = None
            self._posterboard_selection_pending = False
            self._posterboard_waiting = {}
            self._posterboard_selection_error = ""
            self._storage_info = None
            self._battery_info = None
        if not self.device_manager.get_current_device_udid():
            for index, device in enumerate(self.device_manager.devices):
                if normalize_udid(device.udid) in connected:
                    self.change_selected_device(index)
                    break
        self._device_change_refresh_pending = True
        self._schedule_device_event_refresh()
        if hasattr(self, "ios_home"):
            self.ios_home.populate_device_picker()
            self.ios_home.update_device_info()
            self.ios_home.update_status()

    @QtCore.Slot()
    def _on_device_connection_changed(self):
        self._device_change_refresh_pending = True
        self._schedule_device_event_refresh()


    def _schedule_device_event_refresh(self):
        if not self._device_change_refresh_pending:
            return
        if (self.refresh_in_progress or self.apply_in_progress
                or getattr(self, "_cache_restore_in_progress", False)):
            return
        retrying = self._device_reconnect_expected() or getattr(self, "_device_discovery_retry_pending", False)
        self._device_refresh_timer.start(2000 if retrying else 450)


    @QtCore.Slot()
    def _refresh_after_device_event(self):
        if (self.refresh_in_progress or self.apply_in_progress
                or getattr(self, "_cache_restore_in_progress", False)):
            return
        if self._device_change_refresh_pending:
            self._device_change_refresh_pending = False
            self.refresh_devices()


    def _connection_alert(self, alert):
        if alert is None:
            return
        import logging

        from src.exceptions.device_errors import is_connection_error
        error = getattr(alert, "exc_value", None)
        if self._device_reconnect_expected() and error is not None and is_connection_error(error):
            logging.getLogger('GoldenNugget.refresh').debug(
                'Device is reconnecting after reboot: %s', alert.exc_value)
            self._device_change_refresh_pending = True
            self.connect_placeholder.set_scan_status(
                QCoreApplication.translate("Nugget", "Waiting for device after reboot…"), busy=True)
            return
        self._device_reconnect_until = 0
        self._last_connection_error = alert.txt
        from simpleidevice.exceptions import (
            PairingDialogResponsePendingError,
            PasswordRequiredError,
            UserDeniedPairingError,
        )
        if isinstance(error, PasswordRequiredError):
            self._connection_action = "unlock"
        elif isinstance(error, PairingDialogResponsePendingError):
            self._connection_action = "trust"
        elif isinstance(error, UserDeniedPairingError):
            self._connection_action = "denied"
        if getattr(self, "_connection_action", None):
            self.connect_placeholder.set_connection_action(self._connection_action)
            self.ios_home.connection_notice.setText(alert.txt)
            self.ios_home.connection_notice.show()
        logging.getLogger('GoldenNugget.refresh').warning('%s\n%s', alert.txt, alert.detailed_txt or '')
        self.connect_placeholder.set_scan_status(alert.txt, busy=True)

    def _retry_pending_connection(self):
        if getattr(self, "_connection_action", None) not in {"unlock", "trust"}:
            return
        self._device_change_refresh_pending = True
        self._schedule_device_event_refresh()

    def warn_for_dev_beta(self):
        if (getattr(self, "_dev_beta_warning_shown", False)
                or self.settings.value("hide_dev_beta_warning", False, type=bool)):
            return
        ver = self.device_manager.get_current_device_version()
        build = self.device_manager.get_current_device_build()
        if ver == "":
            return
        # Apple beta builds carry a lowercase-letter suffix ("24B5099f"); every
        # release build is uppercase+digits ("24A435"). An empty or unusual
        # build string never warns (and never crashes on ""[-1]).
        if not is_ios_beta_build(ver, build):
            return
        self._dev_beta_warning_shown = True
        dialog = _show_message(
            self,
            title=self.tr("Warning"),
            text=device_text(self.tr(
                "Warning: You are running an iOS beta build ({0}).\n\n"
                "This has been known to cause problems and potentially lead to bootloops.\n\n"
                "Use at your own risk!").format(f"{ver} ({build})"),
                self.device_manager.get_current_device_model()),
            icon="warning",
            check_text=self.tr("Don't show this warning again"),
        )
        if dialog.checked:
            self.settings.setValue("hide_dev_beta_warning", True)
            self.settings.sync()


    def refresh_devices_finished(self):
        self.refresh_in_progress = False
        if not getattr(self, "_usb_monitor_ready", False):
            self._connected_usb_udids = frozenset(device.udid for device in self.device_manager.devices
                                                 if device.connected_via_usb)
        from src.devicemanagement.constants import normalize_udid
        connected = {normalize_udid(udid) for udid in getattr(self, "_connected_usb_udids", ())}
        discovered = {normalize_udid(device.udid) for device in self.device_manager.devices
                      if device.connected_via_usb}
        self._device_discovery_retry_pending = bool(connected - discovered)
        if self._device_discovery_retry_pending:
            self._device_change_refresh_pending = True
        # From now on the device list is authoritative, so the connect
        # placeholder (when there is no device) may be shown.
        self.device_scan_completed = True
        action = getattr(self, "_connection_action", None)
        self.connect_placeholder.set_connection_action(action)
        self.ios_home.connection_notice.setVisible(bool(action))
        if action in {"unlock", "trust"}:
            QtCore.QTimer.singleShot(3000, self._retry_pending_connection)
        self.connect_placeholder.set_scan_status(
            QCoreApplication.translate("Nugget", "Device found.") if self.device_manager.devices else
            getattr(self, '_last_connection_error', '') or QCoreApplication.translate(
                "Nugget", "No device found. Check the cable, unlock the device and confirm Trust on its screen."), busy=False)
        # The thread's own ``finished -> deleteLater`` already freed the C++
        # object; drop our reference so closeEvent never probes a dead wrapper.
        try:
            self.refresh_worker_thread = None
        except Exception:
            pass
        self.toggle_thread_btns(disabled=False)
        if not self.device_manager.devices and hasattr(self, "ios_home"):
            # no device → no status bar card
            self.ios_home.set_statusbar_visible(False)

        # Keep the same phone selected when it remains connected; otherwise
        # DeviceManager selects the first newly discovered phone (or none).
        preferred = getattr(self, "_preferred_device_udid", None)
        selected_index = next((index for index, device in enumerate(self.device_manager.devices)
                               if device.udid == preferred),
                              self.device_manager.current_device_index if self.device_manager.devices else 0)
        if self.device_manager.devices:
            self.device_manager.set_current_device(selected_index)
            self._preferred_device_udid = self.device_manager.get_current_device_udid()
            selected_udid = self.device_manager.get_current_device_udid()
            self.change_selected_device(
                selected_index,
                warn_for_beta=selected_udid != getattr(self, "_refresh_previous_device_udid", None),
            )
        # HotLoad-hidden features are carved out of the iOS home and dock
        self._apply_hidden_feature_gating()
        # keep the iOS home in sync
        self.ios_home.refresh_device_combo()
        self.ios_home.update_device_info()
        self.ios_home.update_status()
        # no device -> gate the whole iOS shell behind the connect placeholder
        self._update_device_gate()
        self._maybe_show_mobile_promo()
        if self._device_reconnect_expected():
            target = getattr(self, '_reconnecting_udid', None)
            if any(device.udid == target for device in self.device_manager.devices):
                self._device_reconnect_until = 0
            else:
                # A USB endpoint can exist before lockdownd is ready. Keep
                # scanning even when no further USB attach event arrives.
                self._device_change_refresh_pending = True
        self._schedule_device_event_refresh()


    def change_selected_device(self, index, warn_for_beta=True):
        if len(self.device_manager.devices) > 0 and 0 <= index < len(self.device_manager.devices):
            self.device_manager.set_current_device(index=index)
            device_ver = Version(self.device_manager.data_singleton.current_device.version)
            # The Status Bar page is no longer force-hidden on iOS 27 -- the
            # carrier name is delivered through StatusBarOverrides.archive.
            # Visibility is owned by _apply_hidden_feature_gating() (HotLoad
            # aware), so just re-apply it here. The Solarium fallback tweak is
            # a different, iOS 26-only tweak and keeps its own gating.
            if device_ver >= Version("27.0"):
                tweaks_page = self.built_page("ios_tweaks")
                if tweaks_page is not None:
                    tweaks_page.set_force_solarium_fallback_visible(False)
            else:
                tweaks_page = self.built_page("ios_tweaks")
                if tweaks_page is not None:
                    tweaks_page.set_force_solarium_fallback_visible(True)
            self._apply_hidden_feature_gating()

            # force video looping on iPads
            is_iphone = self.device_manager.get_current_device_model().startswith("iPhone")
            if not is_iphone:
                # force looping
                tweaks[TweakID.PosterBoard].loop_video = True

            # swap out the current posterboard file
            self._load_selected_posterboard(self.device_manager.get_current_device_udid())

            # show the PB if initial load is true
            if self.initial_load:
                self.initial_load = False
                if len(tweaks[TweakID.PosterBoard].tendies) > 0:
                    self.show_ios_page(2)
                elif len(tweaks[TweakID.Templates].templates) > 0:
                    self.show_ios_page(14)
        else:
            self.device_manager.set_current_device(index=None)

        # update the interface
        self.updateInterfaceForNewDevice()
        self.ios_home.update_device_info()
        self.ios_home.update_status()
        if warn_for_beta and index > -1:
            self.warn_for_dev_beta()



    def _load_selected_posterboard(self, udid):
        if (getattr(self, "_posterboard_selection_udid", None) == udid
                and not getattr(self, "_posterboard_selection_error", "")):
            return
        self._posterboard_selection_generation = getattr(self, "_posterboard_selection_generation", 0) + 1
        self._device_selection_closing = False
        self._posterboard_selection_udid = udid
        self._posterboard_selection_pending = True
        self._posterboard_selection_error = ""
        self._posterboard_waiting = {}
        manager = tweaks[TweakID.PosterBoard].config_manager
        manager.database = None
        manager.staged_database = None
        manager.saved_items = []
        if not hasattr(self, "_posterboard_selection_workers"):
            self._posterboard_selection_workers = {}
        if udid in self._posterboard_selection_workers:
            return
        from src.gui.thread_workers.posterboard_selection import (
            PosterBoardSelectionWorker,
        )
        worker = PosterBoardSelectionWorker(udid, self)
        self._posterboard_selection_workers[udid] = worker
        worker.ready.connect(self._posterboard_selection_ready)
        worker.finished.connect(self._posterboard_selection_finished)
        worker.start()

    def _posterboard_selection_ready(self, udid, snapshot, error):
        if (udid != self.device_manager.get_current_device_udid()
                or udid != getattr(self, "_posterboard_selection_udid", None)):
            return
        self._posterboard_selection_pending = False
        self._posterboard_selection_error = error
        if snapshot is not None:
            manager = tweaks[TweakID.PosterBoard].config_manager
            manager.database, manager.saved_items = snapshot
        settings_page = self.built_page("ios_settings")
        if settings_page is not None:
            settings_page._refresh_saved_ids()
        callbacks = list(getattr(self, "_posterboard_waiting", {}).values())
        self._posterboard_waiting = {}
        generation = self._posterboard_selection_generation
        if callbacks and not self.apply_in_progress:
            self.ios_home.hide_process_status()
        for callback in callbacks:
            QtCore.QTimer.singleShot(0, lambda action=callback, expected=udid, revision=generation:
                action() if (self.device_manager.get_current_device_udid() == expected
                             and self._posterboard_selection_generation == revision
                             and not getattr(self, "_device_selection_closing", False)) else None)

    def _posterboard_selection_finished(self):
        worker = self.sender()
        if self._posterboard_selection_workers.get(worker.udid) is worker:
            del self._posterboard_selection_workers[worker.udid]
        worker.deleteLater()
        if (worker.udid == self.device_manager.get_current_device_udid()
                and getattr(self, "_posterboard_selection_pending", False)):
            self._posterboard_selection_udid = None
            self._load_selected_posterboard(worker.udid)

    def _defer_until_posterboard_ready(self, key, callback):
        if (not getattr(self, "_posterboard_selection_pending", False)
                or self.device_manager.get_current_device_udid() != getattr(self, "_posterboard_selection_udid", None)):
            return False
        self._posterboard_waiting[key] = callback
        self.ios_home.show_process_status(self.tr("Reading saved device configuration…"))
        return True


class SettingsMixin(AutosaveMixin, _WindowBase):
    """Settings/preset loading, theme switching and app-version label."""

    def loadSettings(self):
        try:
            # load the settings
            auto_reboot = self.settings.value("auto_reboot", True, type=bool)
            ignore_frame_limit = self.settings.value("ignore_pb_frame_limit", False, type=bool)
            disable_tendies_limit = self.settings.value("disable_tendies_limit", False, type=bool)
            auto_refresh_posterboard = self.settings.value("auto_refresh_posterboard", True, type=bool)
            use_backup_cache = self.settings.value("use_backup_cache", True, type=bool)

            skip_setup = self.settings.value("skip_setup", True, type=bool)
            supervised = self.settings.value("supervised", False, type=bool)
            organization_name = self.settings.value("organization_name", "", type=str)
            use_afc_media = self.settings.value("use_afc_media", True, type=bool)
            tweak_autosave = self.settings.value("tweak_autosave", True, type=bool)

            self.device_manager.pref_manager.auto_reboot = auto_reboot
            set_ignore_frame_limit(ignore_frame_limit)
            self.device_manager.pref_manager.disable_tendies_limit = disable_tendies_limit
            self.device_manager.pref_manager.auto_refresh_posterboard = auto_refresh_posterboard
            self.device_manager.pref_manager.use_backup_cache = use_backup_cache
            self.device_manager.pref_manager.use_afc_media = use_afc_media
            self.device_manager.pref_manager.skip_setup = skip_setup
            self.device_manager.pref_manager.supervised = supervised
            self.device_manager.pref_manager.organization_name = organization_name
            self.device_manager.pref_manager.tweak_autosave = tweak_autosave
        except Exception as e:
            # Never silent: a NameError here used to abort every assignment
            # below it, so the app quietly booted with default preferences
            # (and the Settings switches read back OFF after a restart).
            get_logger("gui").warning("loadSettings failed: %s", e, exc_info=True)


    def autosave_enabled(self) -> bool:
        """Whether the AutoSave preset is written/loaded at all.

        Read through instead of cached on the window so flipping the Settings
        switch takes effect immediately, with no restart.
        """
        try:
            return bool(self.device_manager.pref_manager.tweak_autosave)
        except Exception:
            # never let a missing pref break tweak handling: autosave is the
            # historical default, so fall back to it
            return True


    def _load_last_preset(self):
        """Load the latest autosaved preset on startup.

        Prefers the AutoSave preset (written on every tweak change) so the UI
        restores the most recent configuration. Falls back to the last
        manually-loaded preset when no autosave exists.

        With autosave turned off the AutoSave preset is NOT loaded: the file is
        deliberately left on disk (it can still be loaded by hand), but
        restoring a frozen snapshot on every launch would be misleading when
        the app no longer keeps it up to date.
        """
        if self.autosave_enabled() and "AutoSave" in self.preset_manager.list_presets():
            if not self.preset_manager.load_preset("AutoSave"):
                get_logger().error("Could not restore AutoSave: %s", self.preset_manager.last_transfer_error)
            return
        last_preset = self.settings.value("last_loaded_preset", "", type=str)
        if last_preset:
            self.preset_manager.load_preset(last_preset)




    def _sync_settings(self):
        """Sync settings to disk immediately after critical changes."""
        try:
            self.settings.sync()
        except Exception:
            pass  # Best effort



class NavigationMixin(_WindowBase):
    """Page structure and the shared iOS navigation bar."""

    def _update_shared_nav(self, index: int):
        # the iOS home page is full-screen — no header at all
        self.ios_nav.setVisible(index != 0)
        if index == 0:
            self.ios_nav.clear_right_action()
            return
        title = self._ios_page_titles.get(index, "")
        self.ios_nav.set_title(title)
        self.ios_nav.set_back_visible(True)
        icons = {
            1: "toggles", 2: "wallpaper", 3: "hdd", 4: "gear",
            5: "app-indicator", 6: "check-circle", 7: "phone",
            8: "gear", 9: "liquid-glass", 10: "brush",
            11: "lock", 12: "folder",
        }
        from src.gui.ios.feature_icons import FEATURE_PAGE_ICONS
        icon = icons.get(index)
        path = FEATURE_PAGE_ICONS.get(index, f":/icon/{icon}.svg" if icon else None)
        self.ios_nav.set_icon(path)
        page = self.page_at(index)
        provider = getattr(page, "nav_categories", None) if page is not None else None
        if callable(provider):
            # Pages whose rows carry no section widgets (the QML-drawn Tweaks
            # list) name their categories themselves.
            categories = list(provider())
        else:
            categories = []
            seen = set()
            for label, _ in self._page_section_targets(page) if page is not None else ():
                if label in seen:
                    continue
                seen.add(label)
                categories.append((label, lambda p=page, name=label:
                                   self._jump_to_page_section(p, name)))
        self.ios_nav.set_categories(categories)
        right = self._nav_right_actions.get(index)
        if right:
            self.ios_nav.set_right_actions(_right_action_list(right))
        else:
            self.ios_nav.clear_right_action()


    def _page_section_targets(self, page):

        scrolls = page.findChildren(QtWidgets.QScrollArea)
        headers = page.findChildren(IOSCollapsibleSection) + page.findChildren(IOSSectionHeader)
        for widget in headers:
            if not widget.isVisibleTo(page):
                continue
            if not any(area.widget() is not None and
                       area.widget().isAncestorOf(widget) for area in scrolls):
                continue
            if isinstance(widget, IOSCollapsibleSection):
                yield widget._title, widget
            elif isinstance(widget, IOSSectionHeader):
                yield widget.property("navigationTitle") or widget.text(), widget

    def _jump_to_page_section(self, page, name):

        for label, target in self._page_section_targets(page):
            if label != name:
                continue
            if isinstance(target, IOSCollapsibleSection):
                target.set_expanded(True)
            for scroll in page.findChildren(QtWidgets.QScrollArea):
                content = scroll.widget()
                if content is None or not content.isAncestorOf(target):
                    continue
                def jump(area=scroll, item=target, body=content):
                    if body.layout():
                        body.layout().activate()
                    position = item.mapTo(body, QtCore.QPoint(0, 0)).y()
                    bar = area.verticalScrollBar()
                    target = max(0, min(bar.maximum(), position - 12))
                    if hasattr(self, 'liquid'):
                        from awesomeui.liquid.motion import animate
                        animate(area, bar.value(), target, lambda value: bar.setValue(round(value)), duration=320)
                    else:
                        bar.setValue(target)
                QtCore.QTimer.singleShot(0, jump)
                return

    def show_ios_page(self, index: int):
        if index == 11:
            from src.devicemanagement.passcode_support import (
                current_passcode_theme_reason,
            )
            if current_passcode_theme_reason(self.device_manager):
                self.ios_home.update_passcode_support()
                return
        self.content_stack.setCurrentIndex(0)
        self.set_ios_page(index)


    # iOS-style page transition: the incoming page slides in from the right, one
    # full page width, so it enters from off-screen rather than merely nudging.
    # Only the content area moves — the shared nav bar above the stack stays put,
    # which is what the stock iOS push looks like.
    #
    # The curve is deliberately soft and the duration long: a short OutCubic
    # reads as a snap on a page as tall as the window, so it drifts in instead.
    # Returning to Home uses the reverse direction so the back navigation feels
    # like a real stack pop instead of an abrupt page replacement.
    PAGE_SLIDE_MS = 240
    HOME_PAGE = 0

    def set_ios_page(self, index: int, animate: bool = True):
        """The only place that switches the iOS page stack.

        Guards the index, snaps any page still mid-slide to its final spot and
        then slides the incoming page in. Home enters from the left when it is
        opened as the destination of a back navigation.
        """
        stack = self.ios_pages
        if not isinstance(index, int) or index < 0 or index >= stack.count():
            return
        if getattr(self, "_posterboard_selection_pending", False):
            self._posterboard_waiting.pop("navigation", None)
        if index in (2, 4) and self._defer_until_posterboard_ready(
                "navigation", lambda: self.set_ios_page(index, animate)):
            return
        # First navigation to a reserved page takes the deferred path: the
        # reserved slot (a "Loading… Please Wait" screen) is shown right away
        # and the page is built after it paints — MainWindow._defer_page_build.
        name = self._page_names.get(index)
        if name in self._lazy_pages:
            self._defer_page_build(index, name)
            return
        target = self.ios_pages.widget(index)
        if target is None:
            return
        if getattr(target, "_device_rebuild_pending", False):
            device = self.device_manager.data_singleton.current_device
            signature = tuple(getattr(device, key, None)
                              for key in ("udid", "model", "version", "build"))
            content = getattr(target, "content", None)
            if getattr(content, "_device_signature", None) != signature:
                target.rebuild()
            target._device_rebuild_pending = False
        if stack.currentIndex() == index:
            return
        self._stop_page_slide()
        stack.setCurrentIndex(index)
        page = target
        if (hasattr(page, "_retheme")
                and getattr(page, "_applied_theme_revision", -1)
                != self._color_theme.revision):
            page._retheme()
            page._applied_theme_revision = self._color_theme.revision
        if animate and not hasattr(self, "liquid") and stack.isVisible() and index not in (1, 3):
            self._slide_page_in(page, from_left=index == self.HOME_PAGE)

    def _slide_page_in(self, page, from_left=False):
        if not isinstance(page, QtWidgets.QWidget):
            return
        y = page.y()
        if page.width() <= 0 or page.height() <= 0:
            page.move(QtCore.QPoint(0, y))
            return
        anim = QtCore.QPropertyAnimation(page, b"pos", self)
        start_x = -page.width() if from_left else page.width()
        start_pos = QtCore.QPoint(start_x, y)
        end_pos = QtCore.QPoint(0, y)
        # Move before starting the animation so the freshly selected page is
        # never painted once at its final position and then snapped away.
        page.move(start_pos)
        anim.setDuration(self.PAGE_SLIDE_MS + (40 if from_left else 0))
        anim.setStartValue(start_pos)
        anim.setEndValue(end_pos)
        anim.setEasingCurve(QtCore.QEasingCurve.Type.OutCubic)
        self._page_slide_anim = anim
        anim.finished.connect(self._stop_page_slide)
        anim.start(QtCore.QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)

    def _stop_page_slide(self):
        """End a running page slide at once, so no page is left half-slid."""
        anim = getattr(self, "_page_slide_anim", None)
        if anim is None:
            return
        self._page_slide_anim = None
        try:
            page = anim.targetObject()
            anim.stop()
        except RuntimeError:
            return
        if page is not None:
            try:
                page.move(QtCore.QPoint(0, page.y()))
            except RuntimeError:
                pass


    def open_presets_section(self):
        """Open the dedicated preset manager page."""
        self.content_stack.setCurrentIndex(0)
        self.set_ios_page(12)
        self._update_shared_nav(12)


    def eventFilter(self, obj, event):
        """Handle ESC and the mouse back button as navigation-back."""
        if QtWidgets.QApplication.activeModalWidget() is not None:
            return False
        # The filter is application-wide; separate windows own their Escape
        # and mouse-back events, even when parented to the main window.
        if not isinstance(obj, QtWidgets.QWidget) or obj.window() is not self:
            return False
        try:
            etype = event.type()
        except (AttributeError, TypeError):
            return False
        if etype == QtCore.QEvent.Type.KeyPress and event.key() == QtCore.Qt.Key.Key_Escape:
            return self._go_back()
        if etype == QtCore.QEvent.Type.MouseButtonPress and event.button() in (
                QtCore.Qt.MouseButton.BackButton, QtCore.Qt.MouseButton.ExtraButton1):
            return self._go_back()
        return False


    def _go_back(self) -> bool:
        """Subpage -> iOS home (staying there is not a back action)."""
        if (self.content_stack.currentIndex() == 0
                and self.ios_pages.currentIndex() != 0):
            self.set_ios_page(0)
            return True
        return False


class ApplyMixin(_WindowBase):
    """Apply/reset orchestration, alerts and dialog prompts."""

    # IOSSummaryDialog extra-button result when the user asks to update the
    # backup cache from the pre-apply summary (QDialog.Accepted=1/Rejected=0).
    _SUMMARY_UPDATE_CACHE = 2

    def update_label(self, txt: str):
        # Mirror progress into the iOS surfaces (home indicator + Apply page)
        try:
            if txt:
                if (not getattr(self, '_attention_notified', False)
                        and is_waiting_after_reboot(txt)):
                    # Only the post-reboot reconnect wait means the user must act.
                    # Passcode prompts during the pre-reboot backup do not —
                    # notifying there made the alert arrive long before reboot.
                    self._attention_notified = True
                    notify(QCoreApplication.translate("Nugget", "Need your attention"),
                           QCoreApplication.translate(
                               "Nugget",
                               "The device rebooted while applying tweaks. "
                               "Unlock it and keep it connected."))
                self.ios_home.show_process_status(txt)
                self.ios_apply.set_status(txt)
        except Exception:
            pass


    def remove_tweaks_clicked(self):
        if not self.device_manager.get_current_device_udid():
            return
        dialog = ResetDialog(device_manager=self.device_manager, apply_reset=self.apply_changes)
        dialog.exec()


    @QtCore.Slot()
    def apply_tweaks_clicked(self):
        self.apply_changes()


    def _build_apply_summary(self) -> tuple:
        """Human-readable breakdown of what an apply would change.

        Returns ``(lines, total)`` — ``lines`` feed the pre-apply summary
        dialog, ``total`` is the summed change count (0 = nothing to do).
        """
        from src.tweaks.registry import SPECS_BY_SECTION, Section
        from src.tweaks.tweak_loader import load_daemons, load_plist_tweaks
        load_plist_tweaks()
        load_daemons()

        lines = []
        total = 0

        def add(label, count):
            nonlocal total
            if count > 0:
                total += count
                lines.append(f"• {label}: {count}")

        for section in Section:
            enabled = sum(
                1 for spec in SPECS_BY_SECTION[section]
                if getattr(tweaks.get(spec.id), "enabled", False))
            if enabled:
                add(QCoreApplication.translate("Nugget", section.value), enabled)

        pb = tweaks.get(TweakID.PosterBoard)
        if pb is not None:
            add(QCoreApplication.translate("Nugget", "PosterBoard"), len(pb.tendies))

        tmpl = tweaks.get(TweakID.Templates)
        if tmpl is not None:
            add(QCoreApplication.translate("Nugget", "Templates"), len(tmpl.templates))

        st = tweaks.get(TweakID.StatusBar)
        if st is not None:
            try:
                add(QCoreApplication.translate("Nugget", "Status Bar"), st.count_overrides())
            except Exception:
                pass

        dm = tweaks.get(TweakID.Daemons)
        if dm is not None:
            add(QCoreApplication.translate("Nugget", "Daemons"),
                sum(1 for v in getattr(dm, "value", {}).values() if v))

        it = tweaks.get(TweakID.IconThemes)
        if it is not None:
            add(QCoreApplication.translate("Nugget", "Icon Themes"), len(it.themes))

        return lines, total


    def _confirm_apply_summary(self) -> bool:
        """Show the pre-apply summary; True only if the user confirms.

        When the backup cache is enabled, an extra "Update Cache" button lets
        the user force a cache refresh right here — the running summary shows
        the cache's creation date, the refresh runs in a background thread,
        and the dialog re-opens with the fresh date.
        """
        if not self.device_manager.get_current_device_udid():
            _show_message(
                self,
                title=QCoreApplication.translate("Nugget", "No iPhone connected"),
                text=QCoreApplication.translate(
                    "Nugget", "Connect and unlock an iPhone before applying tweaks."),
                icon="warning")
            return False
        liquid = getattr(self, 'liquid', None)
        if liquid is not None and liquid.restore._confirming:
            return liquid.restore.confirm_review()
        cache_enabled = self._backup_cache_enabled()
        while True:
            lines, total = self._build_apply_summary()
            if not lines:
                _show_message(
                    self,
                    title=QCoreApplication.translate("Nugget", "Nothing to apply"),
                    text=QCoreApplication.translate(
                        "Nugget",
                        "No tweaks, daemons, wallpapers or templates are enabled. "
                        "Enable something first."),
                    icon="info")
                return False
            if cache_enabled:
                cache_line = self._backup_cache_summary_line()
                if cache_line:
                    lines.append(cache_line)
            storage_warning = self._storage_warning_line()
            if storage_warning:
                lines.append(storage_warning)
            storage_estimate = self._storage_estimate_line()
            if storage_estimate:
                lines.append(storage_estimate)
            lines.append(self._time_estimate_line(total))
            battery_warning = self._battery_warning_line()
            if battery_warning:
                lines.append(battery_warning)
            compatibility_warning = self._compatibility_warning_line()
            if compatibility_warning:
                lines.append(compatibility_warning)
            from src.gui.ios.components import IOSSummaryDialog
            report = self._risk_report()
            risk_panel = acknowledge = None
            if report is not None:
                from src.controllers.risk_assessment import RiskLevel
                from src.gui.ios.risk_panel import RiskPanel
                risk_panel = RiskPanel(report)
                if report.level == RiskLevel.HIGH:
                    acknowledge = QCoreApplication.translate(
                        "RiskAssessment", "I understand the risks and want to apply anyway")
            dlg = IOSSummaryDialog(
                title=QCoreApplication.translate("Nugget", "Apply Tweaks"),
                lines=lines,
                muted=QCoreApplication.translate(
                    "Nugget",
                    "Your device reboots when it's done. If you turn Find My off "
                    "for this apply, turn it back on afterwards. A protective "
                    "backup runs first."),
                confirm_text=QCoreApplication.translate("Nugget", "Apply"),
                extra_button=(QCoreApplication.translate("Nugget", "Update Cache")
                              if cache_enabled else ""),
                parent=self, details_callback=self._show_apply_preview,
                header_widget=risk_panel, acknowledge_text=acknowledge or "",
                preview_callback=self.show_device_twin)
            res = dlg.exec()
            if res == self._SUMMARY_UPDATE_CACHE:
                self._run_cache_update()
                # Re-open the summary (with the refreshed cache date) so the
                # user can review and then confirm or cancel.
                continue
            if res != QtWidgets.QDialog.Accepted:
                return False
            return self._confirm_tweak_conflicts()

    def show_device_twin(self, parent=None):
        from src.gui.dialogs.device_twin import show_current_twin
        show_current_twin(self, parent if isinstance(parent, QtWidgets.QWidget) else self)

    def _risk_report(self):
        """Risk verdict for the current selection, or None if it cannot be built."""
        try:
            from src.controllers.apply_preview import load_preview
            from src.controllers.hotload import HotLoad
            from src.controllers.preset_manager import PresetManager
            from src.controllers.risk_assessment import apply_factors, assess
            from src.controllers.tweak_conflicts import current_conflicts
            manager = self.device_manager
            version = manager.get_current_device_version() or ""
            model = manager.get_current_device_model() or ""
            hotload = HotLoad(manager.pref_manager.settings)
            context = dict(device_version=version, device_model=model)
            hidden = hotload.hidden_tweak_names(**context)
            data = {name: entry for name, entry in PresetManager()._serialize()["tweaks"].items()
                    if name not in hidden and hotload.rule_for(name, **context) is None}
            battery = getattr(self, "_battery_info", None)
            if not battery or battery.get("udid") != manager.get_current_device_udid():
                battery = None
            board = tweaks.get(TweakID.PosterBoard)
            extra = apply_factors(
                conflicts=len(current_conflicts(manager)),
                battery=battery,
                storage_low=bool(self._storage_warning_line()),
                first_apply=load_preview(manager.get_current_device_udid(), version) is None,
                wallpapers=len(board.tendies) if board is not None else 0)
            templates = tweaks.get(TweakID.Templates)
            if templates is not None and "Templates" in data:
                from src.controllers.risk_assessment import community_factors
                from src.tweaks.posterboard.community_tweaks import active
                extra += community_factors(active(
                    [(item.name, getattr(item, "tweaks", [])) for item in templates.templates], version))
            return assess(data, version, model, hotload=hotload, extra=extra)
        except Exception:
            import logging
            logging.getLogger("GoldenNugget.risk").exception("Could not assess apply risk")
            return None

    def _storage_warning_line(self):
        """Return a warning when the selected device has little free space."""
        info = getattr(self, "_storage_info", None)
        current_udid = self.device_manager.get_current_device_udid()
        if not info or not current_udid or info.get("udid") != current_udid:
            return None
        total = int(info.get("total", 0) or 0)
        free = int(info.get("free", 0) or 0)
        if total <= 0 or free < 0:
            return None
        # iOS restores need working room in addition to the tweak payloads.
        # Use the larger of 5 GiB or 10% of the data volume as a conservative
        # warning threshold; this warns without blocking the user's choice.
        threshold = max(5 * 1024 ** 3, int(total * 0.10))
        if free >= threshold:
            return None
        return QCoreApplication.translate(
            "Nugget",
            "⚠ Low iPhone storage: {0} GB free. Restoring tweaks may require "
            "at least {1} GB free and could fail if the device runs out of space."
        ).format(f"{free / (1024 ** 3):.1f}", f"{threshold / (1024 ** 3):.1f}")

    def _storage_estimate_line(self):
        """Show the recommended working room for backup and restore."""
        info = getattr(self, "_storage_info", None)
        current_udid = self.device_manager.get_current_device_udid()
        if not info or not current_udid or info.get("udid") != current_udid:
            return None
        total = int(info.get("total", 0) or 0)
        if total <= 0:
            return None
        recommended = max(5 * 1024 ** 3, int(total * 0.10))
        return QCoreApplication.translate(
            "Nugget",
            "Estimated working space: keep at least {0} GB free for the backup and restore."
        ).format(f"{recommended / (1024 ** 3):.1f}")

    def _time_estimate_line(self, selected_count):
        """Give a deliberately conservative estimate for the apply flow."""
        count = max(1, int(selected_count or 0))
        seconds = 120 + (count * 8)
        minutes, remainder = divmod(seconds, 60)
        if remainder >= 30:
            minutes += 1
        return QCoreApplication.translate(
            "Nugget",
            "Estimated time: about {0} minutes, depending on the iPhone and connection."
        ).format(minutes)

    def _battery_warning_line(self):
        info = getattr(self, "_battery_info", None)
        current_udid = self.device_manager.get_current_device_udid()
        if not info or info.get("udid") != current_udid:
            return None
        percent = info.get("percent")
        if percent is None or bool(info.get("charging", False)) or percent > 20:
            return None
        return QCoreApplication.translate(
            "Nugget",
            "⚠ Low iPhone battery: {0}%. Connect the charger before restoring."
        ).format(int(percent))

    def _compatibility_warning_line(self):
        from src.gui.ios.compat import compatibility_reasons, device_family
        from src.tweaks.registry import SPECS_BY_ID
        version = self.device_manager.get_current_device_version() or ""
        model = self.device_manager.get_current_device_model() or ""
        if not version or not model:
            return None
        family = device_family(model)
        is_iphone = None if family is None else family == "iphone"
        incompatible = []
        for tweak_id, spec in SPECS_BY_ID.items():
            tweak = tweaks.get(tweak_id)
            if tweak is None or not getattr(tweak, "enabled", False):
                continue
            reasons = compatibility_reasons(tweak_id, version, model, is_iphone)
            if reasons:
                incompatible.append((spec.title, "; ".join(reasons)))
        if not incompatible:
            return None
        names = ", ".join(f"{title} ({reason})" for title, reason in incompatible[:4])
        if len(incompatible) > 4:
            names += QCoreApplication.translate("Nugget", " and more")
        return QCoreApplication.translate(
            "Nugget",
            "⚠ Compatibility warning: {0} selected tweak(s) do not match {1} ({2}): {3}."
        ).format(len(incompatible), version, model, names)

    def _confirm_tweak_conflicts(self):
        from src.controllers.tweak_conflicts import current_conflicts
        conflicts = current_conflicts(self.device_manager)
        if not conflicts:
            return True
        dialog = _show_message(
            self,
            title=QCoreApplication.translate("TweakConflicts", "Conflicting tweaks"),
            text=QCoreApplication.translate(
                "TweakConflicts", "Some selected tweaks contradict or overwrite each other. "
                "Return to the list to change your selection, or continue with the current selection."),
            informative="\n\n".join(item.description() for item in conflicts[:5]),
            detail="\n\n".join(item.description() for item in conflicts),
            icon="warning",
            buttons=(
                (QCoreApplication.translate("TweakConflicts", "Review selection"), False),
                (QCoreApplication.translate("TweakConflicts", "Continue anyway"), False),
            ),
            default_index=0,
            cancel_index=0,
        )
        return dialog.choice == 1

    def _show_apply_preview(self, parent):
        from src.controllers.apply_preview import load_preview, safe_capture_preview
        from src.gui.dialogs.apply_preview import ApplyPreviewDialog
        manager = self.device_manager
        preview = safe_capture_preview(manager)
        previous = None
        conflicts = []
        lines = []
        if preview is None:
            lines = [QCoreApplication.translate(
                "ApplyPreview", "The preview could not be built. See the session log for details.")]
        else:
            previous = load_preview(manager.get_current_device_udid(),
                                    manager.get_current_device_version())
            from src.controllers.tweak_conflicts import current_conflicts
            conflicts = [item.description() for item in current_conflicts(manager)]
        dialog = ApplyPreviewDialog(lines, parent, preview=preview, previous=previous, conflicts=conflicts)
        dialog.exec()
        dialog.deleteLater()

    def _backup_cache_enabled(self) -> bool:
        return (self.device_manager.pref_manager.use_backup_cache
                and not os.environ.get("GOLDENNUGGET_NO_BACKUP_CACHE"))

    def _backup_cache_summary_line(self) -> str:
        udid = self.device_manager.get_current_device_udid()
        if not udid:
            return ""
        from src.restore.protective_cache import peek_cache_info
        info = peek_cache_info(udid)
        q = QCoreApplication.translate
        if info is None:
            return q(
                "Nugget",
                "• Backup cache: none yet (will be created on this apply)")
        return q(
            "Nugget",
            "• Backup cache from: {0} (reused if fresh)").format(
                info.get("created") or "unknown")

    def _run_cache_update(self) -> bool:
        """Force a backup-cache refresh in a background thread, modally.

        Returns True only when the refresh ran to completion. The progress
        dialog stays open until ``finished_with_result`` fires; a failure
        already surfaced through the alert pipeline.
        """
        from src.gui.thread_workers.apply_worker import CacheUpdateThread
        udid = self.device_manager.get_current_device_udid()
        if not udid:
            _show_message(
                self,
                title=QCoreApplication.translate("Nugget", "Update Cache"),
                text=QCoreApplication.translate(
                    "Nugget", "No device is selected. Connect your device first."),
                icon="info")
            return False
        worker = CacheUpdateThread(manager=self.device_manager)
        self._cache_update_thread = worker  # keep a strong ref while running
        prog = _ProgressWindow(
            self,
            title=QCoreApplication.translate("Nugget", "Update Cache"),
            label=QCoreApplication.translate("Nugget", "Updating backup cache..."))
        result = [False]

        def _on_progress(txt):
            prog.setLabelText(txt)

        def _on_finish(ok: bool, _err: str):
            result[0] = ok
            prog.done(0)

        worker.progress.connect(_on_progress)
        worker.finished_with_result.connect(_on_finish)
        worker.alert.connect(self.alert_message)
        worker.finished.connect(worker.deleteLater)
        worker.start()
        # Modal event loop — worker signals keep flowing until _on_finish closes it.
        prog.exec()
        return result[0]


    def apply_changes(self, reset_pages: list=None):
        if self.apply_in_progress or getattr(self, '_cache_restore_in_progress', False):
            self.show_ios_page(6)
            return
        if not self.device_manager.get_current_device_udid():
            _show_message(
                self,
                title=QCoreApplication.translate("Nugget", "No device connected"),
                text=QCoreApplication.translate(
                    "Nugget", "Connect a device before applying or removing tweaks."),
                icon="info")
            return
        if self._defer_until_posterboard_ready("apply", lambda: self.apply_changes(reset_pages)):
            return
        if getattr(self, "_posterboard_selection_error", ""):
            _show_message(
                self,
                title=self.tr("Device configuration unavailable"),
                text=self.tr(
                    "The saved wallpaper configuration could not be read. "
                    "Reconnect the device before applying changes.")
                    + "\n\n" + self._posterboard_selection_error,
                icon="warning")
            return
        if not self.apply_in_progress:
            # Applies (not resets) get a what-will-change summary first.
            if reset_pages is None and not self._confirm_apply_summary():
                return
            self.dismiss_operation_result()
            self.apply_in_progress = True
            self._attention_notified = False
            self.show_ios_page(6)
            self.toggle_thread_btns(disabled=True)
            self.worker_thread = ApplyThread(manager=self.device_manager, settings=self.settings, reset_pages=reset_pages)
            self.worker_thread.progress.connect(self.update_label)
            self.worker_thread.operation_stage.connect(self.ios_apply.set_stage)
            self.worker_thread.operation_stage.connect(self.ios_home.progress_card.set_stage)
            self.worker_thread.alert.connect(self.alert_message)
            self.worker_thread.request_text.connect(self.on_password_request)
            self.worker_thread.choice_prompt.connect(self.on_choice_prompt)
            self.worker_thread.finished_with_result.connect(self.finish_apply_thread)
            self.worker_thread.finished.connect(self.worker_thread.deleteLater)
            self.worker_thread.start()

    def alert_message(self, alert: Optional[ApplyAlertMessage], log_to_console: bool = True):
        if alert is None:
            # do sudo dialog input
            get_sudo_pwd() # clear if it is already there
            dialog = _show_message(
                None,
                title=QCoreApplication.translate("Nugget", "Enter Sudo Password"),
                text=QCoreApplication.translate("Nugget", "Enter Your Computer's Password:"),
                input_label=QCoreApplication.translate("Nugget", "Password"),
                password=True,
                buttons=(QCoreApplication.translate("Nugget", "OK"),
                         QCoreApplication.translate("Nugget", "Cancel")),
                cancel_index=1)
            if dialog.choice == 0 and dialog.input_text:
                set_sudo_pwd(dialog.input_text)
            return
        alert.txt = device_text(alert.txt, self.device_manager.get_current_device_model())
        if log_to_console:
            print(alert.txt)
        # Backend messages that did not pick an explicit icon default to
        # the error renderer (QMessageBox.Critical).
        icon = _qt_alert_icon(alert.icon)
        # Apply/reset failures carry a traceback: route them through the same
        # parsed crash dialog (severity/likely cause + Copy Error + Report on
        # GitHub + Open Log), instead of a raw message box.
        if (icon == QtWidgets.QMessageBox.Critical
                and alert.exc_type is not None and alert.detailed_txt):
            from src.gui.crash_ui import _classify
            info = _classify(alert.exc_type, alert.exc_value)
            self._embedded_alert_error(alert, info)
            return
        kind = ("critical" if icon == QtWidgets.QMessageBox.Critical
                else "warning" if icon == QtWidgets.QMessageBox.Warning
                else "info")
        buttons = [(QCoreApplication.translate("Nugget", "OK"), False)]
        if alert.backup_path:
            buttons.append((self.tr("Restore data from backup"), False))
        dialog = _show_message(
            self,
            title=alert.title,
            text=alert.txt,
            detail=alert.detailed_txt or "",
            icon=kind,
            buttons=buttons)
        if alert.backup_path and dialog.choice == 1:
            self._start_cache_restore()


    def _embedded_alert_error(self, alert: ApplyAlertMessage, info: dict):
        """Show an apply failure through the crash/error dialog."""
        # Need the restore callback to survive the dialog's exec() lifetime.
        def _restore():
            self._start_cache_restore()
        from src.gui.crash_ui import show_error_dialog
        show_error_dialog(
            summary=alert.txt,
            traceback_text=alert.detailed_txt,
            info=info,
            backup_path=alert.backup_path,
            on_restore=_restore if alert.backup_path else None,
        )


    def _start_cache_restore(self):
        from src.gui.thread_workers.apply_worker import RestoreCacheThread
        from src.restore.recovery_source import locate_restore_source
        if getattr(self, '_cache_restore_in_progress', False):
            return
        if self.apply_in_progress:
            # A restore and an apply/reset must never drive the device at the
            # same time — both open their own lockdown sessions.
            self.alert_message(ApplyAlertMessage(
                txt="Cannot restore data while an apply/reset is in progress.",
                title="Restore data",
                icon=QtWidgets.QMessageBox.Warning,
            ), log_to_console=False)
            return
        source, _ = locate_restore_source(self.device_manager.get_current_device_udid())
        if source is None:
            self.alert_message(ApplyAlertMessage(
                txt="No usable protective backup was found for the selected device. "
                    "Check Settings > Backup/Cache Location and select the folder containing your existing backup.",
                title="No backup available", icon=QtWidgets.QMessageBox.Warning,
            ), log_to_console=False)
            return
        self._cache_restore_in_progress = True
        self.show_ios_page(6)
        # Hold the thread on the window like ApplyThread/RefreshDevicesThread
        # do. A bare local reference lets the Python wrapper be garbage-
        # collected while the native thread is still running, which Qt reports
        # as the "QThread: Destroyed while thread '' is still running" crash
        # in the middle of a device restore.
        worker = RestoreCacheThread(manager=self.device_manager)
        self.ios_home.set_operation_busy(True)
        self.ios_home.progress_card.set_stage("restore")
        self.ios_apply.set_busy(True)
        self.ios_apply.set_stage('restore')
        self._cache_restore_thread = worker
        worker.progress.connect(self._update_restore_label)
        worker.alert.connect(self.alert_message)
        # The media push can hit a device that is paired but still locked after
        # the reboot, so the recovery needs the same Abort/Resume dialog the
        # apply gets.
        worker.choice_prompt.connect(self.on_choice_prompt)
        worker.finished_with_result.connect(self._finish_cache_restore)
        worker.finished.connect(self._cache_restore_thread_finished)
        worker.finished.connect(worker.deleteLater)
        worker.start()


    def _update_restore_label(self, txt: str):
        try:
            self.ios_home.show_process_status(txt)
            self.ios_apply.set_status(txt)
        except Exception:
            pass


    def _finish_cache_restore(self, success: bool, error_msg: str = ""):
        self._cache_restore_in_progress = False
        self._operation_result_visible = True
        self.ios_home.set_operation_busy(False)
        self.ios_home._hide_timer.stop()
        self.ios_home.hide_process_status()
        self.ios_apply.set_busy(False)
        # set_busy(False) alone leaves the progress card showing its last
        # state (100% "Finishing this stage…" + the do-not-disconnect
        # warning); set_status("") is what hides it, same as the apply flow.
        self.ios_apply.set_status("")
        self.ios_apply.result_card.show_result(success, error_msg or (
            self.tr('Backup restored.') if success else self.tr('Restore did not complete.')),
            False, False, self.device_manager.get_current_device_model())
        worker = getattr(self, "_cache_restore_thread", None)
        control = getattr(worker, "find_my_wait", None)
        cancelled = bool(control and control.snapshot()[2])
        if cancelled:
            self.ios_home.result_card.show_result(False, error_msg, False, False, self.device_manager.get_current_device_model())
        elif not success or error_msg:
            try:
                self.alert_message(ApplyAlertMessage(
                    txt=f"Restore data: {error_msg or 'failed'}",
                    title="Restore data",
                    icon=QtWidgets.QMessageBox.Critical,
                ), log_to_console=False)
            except Exception:
                pass
        self._schedule_device_event_refresh()


    def _cache_restore_thread_finished(self):
        # run() returned, so the native thread is done; drop the window's
        # reference (deleteLater is already queued via the other connection).
        try:
            self._cache_restore_thread = None
        except Exception:
            pass


    def on_password_request(self, title: str, label: str, box):
        try:
            dialog = _show_message(
                self,
                title=title,
                text=label,
                input_label=QCoreApplication.translate("Nugget", "Password"),
                password=True,
                buttons=(QCoreApplication.translate("Nugget", "OK"),
                         QCoreApplication.translate("Nugget", "Cancel")),
                cancel_index=1)
            password = dialog.input_text if dialog.choice == 0 else ""
            box.put(password if password else None)
        except Exception:
            try:
                box.put(None)
            except Exception:
                pass


    def on_choice_prompt(self, title: str, text: str, box):
        """Main-thread Abort/Resume dialog (e.g. device locked too long after
        the security recovery). Built here — never on the worker thread — and
        the decision is boxed back to the waiting worker."""
        try:
            dialog = _show_message(
                self,
                title=title,
                text=text,
                icon="warning",
                buttons=(QCoreApplication.tr("Abort"), QCoreApplication.tr("Resume")),
                default_index=1,
                cancel_index=0)
            result = "resume" if dialog.choice == 1 else "abort"
        except Exception:
            result = "abort"
        try:
            box.put(result)
        except Exception:
            pass


    def finish_apply_thread(self, success: bool = False, error_msg: str = ""):
        if success and self.device_manager.pref_manager.auto_reboot:
            self._expect_device_reboot()
        self.apply_in_progress = False
        self._operation_result_visible = True
        self.toggle_thread_btns(disabled=False)
        try:
            # Probe, never build: getattr on a reserved page would construct the
            # whole Settings page (QML engine included) just to call a method
            # that does not exist. _refresh_history is not defined today; keep
            # the hook for a page that provides it later.
            settings_page = self.built_page("ios_settings")
            if settings_page is not None and hasattr(settings_page, "_refresh_history"):
                settings_page._refresh_history()
        except Exception:
            pass
        worker = getattr(self, 'worker_thread', None)
        is_reset = worker is not None and worker.reset_pages is not None
        from src.gui.ios.operation_result import result_text
        text = result_text(success, error_msg,
            reset_pages=worker.reset_pages if is_reset else None,
            preview=getattr(self.device_manager, '_last_operation_preview', None))
        self.ios_home._hide_timer.stop()
        self.ios_home.hide_process_status()
        restart_required = success and not self.device_manager.pref_manager.auto_reboot
        self.ios_home.result_card.show_result(success, text, is_reset, restart_required, self.device_manager.get_current_device_model())
        self.ios_apply.result_card.show_result(success, text, is_reset, restart_required, self.device_manager.get_current_device_model())
        if success:
            body = (self.tr("Restart your iPhone to see the changes, then check the result.")
                    if restart_required else
                    self.tr("Check the result on your iPhone. You can keep GoldenNugget open."))
        else:
            body = error_msg
        notify(self.tr('Apply Done!') if success else self.tr('Apply Failed!'), body)
        if self.content_stack.currentWidget() is getattr(self, "connect_placeholder", None):
            self.show_ios_page(6)
        self.ios_home.device_details.update_info()
        self.ios_apply.set_status("")
        # Show completion indicator on the iOS home page
        if success:
            pass
        else:
            # Show error notification if not already shown via alert
            if error_msg and not getattr(worker, "error_alert_sent", False) and "timed out" not in error_msg.lower():
                if "skip_setup27.py" in error_msg:
                    message = QCoreApplication.translate(
                        "Nugget",
                        "Restore finished, but Setup Assistant configuration failed. Check the device connection and restore the retained backup if needed.")
                elif "ConnectionTerminatedError" in error_msg:
                    message = QCoreApplication.translate(
                        "Nugget",
                        "The device disconnected during restore. The apply did not finish successfully.")
                else:
                    message = f"Operation failed: {error_msg}"
                self.alert_message(ApplyAlertMessage(
                    txt=message,
                    title="Error",
                    icon=QtWidgets.QMessageBox.Critical
                ), log_to_console=False)
        self._schedule_device_event_refresh()


    def dismiss_operation_result(self):
        self._operation_result_visible = False
        self.ios_home.result_card.hide()
        self.ios_apply.result_card.hide()

    def prompt_first_launch_backup(self) -> bool:
        dialog = _show_message(
            self,
            title=QCoreApplication.translate("Nugget", "Back up your device"),
            text=QCoreApplication.translate(
                "Nugget",
                "Have you made a backup of your iPhone? Tweaks and daemon changes "
                "are risky — a bad tweak can bootloop the device or force a full "
                "restore, which erases everything. Create a backup in iTunes or "
                "Finder before using GoldenNugget."),
            informative=QCoreApplication.translate(
                "Nugget",
                "Back up your iPhone before tweaking:\n"
                "• Windows: iTunes → your device → Back Up Now\n"
                "• Mac: Finder → your device → Back Up Now\n\n"
                "GoldenNugget's own protected backup also runs automatically when "
                "you apply tweaks, but a full iTunes/Finder backup is the only "
                "complete safety net."),
            icon="warning",
            buttons=(
                (QCoreApplication.translate("Nugget", "Got it, I'm backed up"), False),
                (QCoreApplication.translate("Nugget", "I'll do it later"), False),
            ),
            default_index=0,
            cancel_index=1,
        )
        return dialog.choice == 0


    def toggle_thread_btns(self, disabled: bool):
        self.ios_home.support_panel.show()
        experience = getattr(self, 'liquid', None)
        if experience is not None:
            experience.restore_button.setDisabled(
                disabled or self.apply_in_progress or getattr(self, '_cache_restore_in_progress', False))
            if disabled:
                experience.restore.hide()
                experience.restore_changes_panel.hide()
        self.ios_home.set_operation_busy(self.apply_in_progress or getattr(self, "_cache_restore_in_progress", False))
        if disabled or not self.apply_in_progress:
            self.ios_apply.set_busy(disabled)
        if disabled or not self.refresh_in_progress:
            return

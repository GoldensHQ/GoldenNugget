"""QML-rendered Daemons page.

The page used to build one Qt card (title, description, switch, star, info
button) per daemon. It now feeds a :class:`ControlListModel` into the shared
QML list (``src/gui/qml/control_list.qml``), so only the rows on screen exist.
All behavior (master switch, warnings, safety rules, favorites, dialogs) stays
in Python, exactly as on the Tweaks page.
"""

from __future__ import annotations

from PySide6.QtCore import QCoreApplication, QTimer
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QVBoxLayout,
    QWidget,
)

from src.controllers.favorites import TweakFavorites
from src.gui.ios.components import (
    IOSSearchField,
    IOSSegmentedFilter,
    IOSSettingsAction,
    LiquidCard,
    LiquidSwitch,
)
from src.gui.theme import ColorThemeManager
from src.tweaks.daemon_descriptions import DAEMON_DESCRIPTIONS
from src.tweaks.daemons_tweak import NOTIFICATION_RECOVERY_DAEMONS, Daemon
from src.tweaks.tweak_loader import load_daemons
from src.tweaks.tweaks import TweakID, tweaks

ANALYTICS_DAEMONS = (Daemon.AnalyticsHelper, Daemon.WifiAnalytics, Daemon.UsageTrackingAgent,
                     Daemon.AppleAds, Daemon.SettingsStats, Daemon.AudioAnalytics,
                     Daemon.EcosystemAnalytics, Daemon.CallAnalytics, Daemon.Feedback, Daemon.Metrics)
from src.controllers.hotload import HotLoad

_ROW_SPACING = 12


class QmlDaemonsContent(QWidget):
    """Master switch, search and the QML daemon list."""

    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.window = window

        load_daemons()
        self.daemons_tweak = tweaks[TweakID.Daemons]
        self.screen_time_tweak = tweaks.get(TweakID.ClearScreenTimeAgentPlist)
        self._favorites = TweakFavorites.instance()
        self._confirming = False
        self._hotload_acked = False
        self._rows: list = []
        self._daemon_by_key: dict = {}
        self._guide_counts = (0, 0)

        self._forced_daemons: dict = {}
        settings = getattr(self.window, "settings", None) if self.window is not None else None
        dm = getattr(self.window, "device_manager", None) if self.window is not None else None
        if dm is not None:
            self._forced_daemons = HotLoad(settings).disabled_daemons(
                device_version=dm.get_current_device_version(),
                device_model=dm.get_current_device_model())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        top = QVBoxLayout()
        top.setContentsMargins(16, 16, 16, 8)
        top.setSpacing(10)

        self.search = IOSSearchField(self)
        self.search.setPlaceholderText(self.tr("Search daemons…"))
        self.filter_control = IOSSegmentedFilter([
            (self.tr("All"), "all"), (self.tr("Enabled"), "enabled"),
            (self.tr("Disabled"), "disabled"),
            (self.tr("Favorites"), "favorites")], self)
        self.filter_control.setAccessibleName(self.tr("Daemon filter"))
        self._search_row = QHBoxLayout()
        self._search_row.setContentsMargins(0, 0, 0, 0)
        self._search_row.setSpacing(8)
        self._search_row.addWidget(self.search, 1)
        self._search_row.addWidget(self.filter_control)
        top.addLayout(self._search_row)

        top.addWidget(self._make_master_card())
        self._disabled_hint = QLabel(QCoreApplication.translate(
            "Nugget", "Turn this on to choose which system services (daemons) to "
            "disable: analytics, diagnostics and other background services. "
            "Nothing changes on your device until you apply tweaks."))
        self._disabled_hint.setWordWrap(True)
        self._disabled_hint.setContentsMargins(8, 0, 8, 0)
        self._disabled_hint.setStyleSheet(
            f"color: {ColorThemeManager.instance().colors.text_secondary}; "
            "font-size: 13px; background-color: transparent;")
        top.addWidget(self._disabled_hint)

        self.recover_notifications_button = IOSSettingsAction(
            QCoreApplication.translate("Nugget", "Restore Call Notification Services"))
        self.recover_notifications_button.setToolTip(QCoreApplication.translate(
            "Nugget", "Re-enable Spotlight and services disabled by the previous Recommended set. "
            "Apply changes and reboot your device afterwards. Safety rules still apply."))
        self.recover_notifications_button.clicked.connect(self._restore_notification_services)
        top.addWidget(self.recover_notifications_button)
        layout.addLayout(top)

        from src.gui.ios.control_list_view import ControlListView
        from src.gui.ios.control_model import ControlListModel

        self.model = ControlListModel(self)
        self.view = ControlListView(self.model, self)
        layout.addWidget(self.view, 1)
        self.view.set_guide(
            self.tr("Daemons Information"),
            self.tr("Each card names a background service. Turn it on to disable "
                    "that service when you Apply Changes."),
            self.tr("Save to Favorites"),
            self.tr("Compatibility and cautions"))

        self.search.connect_filter(lambda: self._apply_filter())
        self.filter_control.currentIndexChanged.connect(lambda *_: self._apply_filter())
        self._favorites.changed.connect(self._refresh_favorites)
        ColorThemeManager.instance().theme_changed.connect(self._retheme)

        self.rebuild()

    # ---------- building ----------

    def _make_master_card(self) -> QWidget:
        c = ColorThemeManager.instance().colors
        card = LiquidCard()
        row = QHBoxLayout(card)
        row.setContentsMargins(16, 12, 16, 12)
        row.setSpacing(_ROW_SPACING)
        text = QVBoxLayout()
        text.setSpacing(4)
        self._master_label = QLabel(QCoreApplication.translate(
            "Nugget", "Enable Daemon Modifications"))
        self._master_label.setWordWrap(True)
        self._master_label.setStyleSheet(
            f"color: {c.text_primary}; font-size: 15px; background-color: transparent;")
        text.addWidget(self._master_label)
        self._master_detail = QLabel(self.tr(
            "Each switch below stops a background service when you apply. Turning "
            "this master switch off does not undo changes already on the device."))
        self._master_detail.setWordWrap(True)
        self._master_detail.setStyleSheet(
            f"color: {c.text_secondary}; font-size: 13px; background-color: transparent;")
        text.addWidget(self._master_detail)
        row.addLayout(text, 1)
        self.master_switch = LiquidSwitch(self.daemons_tweak.enabled)
        self.master_switch.toggled.connect(self._on_master_toggled)
        row.addWidget(self.master_switch)
        return card

    def _daemon_entries(self):
        """``(title, daemon, information)`` in display order."""
        entries = [
            (QCoreApplication.translate("Nugget", 'Disable OTA Update Services'), Daemon.OTA, ""),
            (QCoreApplication.translate("Nugget", 'Disable App Usage Reports'), Daemon.UsageTrackingAgent, ""),
            (QCoreApplication.translate("Nugget", 'Disable Game Center'), Daemon.GameCenter, ""),
            (QCoreApplication.translate("Nugget", 'Disable Tips Suggestions'), Daemon.Tips, ""),
            (QCoreApplication.translate("Nugget", 'Disable IPsec VPN Connections'), Daemon.VPN, ""),
            (QCoreApplication.translate("Nugget", 'Disable WAPI Wi-Fi Connections'), Daemon.ChineseLAN, ""),
            (QCoreApplication.translate("Nugget", 'Disable Health Data Service'), Daemon.HealthKit, ""),
            (QCoreApplication.translate("Nugget", 'Disable AirPrint'), Daemon.AirPrint, ""),
            (QCoreApplication.translate("Nugget", 'Disable AssistiveTouch'), Daemon.AssistiveTouch, ""),
            (QCoreApplication.translate("Nugget", 'Disable Cloud Media Service'), Daemon.iCloud, ""),
            (QCoreApplication.translate("Nugget", 'Disable Personal Hotspot'), Daemon.InternetTethering, ""),
            (QCoreApplication.translate("Nugget", 'Disable Wallet Pass Service'), Daemon.PassBook, ""),
            (QCoreApplication.translate("Nugget", 'Disable System Search Updates'), Daemon.Spotlight, ""),
            (QCoreApplication.translate("Nugget", 'Disable Siri and Voice Helpers'), Daemon.VoiceControl, ""),
            (QCoreApplication.translate("Nugget", 'Disable Apple Ad Services'), Daemon.AppleAds, ""),
            (QCoreApplication.translate("Nugget", 'Disable Apple News Updates'), Daemon.News, ""),
            (QCoreApplication.translate("Nugget", 'Disable Family Sharing Updates'), Daemon.FamilySharing, ""),
            (QCoreApplication.translate("Nugget", 'Disable TV Provider Sign-In Helper'), Daemon.VideoSubscriptions, ""),
            (QCoreApplication.translate("Nugget", 'Disable Safari Bookmark Service'), Daemon.WebBookmarks, ""),
            (QCoreApplication.translate("Nugget", 'Disable Wi-Fi Problem Logs'), Daemon.WifiLogging, ""),
            (QCoreApplication.translate("Nugget", 'Disable Maps Background Service'), Daemon.Maps, ""),
            (QCoreApplication.translate("Nugget", 'Disable Online Search Suggestions'), Daemon.SafariSuggestions, ""),
            (QCoreApplication.translate("Nugget", 'Disable Reminders Background Service'), Daemon.Reminders, ""),
            (QCoreApplication.translate("Nugget", 'Disable AirPlay Service'), Daemon.AirPlay, ""),
            (QCoreApplication.translate("Nugget", 'Disable Game Services Helper'), Daemon.GameKitService, ""),
            (QCoreApplication.translate("Nugget", 'Disable Companion Display Helper'), Daemon.Sidecar, ""),
            (QCoreApplication.translate("Nugget", 'Disable Speech-to-Text Helper'), Daemon.SpeechRecognition, ""),
            (QCoreApplication.translate("Nugget", 'Disable Test Locations'), Daemon.MockLocation, ""),
            (QCoreApplication.translate("Nugget", 'Disable Feedback Background Tasks'), Daemon.Feedback, ""),
            (QCoreApplication.translate("Nugget", 'Disable Settings Usage Reports'), Daemon.SettingsStats, ""),
            (QCoreApplication.translate("Nugget", 'Disable Music Recognition'), Daemon.Shazam, ""),
            (QCoreApplication.translate("Nugget", 'Disable Account Reminder Notices'), Daemon.FollowUp, ""),
            (QCoreApplication.translate("Nugget", 'Disable Location Services'), Daemon.Location, ""),
            (QCoreApplication.translate("Nugget", 'Disable System Problem Reports'), Daemon.Diagnostics, ""),
            (QCoreApplication.translate("Nugget", 'Disable Crash Reports and System Logs'), Daemon.CrashReports, ""),
            (QCoreApplication.translate("Nugget", 'Disable Wi-Fi Usage Reports'), Daemon.WifiAnalytics, ""),
            (QCoreApplication.translate("Nugget", 'Disable System Usage Reports'), Daemon.AnalyticsHelper, ""),
            (QCoreApplication.translate("Nugget", 'Disable Audio Problem Reports'), Daemon.AudioAnalytics, ""),
            (QCoreApplication.translate("Nugget", 'Disable Cross-Device Usage Reports'), Daemon.EcosystemAnalytics, ""),
            (QCoreApplication.translate("Nugget", 'Disable Call Quality Reports'), Daemon.CallAnalytics, ""),
            (QCoreApplication.translate("Nugget", 'Disable Activity-Based Suggestions'), Daemon.CoreDuet, ""),
            (QCoreApplication.translate("Nugget", 'Disable Insight Helper'), Daemon.Insight, ""),
            (QCoreApplication.translate("Nugget", 'Disable System Measurement Reports'), Daemon.Metrics, ""),
            (QCoreApplication.translate("Nugget", 'Disable Playback Control Service'), Daemon.MediaExperience, ""),
            (QCoreApplication.translate("Nugget", 'Disable Network Health Reports'), Daemon.Symptomsd, ""),
            (QCoreApplication.translate("Nugget", 'Disable Statistical Problem Reports'), Daemon.StatisticalDiagnostic, ""),
            (QCoreApplication.translate("Nugget", 'Disable Wireless Troubleshooting'), Daemon.WirelessDiagnostics, ""),
            (QCoreApplication.translate("Nugget", 'Disable Background Scheduling Helper'), Daemon.DuetHeuristic, ""),
            (QCoreApplication.translate("Nugget", 'Disable Activity Prediction Helper'), Daemon.DuetExpert, ""),
            (QCoreApplication.translate("Nugget", 'Disable Apple Feature Trials'), Daemon.Triald, ""),
            (QCoreApplication.translate("Nugget", 'Disable Social Account Helper'), Daemon.Sociald, ""),
        ]
        from src.tweaks.additional_daemon_controls import ADDITIONAL_DAEMON_CONTROLS
        from src.tweaks.daemons_tweak import ADDITIONAL_DAEMONS

        for daemon in ADDITIONAL_DAEMONS:
            title, description = ADDITIONAL_DAEMON_CONTROLS[daemon.name]
            entries.append((self.tr(title), daemon, self.tr(description)))
        entries.extend([
            (self.tr('Disable Temperature Monitoring'), Daemon.thermalmonitord,
             self.tr('Disrupts temperature monitoring; can cause instability.')),
            (self.tr('Disable ATWAKEUP Helper'), Daemon.ATWAKEUP,
             self.tr('Reported to cause repeated interface restarts with AirPods when disabled.')),
        ])
        return entries

    def _build_rows(self) -> list:
        from src.gui.ios.control_model import CONTROL, HEADER, ControlRow
        from src.gui.ios.daemon_categories import (
            ACCOUNTS_CATEGORY,
            CATEGORY_ORDER,
            DAEMON_CATEGORIES,
            REPORTS_CATEGORY,
            RISKY_DAEMON_NAMES,
        )
        from src.gui.ios.feature_news import control_title
        from src.controllers.feature_news import FeatureNews

        favorites = self._favorites.names()
        hidden = self.daemons_tweak.never_enable
        risky_daemons = {Daemon.thermalmonitord, Daemon.ATWAKEUP}
        grouped: dict[str, list[tuple[str, object]]] = {title: [] for title in CATEGORY_ORDER}
        self._daemon_by_key = {}

        for title, daemon, information in self._daemon_entries():
            if any(key in hidden for key in daemon.value):
                continue
            title = control_title(title)
            information = information or self.tr(DAEMON_DESCRIPTIONS.get(daemon.name, ""))
            if daemon in risky_daemons or daemon.name in RISKY_DAEMON_NAMES:
                category = "Risky tweaks"
            elif daemon in ANALYTICS_DAEMONS:
                category = REPORTS_CATEGORY
            else:
                category = DAEMON_CATEGORIES.get(daemon.name, "System Services")
            if category not in grouped:
                continue
            key = "daemon:" + daemon.name
            dangerous = any(value in hidden for value in daemon.value)
            forced = daemon.name in self._forced_daemons
            note = ""
            if dangerous:
                note = QCoreApplication.translate("Nugget", "blocked (boot-loop protection)")
            elif forced:
                note = QCoreApplication.translate("Nugget", "safety rules")
            value = bool(self.daemons_tweak.value.get(daemon.value[0], False)) if self.daemons_tweak.value else False
            if dangerous:
                value = False
            if forced:
                value = True
            try:
                is_new = bool(FeatureNews.instance().remaining(key))
            except Exception:
                is_new = False
            row = ControlRow(
                CONTROL, category=category, title=title, subtitle=information,
                checked=value,
                enabled=bool(self.daemons_tweak.enabled) and not dangerous and not forced,
                favorite=key in favorites, new=is_new,
                show_favorite=True, show_info=True, show_toggle=True,
                note=note, note_error=bool(note), key=key,
                search=" ".join((category, title, information, daemon.name,
                                 *daemon.value)).casefold(),
                payload={"kind": "daemon", "daemon": daemon, "info": information},
            )
            self._daemon_by_key[key] = daemon
            grouped[category].append((title.removeprefix(self.tr("Disable ")).casefold(), row))

        values = self.daemons_tweak.value or {}
        analytics_count = sum(all(values.get(key) is True for key in daemon.value)
                              for daemon in ANALYTICS_DAEMONS)
        analytics_row = ControlRow(
            CONTROL, category=REPORTS_CATEGORY,
            title=self.tr("Disable All Analytics"),
            subtitle=self.tr(
                "{0} of {1} controls selected. Turn on to disable all; turn off to "
                "re-enable all after Apply.").format(analytics_count, len(ANALYTICS_DAEMONS)),
            checked=analytics_count == len(ANALYTICS_DAEMONS),
            enabled=bool(self.daemons_tweak.enabled),
            show_toggle=True, key="analytics-all",
            search=" ".join((REPORTS_CATEGORY, self.tr("Disable All Analytics"),
                             "analytics")).casefold(),
            payload={"kind": "analytics"},
        )
        grouped[REPORTS_CATEGORY].insert(0, ("\x00", analytics_row))

        if self.screen_time_tweak is not None:
            key = "screen-time"
            row = ControlRow(
                CONTROL, category=ACCOUNTS_CATEGORY,
                title=QCoreApplication.translate("Nugget", "Clear Saved Screen Time Settings"),
                subtitle=self.tr("Clears one saved Screen Time settings file. Does not "
                                 "reliably remove app or website restrictions."),
                checked=bool(self.screen_time_tweak.enabled),
                enabled=bool(self.daemons_tweak.enabled),
                show_toggle=True, key=key,
                search=" ".join((ACCOUNTS_CATEGORY, "Screen Time ScreenTimeAgent clear plist")).casefold(),
                payload={"kind": "screen-time"},
            )
            grouped[ACCOUNTS_CATEGORY].append(("clear screentime", row))

        rows: list = []
        for category in CATEGORY_ORDER:
            entries = sorted(grouped.get(category, []), key=lambda item: item[0])
            if not entries:
                continue
            rows.append(ControlRow(HEADER, category=category,
                                   title=self.tr(category), subtitle=""))
            rows.extend(row for _, row in entries)
        self._rows = rows
        return rows

    def rebuild(self) -> None:
        self.model.set_rows(self._build_rows())
        self._refresh_counts()
        self._sync_analytics_row()
        self.model.refresh_all()
        self._apply_filter()

    # ---------- state ----------

    def _refresh_counts(self) -> None:
        total = enabled = 0
        for row in self._rows:
            if row.kind != 1 or row.payload is None:
                continue
            if row.payload.get("kind") != "daemon":
                continue
            total += 1
            if row.checked:
                enabled += 1
        self._guide_counts = (enabled, total)
        self.view.set_guide_counts(enabled, total)

    def _sync_analytics_row(self) -> None:
        row = self.model.row_for_key("analytics-all")
        if row is None:
            return
        values = self.daemons_tweak.value or {}
        count = sum(all(values.get(key) is True for key in daemon.value)
                    for daemon in ANALYTICS_DAEMONS)
        row.checked = count == len(ANALYTICS_DAEMONS)
        row.subtitle = self.tr(
            "{0} of {1} controls selected. Turn on to disable all; turn off to "
            "re-enable all after Apply.").format(count, len(ANALYTICS_DAEMONS))
        self._analytics_count = count

    def _guide_counts_refresh(self) -> None:
        self._refresh_counts()
        self._sync_analytics_row()
        self.model.refresh_all()

    def refresh_from_tweaks(self) -> None:
        """Resync every row with the current tweak state."""
        values = self.daemons_tweak.value or {}
        for row in self._rows:
            payload = row.payload
            if row.kind != 1 or not payload:
                continue
            kind = payload.get("kind")
            if kind == "daemon":
                daemon = payload["daemon"]
                row.checked = bool(values.get(daemon.value[0], False))
                if any(key in self.daemons_tweak.never_enable for key in daemon.value):
                    row.checked = False
                if daemon.name in self._forced_daemons:
                    row.checked = True
            elif kind == "screen-time" and self.screen_time_tweak is not None:
                row.checked = bool(self.screen_time_tweak.enabled)
        self.master_switch.blockSignals(True)
        self.master_switch.setChecked(self.daemons_tweak.enabled)
        self.master_switch.blockSignals(False)
        self._sync_enabled_rows()
        self._guide_counts_refresh()
        self._apply_filter()

    def _sync_enabled_rows(self) -> None:
        master = bool(self.daemons_tweak.enabled)
        for row in self._rows:
            if row.kind != 1 or not row.payload:
                continue
            payload = row.payload
            if payload.get("kind") == "daemon":
                daemon = payload["daemon"]
                dangerous = any(key in self.daemons_tweak.never_enable
                                for key in daemon.value)
                row.enabled = master and not dangerous and daemon.name not in self._forced_daemons
            else:
                row.enabled = master
        self._disabled_hint.setVisible(not master)
        self.model.refresh_all()

    def _refresh_favorites(self) -> None:
        names = self._favorites.names()
        for row in self._rows:
            if row.kind == 1:
                row.favorite = row.key in names
        self.model.refresh_all()
        self._apply_filter()

    def _apply_filter(self):
        mode = self.filter_control.currentData()
        for row in self._rows:
            if row.payload and row.payload.get("kind") == "screen-time":
                row.available = mode == "all"
        self.model.set_filter(self.search.text(), mode)
        narrowed = bool(self.search.text().strip()) or mode != "all"
        if narrowed and not self.model.rows():
            self.view.set_empty_hint(self.tr("No matches found."))
        else:
            self.view.set_empty_hint("")
        row = self.model.row_for_key("analytics-all")
        if row is not None:
            self.model.refresh_row(row)

    # ---------- actions ----------

    def on_row_toggled(self, row, checked: bool) -> None:
        payload = row.payload or {}
        kind = payload.get("kind")
        if kind == "daemon":
            self._on_daemon_toggled(payload["daemon"], checked)
        elif kind == "screen-time":
            self._on_screen_time_toggled(checked)
        elif kind == "analytics":
            self._toggle_all_analytics(checked)
        row.checked = bool(row.checked)
        self.model.refresh_row(row)

    def on_row_favorite(self, row) -> None:
        self._favorites.set_favorite(row.key, not row.favorite)

    def on_row_info(self, row) -> None:
        payload = row.payload or {}
        if payload.get("kind") != "daemon":
            return
        self._show_daemon_info(row.title, payload.get("info", ""), payload["daemon"])

    def on_row_edit(self, row) -> None:
        return None

    def _on_master_toggled(self, checked: bool) -> None:
        if checked and not self._confirm_daemon_enable():
            self.master_switch.blockSignals(True)
            self.master_switch.setChecked(False)
            self.master_switch.blockSignals(False)
            return
        self.daemons_tweak.set_enabled(checked)
        self._sync_enabled_rows()
        self._refresh_counts()
        pages = getattr(self.window, "ios_pages", None)
        if pages is not None:
            QTimer.singleShot(0, lambda: self.window._update_shared_nav(
                pages.currentIndex()))

    def _on_daemon_toggled(self, daemon: Daemon, checked: bool) -> None:
        row = self.model.row_for_key("daemon:" + daemon.name)
        if not self.daemons_tweak.enabled:
            if row is not None:
                row.checked = bool(self.daemons_tweak.value.get(daemon.value[0], False))
                self.model.refresh_row(row)
            return
        forced_name = getattr(daemon, "name", "")
        if not checked and forced_name in self._forced_daemons:
            reason = self._forced_daemons.get(forced_name)
            QMessageBox.warning(
                self,
                QCoreApplication.translate("Nugget", "Daemon Locked by Safety Rules"),
                QCoreApplication.translate(
                    "Nugget",
                    "GoldenNugget safety rules force-disable this daemon on your "
                    "setup, so it cannot be re-enabled.\n\n{0}").format(reason or ""))
            if row is not None:
                row.checked = True
                self.model.refresh_row(row)
            return
        if checked and not self._confirm_daemon_enable():
            if row is not None:
                row.checked = False
                self.model.refresh_row(row)
            return
        self.daemons_tweak.set_multiple_values(daemon.value, value=checked)
        if row is not None:
            row.checked = bool(checked)
            self.model.refresh_row(row)
        if checked:
            self.master_switch.setChecked(True)
            if daemon is Daemon.Location:
                self._warn_location_daemon()
        self._guide_counts_refresh()
        self._apply_filter()

    def _on_screen_time_toggled(self, checked: bool) -> None:
        row = self.model.row_for_key("screen-time")
        if self.screen_time_tweak is None:
            return
        if not self.daemons_tweak.enabled:
            if row is not None:
                row.checked = bool(self.screen_time_tweak.enabled)
                self.model.refresh_row(row)
            return
        if checked and not self._confirm_daemon_enable():
            if row is not None:
                row.checked = False
                self.model.refresh_row(row)
            return
        self.screen_time_tweak.set_enabled(checked)

    def _toggle_all_analytics(self, checked: bool) -> None:
        if not self.daemons_tweak.enabled or (checked and not self._confirm_daemon_enable()):
            self._guide_counts_refresh()
            return
        for daemon in ANALYTICS_DAEMONS:
            if not checked and daemon.name in self._forced_daemons:
                continue
            self.daemons_tweak.set_multiple_values(daemon.value, value=checked)
            row = self.model.row_for_key("daemon:" + daemon.name)
            if row is not None:
                row.checked = bool(checked)
        self._guide_counts_refresh()
        self._apply_filter()

    def _restore_notification_services(self) -> None:
        if not self.daemons_tweak.enabled:
            self.master_switch.setChecked(True)
            if not self.daemons_tweak.enabled:
                return
        for daemon in NOTIFICATION_RECOVERY_DAEMONS:
            if daemon.name in self._forced_daemons:
                continue
            self.daemons_tweak.set_multiple_values(daemon.value, value=False)
        self.refresh_from_tweaks()
        QMessageBox.information(
            self, QCoreApplication.translate("Nugget", "Call Notification Services"),
            QCoreApplication.translate(
                "Nugget", "Service settings are ready. Apply changes and reboot your device "
                "to re-enable them. Services locked by safety rules remain disabled."))

    def _show_daemon_info(self, title, information, daemon) -> None:
        from src.gui.dialogs.confirmation import ConfirmationDialog

        message = self.tr("Intended effect") + "\n" + information
        message += "\n\n" + self.tr(
            "The exact effects depend on your system version. Some older service names may be ignored. "
            "A service name alone does not confirm that stopping it is safe.")
        message += "\n\n" + self.tr(
            "Turn the service switch off and apply again to allow it to run. "
            "The master switch only controls whether changes are included.")
        dialog = ConfirmationDialog(self, title, message, self.tr("Close"),
                                    subject="\n".join(daemon.value))
        dialog.cancel_btn.hide()
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    def _confirm_daemon_enable(self) -> bool:
        """Show the bootloop + backup warnings once per install."""
        if self._confirming:
            return True
        settings = getattr(self.window, "settings", None) if self.window is not None else None
        if not self._hotload_acked:
            dm = getattr(self.window, "device_manager", None)
            version = dm.get_current_device_version() if dm is not None else None
            model = dm.get_current_device_model() if dm is not None else None
            rule = HotLoad(settings).rule_for(
                "Daemons", device_version=version, device_model=model)
            if rule is not None:
                from src.gui.dialogs.hotload_warning import confirm_flagged
                if not confirm_flagged(rule, self):
                    return False
            self._hotload_acked = True
        if settings is not None and settings.value("daemon_bootloop_warned", False, type=bool):
            return True
        self._confirming = True
        try:
            if not self._show_confirm_dialog(
                "Stopping system services can leave your device stuck restarting or unable to start. "
                "Recovery may require restoring the device."
            ):
                return False
            if not self._show_confirm_dialog(
                "Make a full device backup before applying these changes."
            ):
                return False
            if settings is not None:
                settings.setValue("daemon_bootloop_warned", True)
                settings.sync()
            return True
        finally:
            self._confirming = False

    def _show_confirm_dialog(self, text: str) -> bool:
        import PySide6.QtWidgets as QW
        box = QW.QMessageBox(self)
        box.setIcon(QW.QMessageBox.Icon.Warning)
        box.setWindowTitle(QCoreApplication.translate("Nugget", "Before you continue"))
        box.setText(text)
        continue_btn = box.addButton(
            QCoreApplication.translate("Nugget", "Continue Anyway"),
            QW.QMessageBox.ButtonRole.AcceptRole)
        box.addButton(
            QCoreApplication.translate("Nugget", "Stop"),
            QW.QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(continue_btn)
        box.exec()
        return box.clickedButton() is continue_btn

    def _warn_location_daemon(self) -> None:
        """Location Services daemon keeps PosterBoard alive on iPhone 14."""
        dm = getattr(self.window, "device_manager", None)
        model = dm.get_current_device_model() if dm is not None else ""
        if not model.startswith("iPhone14,"):
            return
        QMessageBox.warning(
            self,
            QCoreApplication.translate("Nugget", "Wallpaper Risk on iPhone 14"),
            QCoreApplication.translate(
                "Nugget",
                "Disabling Location Services has been reported to break wallpapers "
                "(PosterBoard) on iPhone 14. If your wallpaper disappears after "
                "applying, re-enable this daemon and apply again."))

    # ---------- header / theme ----------

    def nav_categories(self) -> list:
        categories = []
        for row in self._rows:
            if row.kind == 0:
                categories.append((row.title, lambda name=row.category:
                                   self.jump_to_category(name)))
        return categories

    def jump_to_category(self, category: str) -> None:
        for index, row in enumerate(self.model.rows()):
            if row.kind == 0 and row.category == category:
                self.view.jump_to_row(index)
                return

    def _retheme(self) -> None:
        c = ColorThemeManager.instance().colors
        self._master_label.setStyleSheet(
            f"color: {c.text_primary}; font-size: 15px; background-color: transparent;")
        self._master_detail.setStyleSheet(
            f"color: {c.text_secondary}; font-size: 13px; background-color: transparent;")
        self._disabled_hint.setStyleSheet(
            f"color: {c.text_secondary}; font-size: 13px; background-color: transparent;")
        self.view.apply_theme()
        self.filter_control._retheme()

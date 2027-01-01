"""QML-rendered Daemons page.

The page used to build one Qt card (title, description, switch, star, info
button) per daemon. It now feeds a :class:`ControlListModel` into the shared
QML list (``src/gui/qml/control_list.qml``), and its search row, filter and
master card live in the same QML view (``src/gui/qml/daemons_page.qml``).
All behavior (master switch, warnings, safety rules, favorites, dialogs) stays
in Python, exactly as on the Tweaks page.
"""


from PySide6.QtCore import Property, QCoreApplication, QObject, QTimer, Signal, Slot
from PySide6.QtQuick import QQuickItem

from src.controllers.favorites import TweakFavorites
from src.controllers.hotload import HotLoad
from src.gui.ios.control_model import ControlIconProvider, ControlListModel
from src.gui.ios.nav_scroll import NavScrollSync
from src.gui.liquid.controls import PAGE_BOTTOM_INSET
from src.gui.qml_support import QmlPage, theme_palette
from src.gui.theme import ColorThemeManager
from src.tweaks.daemon_descriptions import DAEMON_DESCRIPTIONS
from src.tweaks.daemons_tweak import (
    ADDITIONAL_DAEMON_CONTROLS,
    ADDITIONAL_DAEMONS,
    Daemon,
)
from src.tweaks.tweak_loader import load_daemons
from src.tweaks.tweaks import TweakID, tweaks

ANALYTICS_DAEMONS = (Daemon.AnalyticsHelper, Daemon.WifiAnalytics, Daemon.UsageTrackingAgent,
                     Daemon.AppleAds, Daemon.SettingsStats, Daemon.AudioAnalytics,
                     Daemon.EcosystemAnalytics, Daemon.CallAnalytics, Daemon.Feedback, Daemon.Metrics)


def _tr(text: str) -> str:
    return QCoreApplication.translate("Nugget", text)


def _palette() -> dict:
    """Theme slots for the page chrome plus the shared list."""
    palette = theme_palette()
    palette["badge"] = "#c62828"
    return palette


class _DaemonsController(QObject):
    """QML-facing adapter for the search row, filter and master switch."""

    changed = Signal()

    def __init__(self, content: "QmlDaemonsContent"):
        super().__init__()
        self._content = content

    @Property(bool, notify=changed)
    def masterEnabled(self) -> bool:
        return bool(self._content.daemons_tweak.enabled)

    @Property(str, notify=changed)
    def masterTitle(self) -> str:
        return _tr("Enable Daemon Modifications")

    @Property(str, notify=changed)
    def masterDetail(self) -> str:
        return self._content.tr(
            "Each switch below stops a background service when you apply. Turning "
            "this master switch off does not undo changes already on the device.")

    @Property(str, notify=changed)
    def hintText(self) -> str:
        return _tr(
            "Turn this on to choose which system services (daemons) to disable: "
            "analytics, diagnostics and other background services. Nothing changes "
            "on your device until you apply tweaks.")

    @Property(bool, notify=changed)
    def hintVisible(self) -> bool:
        return not self._content.daemons_tweak.enabled

    @Property(str, notify=changed)
    def searchPlaceholder(self) -> str:
        return self._content.tr("Search daemons…")

    @Property("QVariantList", notify=changed)
    def filterOptions(self) -> list:
        return self._content._filter_options()

    @Property(str, notify=changed)
    def filterMode(self) -> str:
        return self._content._filter_mode

    @Slot(str)
    def setSearch(self, text: str) -> None:
        self._content._set_search(text)

    @Slot(str)
    def setFilter(self, mode: str) -> None:
        self._content._set_filter(mode)

    @Slot(bool)
    def setMasterEnabled(self, checked: bool) -> None:
        self._content._on_master_toggled(bool(checked))

    @Slot(int)
    def setTopRow(self, row: int) -> None:
        self._content._set_nav_top_row(row)


class QmlDaemonsContent(NavScrollSync, QmlPage):
    """Master switch, search, filter and the QML daemon list."""

    def __init__(self, window, parent=None):
        self.window = window
        self._reset_nav_scroll()

        load_daemons()
        self.daemons_tweak = tweaks[TweakID.Daemons]
        self.screen_time_tweak = tweaks.get(TweakID.ClearScreenTimeAgentPlist)
        self._favorites = TweakFavorites.instance()
        self._confirming = False
        self._hotload_acked = False
        self._rows: list = []
        self._daemon_by_key: dict = {}
        self._guide_counts = (0, 0)
        self._search_text = ""
        self._filter_mode = "all"
        self._icon_version = 0
        # Read by the main window's navigation to decide whether to retheme.
        self._applied_theme_revision = ColorThemeManager.instance().revision

        self._forced_daemons: dict = {}
        settings = getattr(self.window, "settings", None) if self.window is not None else None
        dm = getattr(self.window, "device_manager", None) if self.window is not None else None
        if dm is not None:
            self._forced_daemons = HotLoad(settings).disabled_daemons(
                device_version=dm.get_current_device_version(),
                device_model=dm.get_current_device_model())

        self.model = ControlListModel(self)
        self._controller = _DaemonsController(self)

        super().__init__(
            window.ios_pages.qml_engine(),
            "daemons_page.qml",
            {
                "daemonsController": self._controller,
                "rowReceiver": self._controller,
                "controlModel": self.model,
                "iconVersion": self._icon_version,
                "emptyHint": "",
                "guideTitle": _tr("Daemons Information"),
                "guideDescription": _tr(
                    "Each card names a background service. Turn it on to disable "
                    "that service when you Apply Changes."),
                "guideFavorite": _tr("Save to Favorites"),
                "guideCautions": _tr("Compatibility and cautions"),
                "guideEnabled": "",
                "guideDisabled": "",
                "bottomInset": PAGE_BOTTOM_INSET,
                "themePalette": _palette(),
            },
            parent,
            image_providers={"tweakicon": ControlIconProvider()},
        )

        self._favorites.changed.connect(self._refresh_favorites)
        ColorThemeManager.instance().theme_changed.connect(self._retheme)

        self.rebuild()
        self._sync_whole_card_toggle()

    # ---------- lifecycle ----------

    def prepare_content(self, *, finish=True):
        """The view is the page; keep the lazy-build API the main window calls."""
        return self

    def on_shown(self):
        super().on_shown()
        # The page outlives device changes, so resync every time it is shown.
        self.refresh_from_tweaks()

    def _sync_whole_card_toggle(self):
        enabled = False
        try:
            enabled = bool(
                self.window.settings.value("tweak_click_anywhere", False, type=bool))
        except Exception:
            enabled = False
        self.set_whole_card_toggle(enabled)

    def set_whole_card_toggle(self, enabled: bool) -> None:
        self.model._set_whole_card_toggle(bool(enabled))

    # ---------- building ----------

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
        from src.controllers.feature_news import FeatureNews
        from src.gui.ios.control_model import CONTROL, HEADER, ControlRow
        from src.gui.ios.feature_news import control_title
        from src.tweaks.daemons_tweak import (
            ACCOUNTS_CATEGORY,
            CATEGORY_ORDER,
            DAEMON_CATEGORIES,
            REPORTS_CATEGORY,
            RISKY_DAEMON_NAMES,
        )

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
        self._reset_nav_scroll()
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
        self.set_property("guideEnabled", str(self.tr("Enabled: {0}")).format(enabled))
        self.set_property("guideDisabled", str(self.tr("Disabled: {0}")).format(total - enabled))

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
        self._controller.changed.emit()
        self.model.refresh_all()

    def _refresh_favorites(self) -> None:
        names = self._favorites.names()
        for row in self._rows:
            if row.kind == 1:
                row.favorite = row.key in names
        self.model.refresh_all()
        self._apply_filter()

    # ---------- search / filter ----------

    def _filter_options(self) -> list:
        return [
            {"label": self.tr("All"), "value": "all"},
            {"label": self.tr("Enabled"), "value": "enabled"},
            {"label": self.tr("Disabled"), "value": "disabled"},
            {"label": self.tr("Favorites"), "value": "favorites"},
        ]

    def _set_search(self, text: str) -> None:
        text = text or ""
        if text == self._search_text:
            return
        self._search_text = text
        self._apply_filter()

    def _set_filter(self, mode: str) -> None:
        mode = mode or "all"
        if mode == self._filter_mode:
            return
        self._filter_mode = mode
        self._controller.changed.emit()
        self._apply_filter()

    def _apply_filter(self, *_args, preserve_scroll=False):
        saved = self.save_scroll() if preserve_scroll else None
        mode = self._filter_mode
        for row in self._rows:
            if row.payload and row.payload.get("kind") == "screen-time":
                row.available = mode == "all"
        self.model.set_filter(self._search_text, mode)
        narrowed = bool(self._search_text.strip()) or mode != "all"
        if narrowed and not self.model.rows():
            self.set_empty_hint(self.tr("No matches found."))
        else:
            self.set_empty_hint("")
        row = self.model.row_for_key("analytics-all")
        if row is not None:
            self.model.refresh_row(row)
        if preserve_scroll and saved is not None:
            self.restore_scroll(saved)

    # ---------- shared list plumbing ----------

    def _loaded_root(self):
        # Never read ``loader.property("item")``: PySide hands back the
        # QQuickItem as a Python-owned wrapper, so the loaded list gets
        # deleted as soon as the temporary wrapper is collected. The Loader
        # owns its item, so childItems() returns it without ownership.
        try:
            root = self._live_item()
            if root is None:
                return None
            loader = root.findChild(QQuickItem, "controlLoader")
            if loader is None:
                return None
            items = loader.childItems()
        except RuntimeError:
            return None
        return items[0] if items else None

    def _list_view(self):
        root = self._loaded_root()
        if root is None:
            return None
        try:
            return root.findChild(QQuickItem, "controlList")
        except RuntimeError:
            return None

    def save_scroll(self) -> float:
        lst = self._list_view()
        if lst is None:
            return 0.0
        try:
            return float(lst.property("contentY"))
        except (TypeError, ValueError, RuntimeError):
            return 0.0

    def restore_scroll(self, y: float) -> None:
        if self._list_view() is None:
            return
        saved = float(y)

        def _do():
            target = self._list_view()
            if target is None:
                return
            try:
                max_y = max(0.0, float(target.property("contentHeight"))
                            - float(target.property("height")))
            except (TypeError, ValueError):
                max_y = 0.0
            target.setProperty("contentY", max(0.0, min(saved, max_y)))

        QTimer.singleShot(0, _do)

    def jump_to_row(self, row: int) -> None:
        root = self._loaded_root()
        if root is not None:
            root.setProperty("jumpTarget", int(row))

    def set_empty_hint(self, text: str) -> None:
        self.set_property("emptyHint", text)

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
            self._controller.changed.emit()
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
            self._alert(
                _tr("Daemon Locked by Safety Rules"),
                _tr("GoldenNugget safety rules force-disable this daemon on your "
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
            if not self.daemons_tweak.enabled:
                self.daemons_tweak.set_enabled(True)
                self._sync_enabled_rows()
            if daemon is Daemon.Location:
                self._warn_location_daemon()
        self._guide_counts_refresh()
        if self._filter_mode != "all" or self._search_text.strip():
            self._apply_filter(preserve_scroll=True)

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
        if self._filter_mode != "all" or self._search_text.strip():
            self._apply_filter(preserve_scroll=True)

    def _show_daemon_info(self, title, information, daemon) -> None:
        from src.gui.dialogs.confirmation import ConfirmationDialog

        message = self.tr("Intended effect") + "\n" + information
        message += "\n\n" + self.tr(
            "The exact effects depend on your system version. Some older service names may be ignored. "
            "A service name alone does not confirm that stopping it is safe.")
        message += "\n\n" + self.tr(
            "Turn the service switch off and apply again to allow it to run. "
            "The master switch only controls whether changes are included.")
        dialog = ConfirmationDialog(self.window, title, message, self.tr("Close"),
                                    subject="\n".join(daemon.value))
        dialog.cancel_btn.hide()
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    def _alert(self, title: str, message: str) -> None:
        from src.gui.dialogs.confirmation import ConfirmationDialog

        dialog = ConfirmationDialog(self.window, title, message, _tr("OK"))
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
                if not confirm_flagged(rule, self.window):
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
        from src.gui.dialogs.confirmation import ConfirmationDialog

        dialog = ConfirmationDialog(
            self.window, _tr("Before you continue"), _tr(text), _tr("Continue Anyway"))
        dialog.cancel_btn.setText(_tr("Stop"))
        try:
            return dialog.exec() == 1
        finally:
            dialog.deleteLater()

    def _warn_location_daemon(self) -> None:
        """Location Services daemon keeps PosterBoard alive on iPhone 14."""
        dm = getattr(self.window, "device_manager", None)
        model = dm.get_current_device_model() if dm is not None else ""
        if not model.startswith("iPhone14,"):
            return
        self._alert(
            _tr("Wallpaper Risk on iPhone 14"),
            _tr("Disabling Location Services has been reported to break wallpapers "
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

    def _nav_index_for_row(self, row_index: int) -> int:
        rows = self.model.rows()
        if not (0 <= row_index < len(rows)):
            return -1
        category = None
        for index in range(row_index, -1, -1):
            row = rows[index]
            if row.kind == 0:
                category = row.category
                break
        if category is None:
            return -1
        keys = [row.category for row in self._rows if row.kind == 0]
        try:
            return keys.index(category)
        except ValueError:
            return -1

    def jump_to_category(self, category: str) -> None:
        for index, row in enumerate(self.model.rows()):
            if row.kind == 0 and row.category == category:
                self.jump_to_row(index)
                return

    def _palette(self) -> dict:
        return _palette()

    def _retheme(self) -> None:
        self.apply_theme()
        self._icon_version += 1
        self.set_property("iconVersion", self._icon_version)

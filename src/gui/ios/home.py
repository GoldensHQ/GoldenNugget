"""Home page.

The feature tiles and the compact catalog / mobile / supervision rows are
drawn by ``src/gui/qml/home_cards.qml`` through :class:`HomeCardsView`; the
page keeps its QtWidgets host for the device tabs, the apply controls and the
already QML-hosted cards (device preview, details, progress, support).
"""

import time

from PySide6.QtCore import (
    Property,
    QCoreApplication,
    QEvent,
    QObject,
    QSize,
    Qt,
    QThread,
    QTimer,
    Signal,
    Slot,
)
from PySide6.QtQuick import QQuickItem
from PySide6.QtWidgets import QApplication

from awesomeui.liquid.controls import PAGE_BOTTOM_INSET
from src.devicemanagement.constants import normalize_udid
from src.devicemanagement.device_capabilities import device_os_name
from src.devicemanagement.passcode_support import current_passcode_theme_reason
from src.devicemanagement.storage_info import format_device_capacity
from src.gui.ios.feature_icons import FEATURE_ICONS
from src.gui.qml_support import QmlPage
from src.gui.theme import ColorThemeManager


class _StorageThread(QThread):
    result = Signal(object, object, object)
    capacity_ready = Signal(object)

    def __init__(self, udid, parent=None):
        super().__init__(parent)
        self.udid = udid

    def run(self):
        from src.utils.thread_affinity import pin_backend_thread
        pin_backend_thread()
        import asyncio
        asyncio.run(self._query())

    async def _query(self):
        import asyncio
        import logging

        from simpleidevice.services.afc import AfcService
        from simpleidevice.services.diagnostics import DiagnosticsService
        from src.devicemanagement.session import lockdown_session

        async def storage():
            try:
                async with lockdown_session(self.udid, autopair=False, connection_type="USB") as lockdown:
                    try:
                        disk = await lockdown.get_value(domain="com.apple.disk_usage")
                        capacity = self._first_number(disk, "TotalDiskCapacity")
                        if capacity and capacity > 1_000_000_000:
                            self.capacity_ready.emit(capacity)
                    except Exception:
                        logging.getLogger('GoldenNugget.device_preview').debug('Hardware capacity unavailable', exc_info=True)
                    async with AfcService(lockdown) as afc:
                        info = await afc.get_device_info()
                    total = self._first_number(info, "FSTotalBytes", "TotalBytes")
                    free = self._first_number(info, "FSFreeBytes", "FreeBytes")
                    self.result.emit(total, free, None)
            except Exception:
                logging.getLogger('GoldenNugget.device_preview').debug('Storage query unavailable for %s', self.udid, exc_info=True)

        async def battery():
            try:
                async with lockdown_session(self.udid, autopair=False, connection_type="USB") as lockdown:
                    async with DiagnosticsService(lockdown) as diagnostics:
                        report = await diagnostics.get_battery()
                    if not isinstance(report, dict):
                        return
                    percent = self._first_number(report, "CurrentCapacity", "BatteryCurrentCapacity")
                    if percent is None:
                        return
                    charging = report.get("IsCharging", False)
                    if isinstance(charging, str):
                        charging = charging.casefold() in ("1", "true", "yes")
                    self.result.emit(None, None, {
                        "percent": percent, "charging": bool(charging),
                        "low_power": report.get("LowPowerModeEnabled") if isinstance(report.get("LowPowerModeEnabled"), bool) else None})
            except Exception:
                logging.getLogger('GoldenNugget.device_preview').debug('Battery query unavailable for %s', self.udid, exc_info=True)

        await asyncio.gather(asyncio.wait_for(storage(), 4), asyncio.wait_for(battery(), 4), return_exceptions=True)

    @staticmethod
    def _first_number(values, *keys):
        if not isinstance(values, dict):
            return None
        for key in keys:
            value = values.get(key)
            try:
                if value is not None:
                    return int(value)
            except (TypeError, ValueError):
                continue
        return None


def _tr(text):
    return QCoreApplication.translate("Nugget", text)


class HomeCardsController(QObject):
    """State and actions behind ``home_cards.qml``.

    The home page used to build every tile as a widget; the QML view now draws
    them and this controller owns what used to be widget state (visibility
    from HotLoad / passcode support / status-bar toggles, the catalog badge
    caption) plus the tap actions.
    """

    changed = Signal()
    glassChanged = Signal()

    # key, title, caption, page index, icon render size, horizontal offset
    _TILE_SPECS = (
        ("posterboard", "PosterBoard", "Animated wallpapers & video", 2, 126, 0),
        ("tweaks", "Tweaks", "Customize system settings", 1, 126, -14),
        ("daemons", "Daemons", "Disable system daemons", 3, 126, 0),
        ("statusbar", "Status Bar", "Customize the status bar", 5, 138, 0),
        ("icon_themes", "Icon Themes", "Themed app icons & labels", 10, 120, 9),
        ("passcode", "Passcode Theme", "Custom keypad theme (.passthm)", 11, 126, 0),
        ("supervision", "Supervision", "MDM Tweaks for personal device", 15, 104, 0),
    )

    def __init__(self, page, parent=None):
        super().__init__(parent)
        self._page = page
        self._tiles = {}
        for key, title, caption, index, size, offset in self._TILE_SPECS:
            self._tiles[key] = {
                "key": key,
                "title": _tr(title),
                "caption": _tr(caption),
                "icon": FEATURE_ICONS.get(title, ":/icon/compass.svg"),
                "iconSize": size,
                "offset": offset,
                "page": index,
                "visible": key != "supervision",
                "enabled": True,
                "description": "",
            }
        self._rows = {
            "catalog": {
                "key": "catalog",
                "title": _tr("Community Catalog"),
                "caption": _tr("Presets & templates from the community"),
                "icon": FEATURE_ICONS["Community Catalog"],
                "chevronLeft": False,
                "visible": True,
                "enabled": True,
                "minHeight": 0,
            },
            "mobile": {
                "key": "mobile",
                "title": _tr("Mobile"),
                "caption": _tr("Companion app for your iPhone"),
                "icon": FEATURE_ICONS["Mobile"],
                "chevronLeft": True,
                "visible": True,
                "enabled": True,
                "minHeight": 0,
            },
            "supervision": {
                "key": "supervision",
                "title": _tr("Supervision"),
                "caption": _tr("MDM Tweaks for personal device"),
                "icon": FEATURE_ICONS["Supervision"],
                "chevronLeft": False,
                "visible": True,
                "enabled": True,
                "minHeight": 0,
            },
        }

    # ---------- model properties ----------

    @Property("QVariantList", notify=changed)
    def tiles(self):
        return [dict(tile) for tile in self._tiles.values()]

    @Property("QVariantList", notify=changed)
    def visibleTiles(self):
        """Only the shown tiles: a Flow still reserves a slot for an
        invisible delegate, so hidden cards must not be in the model."""
        return [dict(tile) for tile in self._tiles.values() if tile["visible"]]

    @Property("QVariantMap", notify=changed)
    def catalog(self):
        return dict(self._rows["catalog"])

    @Property("QVariantMap", notify=changed)
    def mobile(self):
        return dict(self._rows["mobile"])

    @Property("QVariantMap", notify=changed)
    def supervision(self):
        return dict(self._rows["supervision"])

    @Property(bool, notify=glassChanged)
    def simpleGlass(self):
        """Simple Glass mode is fixed off (not user-configurable)."""
        return False

    @Property(bool, notify=glassChanged)
    def reduceMotion(self):
        app = QApplication.instance()
        return bool(app and app.property("liquid_reduce_motion"))

    # ---------- actions ----------

    @Slot(str)
    def activateTile(self, key):
        tile = self._tiles.get(key)
        if tile is None or not tile["enabled"]:
            return
        self._page.switch_to_ios_page(tile["page"])

    @Slot(str)
    def activateRow(self, key):
        if key == "catalog":
            self._page.switch_to_ios_page(13)
        elif key == "mobile":
            self._page.window.show_ios_page(16)
        elif key == "supervision":
            self._page.switch_to_ios_page(15)

    # ---------- mutations used by the page / callers ----------

    def _update(self, group, key, field, value):
        item = group.get(key)
        if item is None or item[field] == value:
            return
        item[field] = value
        self.changed.emit()

    def set_tile_visible(self, key, visible):
        self._update(self._tiles, key, "visible", bool(visible))

    def set_tile_enabled(self, key, enabled):
        self._update(self._tiles, key, "enabled", bool(enabled))

    def set_tile_caption(self, key, caption):
        self._update(self._tiles, key, "caption", str(caption))

    def set_tile_description(self, key, description):
        self._update(self._tiles, key, "description", str(description))

    def set_row_visible(self, key, visible):
        self._update(self._rows, key, "visible", bool(visible))

    def set_row_caption(self, key, caption):
        self._update(self._rows, key, "caption", str(caption))

    def set_row_min_height(self, key, height):
        self._update(self._rows, key, "minHeight", max(0, int(height)))

    def refresh_glass_mode(self):
        """The Simple Glass / reduce-motion preferences changed."""
        self.glassChanged.emit()


class HomeCardsView(QmlPage):
    """QML feature tiles + compact rows, sized to what the QML reports."""

    contentHeightChanged = Signal()

    def __init__(self, controller, parent=None, *, engine=None):
        self._content_height = 0
        super().__init__(
            engine,
            "home_cards.qml",
            {"homeController": controller},
            parent=parent,
        )
        root = self.item
        if root is not None:
            root.contentHeightChanged.connect(self._sync_height)
        self._sync_height()

    def _palette(self):
        palette = super()._palette()
        palette["disabled"] = ColorThemeManager.instance().colors.text_disabled
        return palette

    def _sync_height(self):
        root = self.item
        if root is None:
            return
        try:
            value = int(root.property("contentHeight") or 0)
        except (TypeError, ValueError):
            value = 0
        if value == self._content_height:
            return
        self._content_height = value
        self.contentHeightChanged.emit()

    def reflow(self):
        """Card visibility changed: let QML re-lay out and re-measure."""
        self._sync_height()

    def _retheme(self):
        self.apply_theme()


class _HomeCardHandle:
    """Widget-shaped handle for one card that now lives inside ``home_cards.qml``.

    Callers (``experience.py``, ``main_window_mixins.py``) still treat these as
    widgets; every method they use is forwarded to the controller instead of a
    real widget.
    """

    def __init__(self, controller, key, kind):
        self._controller = controller
        self._key = key
        self._kind = kind

    def _item(self):
        group = self._controller._tiles if self._kind == "tile" else self._controller._rows
        return group.get(self._key) or {}

    def setVisible(self, visible):
        if self._kind == "tile":
            self._controller.set_tile_visible(self._key, visible)
        else:
            self._controller.set_row_visible(self._key, visible)

    def isVisible(self):
        return bool(self._item().get("visible"))

    def hide(self):
        self.setVisible(False)

    def show(self):
        self.setVisible(True)

    def setEnabled(self, enabled):
        if self._kind == "tile":
            self._controller.set_tile_enabled(self._key, enabled)

    def setAccessibleDescription(self, text):
        if self._kind == "tile":
            self._controller.set_tile_description(self._key, text)

    def setMinimumHeight(self, height):
        if self._kind == "row":
            self._controller.set_row_min_height(self._key, height)

    def setMinimumWidth(self, _width):
        pass

    def setSizePolicy(self, *_args):
        pass


class _TextHandle:
    """Text/visibility handle over properties of the home QML page."""

    def __init__(self, page, text_prop, visible_prop):
        self._page = page
        self._text_prop = text_prop
        self._visible_prop = visible_prop
        self._text = ""
        self._tooltip = ""

    def setText(self, text):
        self._text = text or ""
        self._page.item.setProperty(self._text_prop, self._text)

    def text(self):
        return self._text

    def show(self):
        self.setVisible(True)

    def hide(self):
        self.setVisible(False)

    def setVisible(self, visible):
        self._page.item.setProperty(self._visible_prop, bool(visible))

    def setToolTip(self, text):
        self._tooltip = text or ""

    def toolTip(self):
        return self._tooltip

    # Inert widget-API compatibility: the QML owns formatting.
    def setTextFormat(self, _fmt):
        pass

    def setOpenExternalLinks(self, _value):
        pass

    def setWordWrap(self, _value):
        pass

    def setStyleSheet(self, _sheet):
        pass


class _ButtonHandle(QObject):
    """Clicked signal + the handful of widget calls the shell makes on a button."""

    clicked = Signal()

    def __init__(self, page, object_name):
        super().__init__(page)
        self._page = page
        self._item = page.item.findChild(QQuickItem, object_name)
        self._text = ""

    def setText(self, text):
        self._text = text or ""
        if self._item is not None:
            self._item.setProperty("label", self._text)

    def text(self):
        return self._text

    def show(self):
        if self._item is not None:
            self._item.setVisible(True)

    def hide(self):
        if self._item is not None:
            self._item.setVisible(False)

    def set_hover_locked(self, locked):
        if self._item is not None:
            self._item.setProperty("hoverLocked", bool(locked))

    def setEnabled(self, enabled):
        if self._item is not None:
            self._item.setEnabled(bool(enabled))

    def setDisabled(self, disabled):
        self.setEnabled(not disabled)

    # The remaining calls only configured the old LiquidActionButton.
    def setProperty(self, *_args):
        pass

    def setAccessibleName(self, *_args):
        pass

    def setToolTip(self, *_args):
        pass

    def set_action_footer(self, *_args):
        pass

    def setFocusPolicy(self, *_args):
        pass

    def setFixedHeight(self, *_args):
        pass

    def bind_scroll_area(self, *_args):
        pass


class IOSHomePage(QmlPage):
    selection_counts_requested = Signal()
    #: Content margin above the first row.
    CONTENT_TOP_MARGIN = 6

    def __init__(self, window, parent=None):
        self.window = window
        self._c = ColorThemeManager.instance().colors
        self._progress_busy = False
        self._update_available = None
        self._support_dialog = None
        self._storage_thread = None
        self._storage_workers = {}
        self._device_info_cache = {}
        self._device_info_stopping = False
        self._device_entries = []
        self._device_index = 0
        self._catalog_badge_pending = False
        self._preset_subtitle = ""

        super().__init__(
            window.ios_pages.qml_engine(), "home.qml", parent=parent)
        # Parentless on purpose: HomeCardsView adopts it via set_property, so
        # the controller outlives the QML bindings during teardown. Parenting
        # it to the page directly destroyed it too early and every binding in
        # home_cards.qml logged "Cannot read property ... of null".
        self._cards_controller = HomeCardsController(self)
        self.setObjectName("iosContainer")
        self.item.setProperty("bottomInset", PAGE_BOTTOM_INSET)
        self._applied_theme_revision = ColorThemeManager.instance().revision

        # Buttons: the QML ones emit through these handles, so the shell can
        # keep connecting to ``apply_btn.clicked`` / ``restore_btn.clicked``.
        self.apply_btn = _ButtonHandle(self, "applyButton")
        self.restore_btn = _ButtonHandle(self, "restoreButton")
        self.item.applyClicked.connect(self.apply_btn.clicked.emit)
        self.item.restoreClicked.connect(self.restore_btn.clicked.emit)
        self.item.operationStatusClicked.connect(self.open_apply_classic)
        self.item.statusLinkActivated.connect(self._show_device_support)
        self.apply_btn.clicked.connect(self.open_apply_classic)

        self.status_lbl = _TextHandle(self, "statusText", "statusVisible")
        self.device_connection = _TextHandle(
            self, "deviceConnectionText", "deviceConnectionVisible")
        self.connection_notice = _TextHandle(
            self, "connectionText", "connectionVisible")

        # Widget-style handles the shell and mixins still call.
        self.posterboard_card = _HomeCardHandle(
            self._cards_controller, "posterboard", "tile")
        self.daemons_card = _HomeCardHandle(
            self._cards_controller, "daemons", "tile")
        self.statusbar_card = _HomeCardHandle(
            self._cards_controller, "statusbar", "tile")
        self.passcode_theme_card = _HomeCardHandle(
            self._cards_controller, "passcode", "tile")
        self.supervision_card = _HomeCardHandle(
            self._cards_controller, "supervision", "tile")
        self.catalog_card = _HomeCardHandle(
            self._cards_controller, "catalog", "row")
        self.mobile_row = _HomeCardHandle(
            self._cards_controller, "mobile", "row")
        self.supervision_row = _HomeCardHandle(
            self._cards_controller, "supervision", "row")

        engine = window.ios_pages.qml_engine()
        self.cards_grid = HomeCardsView(self._cards_controller, self, engine=engine)
        self._mount(self.cards_grid, "cardsSlot",
                    height=lambda: self.cards_grid._content_height)
        self.cards_grid.contentHeightChanged.connect(self._sync_cards_slot)

        from src.gui.ios.device_preview import DevicePreview
        self._device_preview = DevicePreview(window, self, scale=1.25)
        self._mount(self._device_preview, "devicePreviewSlot")
        self._picker_preview = DevicePreview(window, self)
        self._mount(self._picker_preview, "pickerPreviewSlot")

        from src.gui.ios.device_details import DeviceDetailsWidget
        self.device_details = DeviceDetailsWidget(window, self)
        self._mount(self.device_details, "deviceDetailsSlot")
        self.picker_details = DeviceDetailsWidget(window, self)
        self._mount(self.picker_details, "pickerDetailsSlot")

        from src.gui.ios.support_panel import CommunityLinks, SupportPanel
        self.community_links = CommunityLinks(self, engine=engine)
        self._mount(self.community_links, "linksSlot")
        self.device_details.selection_counts_changed.connect(
            self.community_links.set_counts)
        self.support_panel = SupportPanel(
            self, links=self.community_links, engine=engine)
        self._mount(self.support_panel, "supportSlot",
                    height=lambda: self.support_panel._content_height)
        self.support_panel.contentHeightChanged.connect(self._sync_support_slot)
        self.support_panel.title.setText("Developers")

        from src.gui.ios.restore_progress import RestoreProgressCard
        self.progress_card = RestoreProgressCard(self, compact=True, engine=engine)
        self._mount(self.progress_card, "progressSlot")

        from src.gui.ios.find_my_warning import FindMyWarningCard
        self.find_my_warning = FindMyWarningCard(self.window, self)
        self._mount(self.find_my_warning, "findMySlot")

        from src.gui.ios.operation_result import OperationResultCard
        self.result_card = OperationResultCard(
            self.open_logs, self.window.dismiss_operation_result, self,
            engine=engine)
        self._mount(self.result_card, "resultSlot")

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.hide_process_status)

        self._info_poll_timer = QTimer(self)
        self._info_poll_timer.setInterval(60_000)
        self._info_poll_timer.timeout.connect(self._refresh_storage)
        self._info_poll_timer.start()

        from src.controllers.feature_news import FeatureNews
        FeatureNews.instance()

        self.window.ios_pages.currentChanged.connect(self._refresh_home_counts)
        self._retheme()
        self.update_status()
        self.update_device_info()
        self.refresh_preset_widget()
        QTimer.singleShot(0, self.refresh_catalog_badge)

    # ---------- QML plumbing ----------

    def _slot(self, name):
        return self.item.findChild(QQuickItem, name) if self.item is not None else None

    def _mount(self, page, slot_name, height=None):
        slot = self._slot(slot_name)
        if slot is None:
            return
        item = page.item
        item.setParentItem(slot)

        def sync():
            try:
                fixed = getattr(page, "_fixed_size", None)
                if fixed:
                    item.setWidth(fixed[0])
                    item.setHeight(fixed[1])
                else:
                    item.setWidth(slot.width())
                if not item.isVisible():
                    slot.setHeight(0)
                    return
                value = height() if height is not None else item.implicitHeight()
                if value and value > 0:
                    item.setHeight(value)
                    slot.setHeight(value)
            except RuntimeError:
                pass

        slot.widthChanged.connect(sync)
        item.implicitHeightChanged.connect(sync)
        item.visibleChanged.connect(sync)
        sync()

    def _sync_cards_slot(self):
        slot = self._slot("cardsSlot")
        if slot is not None:
            slot.setHeight(self.cards_grid._content_height)

    def _sync_support_slot(self):
        slot = self._slot("supportSlot")
        if slot is not None:
            slot.setHeight(self.support_panel._content_height)

    def _set_slot_visible(self, slot_name, visible):
        slot = self._slot(slot_name)
        if slot is not None:
            slot.setProperty("visible", bool(visible))

    # ---------- shell API ----------

    def configure_experience(self):
        """The liquid layout this page is always shown in."""
        self.item.setProperty("applyText", "Apply Changes")
        self.item.setProperty("restoreVisible", True)
        self.catalog_card.setMinimumHeight(58)
        self.mobile_row.show()
        self.update_passcode_support()

    def set_top_inset(self, px: int) -> None:
        self.item.setProperty("topInset", self.CONTENT_TOP_MARGIN + max(0, int(px)) - 6)

    def _retheme(self):
        self._c = ColorThemeManager.instance().colors
        self.apply_theme()
        self.cards_grid._retheme()
        self.update_status()
        self.update_passcode_support()

    def _show_device_support(self, _link=None):
        if not self.window.device_manager.get_current_device_udid():
            return
        from src.gui.dialogs.device_support import DeviceSupportDialog
        previous = getattr(self, '_support_dialog', None)
        if previous is not None:
            previous.raise_()
            previous.activateWindow()
            return
        dialog = DeviceSupportDialog(self.window.device_manager, self.window)
        dialog.setAttribute(Qt.WA_DeleteOnClose)
        self._support_dialog = dialog
        dialog.finished.connect(lambda: setattr(self, '_support_dialog', None))
        dialog.show()

    def _show_update_info(self):
        from src.gui.dialogs.update_dialog import UpdateDialog
        dialog = UpdateDialog(self.window)
        dialog.exec()
        dialog.deleteLater()

    def set_update_available(self, available):
        self._update_available = available
        self.item.setProperty("updateInfoVisible", available is True)
        self.item.setProperty(
            "updateText",
            self.tr("Outdated version") if available else self.tr("Up to date!"))
        self.update_status()

    def update_status(self):
        c = self._c
        try:
            if self.window.device_manager.get_current_device_udid():
                if not self.window.device_manager.get_current_device_is_supported_by_fork():
                    status_text = QCoreApplication.translate(
                        "QCoreApplication", "Not Supported.")
                    color = c.error
                else:
                    status_text = QCoreApplication.translate("QCoreApplication", "Supported!")
                    color = c.success
            else:
                status_text = ""
                color = c.text_primary
        except AttributeError:
            status_text = ""
            color = c.text_primary
        if status_text:
            self.status_lbl.setText(
                f"<a href='support' style='color:{color}; text-decoration:none;'>"
                f"{status_text}  ⓘ</a>")
            self.status_lbl.setToolTip(QCoreApplication.translate(
                "Nugget", "View device compatibility and safety restrictions."))
        else:
            self.status_lbl.setText("")
            self.status_lbl.setToolTip("")
        self.status_lbl.setVisible(bool(status_text))

    def update_passcode_support(self):
        reason = current_passcode_theme_reason(self.window.device_manager)
        supported = not reason
        controller = self._cards_controller
        controller.set_tile_enabled("passcode", supported)
        controller.set_tile_visible("passcode", supported)
        controller.set_tile_visible("supervision", not supported)
        controller.set_row_visible("supervision", supported)
        controller.set_tile_description("passcode", reason or "")
        if reason:
            message = ("Your version is not supported"
                       if self.window.device_manager.get_current_device_udid()
                       else "Connect an iPhone")
            controller.set_tile_caption(
                "passcode", QCoreApplication.translate("Nugget", message))
        else:
            controller.set_tile_caption(
                "passcode",
                QCoreApplication.translate("Nugget", "Custom keypad theme (.passthm)"))
        self.cards_grid.reflow()

    def set_statusbar_visible(self, visible: bool):
        self.statusbar_card.setVisible(visible)
        self.cards_grid.reflow()

    def refresh_glass_mode(self):
        self._cards_controller.refresh_glass_mode()

    def refresh_preset_widget(self):
        try:
            autosave = self.window.autosave_enabled()
        except Exception:
            autosave = True
        name = self.window.settings.value("last_loaded_preset", "", type=str) or ""
        if name:
            subtitle = name
        elif autosave:
            subtitle = QCoreApplication.translate("Nugget", "AutoSave")
        else:
            subtitle = QCoreApplication.translate("Nugget", "Manage presets")
        self._preset_subtitle = subtitle
        self.item.setProperty("presetSubtitle", subtitle)

    # ---------- process status ----------

    def show_process_status(self, text: str, success: bool = None):
        if self._progress_busy and success is None:
            self.progress_card.set_status(text)
            self.hide_process_status()
            return
        c = self._c
        if success is True:
            color = c.success
        elif success is False:
            color = c.error
        else:
            color = c.accent
        self.item.setProperty("processStatusColor", color)
        self.item.setProperty("processStatusText", text or "")
        self.item.setProperty("processStatusVisible", True)
        self._hide_timer.stop()
        if success is not False and not getattr(self.window, "apply_in_progress", False):
            self._hide_timer.start(6000)

    def hide_process_status(self):
        self.item.setProperty("processStatusVisible", False)

    def set_operation_busy(self, busy):
        self.item.setProperty("operationStatusVisible", bool(busy))
        if busy and not self._progress_busy:
            manager = self.window.device_manager
            preferences = manager.pref_manager
            self.progress_card.start(
                manager.get_current_device_partially_supported(),
                preferences.auto_reboot or preferences.skip_setup,
                manager.get_current_device_model())
            self.hide_process_status()
        self._progress_busy = busy
        self.find_my_warning.set_busy(busy)
        self.progress_card.setVisible(busy)

    # ---------- device info ----------

    def _device_picker_label(self, device):
        from simpleidevice.irecv_devices import IRECV_DEVICES
        model = getattr(device, "model", "")
        model_name = next((item.display_name for item in IRECV_DEVICES
                           if item.product_type == model), model)
        info = getattr(self, "_device_info_cache", {}).get(device.udid, {})
        capacity = format_device_capacity(info.get("capacity"))
        details = " · ".join(part for part in (model_name, capacity) if part)
        return f"{device.name} ({details})"

    def _update_picker_labels(self):
        devices = {device.udid: device for device in self.window.device_manager.devices}
        for entry in self._device_entries:
            device = devices.get(entry.get("udid"))
            if device is not None:
                entry["label"] = self._device_picker_label(device)
                entry["tooltip"] = entry["label"]

    def _refresh_picker_storage(self):
        if (self._device_info_stopping or getattr(self.window, "apply_in_progress", False)
                or getattr(self.window, "_cache_restore_in_progress", False)):
            return
        for entry in self._device_entries:
            udid = entry.get("udid")
            if not udid or udid in self._storage_workers:
                continue
            cached = self._device_info_cache.get(udid, {})
            if time.monotonic() - cached.get("checked", 0) < 15:
                continue
            worker = _StorageThread(udid, self)
            self._storage_workers[udid] = worker
            worker.result.connect(self._on_storage_result)
            worker.capacity_ready.connect(self._on_capacity_result)
            worker.finished.connect(self._on_storage_finished)
            worker.start()

    def populate_device_picker(self):
        self._device_entries = []
        self._device_index = 0
        try:
            devices = list(self.window.device_manager.devices)
            connected = getattr(self.window, "_connected_usb_udids", None)
            connected = ({normalize_udid(udid) for udid in connected}
                         if connected is not None else None)
            selected_udid = normalize_udid(
                self.window.device_manager.get_current_device_udid())
            usb_devices = [
                (index, device) for index, device in enumerate(devices)
                if device.connected_via_usb and (
                    connected is None or normalize_udid(device.udid) in connected)
            ]
            for device_index, device in usb_devices:
                self._device_entries.append({
                    "label": self._device_picker_label(device),
                    "device_index": device_index,
                    "udid": device.udid,
                })
            self._device_index = next(
                (position for position, (_, device) in enumerate(usb_devices)
                 if normalize_udid(device.udid) == selected_udid),
                0)
        except Exception:
            self._device_entries = []
            self._device_index = 0
        QTimer.singleShot(0, self._refresh_picker_storage)

    def _on_picker_device_changed(self, index):
        self.on_device_changed(index)

    @Slot()
    def on_device_changed(self, index):
        if getattr(self, '_support_dialog', None) is not None:
            self._support_dialog.close()
        if not (0 <= int(index) < len(self._device_entries)):
            return
        entry = self._device_entries[int(index)]
        self._device_index = int(index)
        self.window._preferred_device_udid = entry.get("udid")
        selected = next(
            (position for position, device in enumerate(self.window.device_manager.devices)
             if device.udid == entry.get("udid")), None)
        if selected is not None:
            self.window.change_selected_device(selected)

    @Slot()
    def refresh_devices(self):
        self.window.refresh_devices()

    def refresh_device_combo(self):
        self.populate_device_picker()

    def update_device_info(self):
        manager = self.window.device_manager
        udid = manager.get_current_device_udid()
        connected = bool(udid)
        self._picker_preview.set_device(udid, manager.get_current_device_model())
        self._device_preview.set_device(udid, manager.get_current_device_model())
        if getattr(self, '_support_dialog', None) is not None:
            self._support_dialog.close()
        software_text = ""
        try:
            ver = manager.get_current_device_version()
            build = manager.get_current_device_build()
            if ver:
                software_text = QCoreApplication.translate(
                    "Nugget", "{0} {1}").format(
                        device_os_name(manager.get_current_device_model()), ver)
                if build:
                    software_text += "  ·  " + QCoreApplication.translate(
                        "Nugget", "Build {0}").format(build)
        except AttributeError:
            pass
        self._device_name_text = manager.get_current_device_name() if connected else ""
        self._device_software_text = software_text if connected else ""
        self.item.setProperty("deviceNameText", self._device_name_text)
        self.item.setProperty("deviceSoftwareText", self._device_software_text)
        device = next((item for item in manager.devices
                       if item.udid == manager.get_current_device_udid()), None)
        connection = self.tr("Connected via USB") if connected else ""
        developer_mode = getattr(device, "developer_mode", None)
        if isinstance(developer_mode, bool):
            connection += " · " + (
                self.tr("Developer Mode: On") if developer_mode
                else self.tr("Developer Mode: Off"))
        self.item.setProperty("deviceConnectionText", connection)
        self.item.setProperty("deviceConnectionVisible", connected)
        self.update_passcode_support()
        self.device_details.setVisible(bool(udid))
        self.device_details.update_info()
        self.device_details._update_selection_counts()
        self.picker_details.update_info()
        self._refresh_storage()

    def device_name_text(self):
        return getattr(self, "_device_name_text", "")

    def device_software_text(self):
        return getattr(self, "_device_software_text", "")

    def scroll_by(self, dy):
        """Scroll the home page by ``dy`` pixels (used by the restore sheet)."""
        flick = self._slot("homeFlickable")
        if flick is None:
            return
        value = float(flick.property("contentY") or 0)
        maximum = max(0.0, float(flick.property("contentHeight") or 0)
                      - float(flick.height()))
        flick.setProperty("contentY", min(maximum, max(0.0, value + float(dy))))

    def _refresh_storage(self):
        udid = self.window.device_manager.get_current_device_udid()
        cached = self._device_info_cache.get(udid, {})
        self.window._storage_info = cached.get("storage")
        self.window._battery_info = cached.get("battery")
        self.device_details.update_info()
        self.picker_details.update_info()
        if not udid or self._device_info_stopping:
            return
        if udid in self._storage_workers:
            self._storage_thread = self._storage_workers[udid]
            return
        if time.monotonic() - cached.get("checked", 0) < 15:
            return
        worker = _StorageThread(udid, self)
        self._storage_thread = worker
        self._storage_workers[udid] = worker
        worker.result.connect(self._on_storage_result)
        worker.capacity_ready.connect(self._on_capacity_result)
        worker.finished.connect(self._on_storage_finished)
        worker.start()
        self.device_details.update_info()
        self.picker_details.update_info()

    @Slot(object)
    def _on_capacity_result(self, capacity):
        worker = self.sender()
        if self._storage_workers.get(worker.udid) is not worker:
            return
        cached = self._device_info_cache.setdefault(worker.udid, {})
        cached["capacity"] = int(capacity)
        if cached.get("storage"):
            cached["storage"]["capacity"] = int(capacity)
        self._update_picker_labels()
        if worker.udid == self.window.device_manager.get_current_device_udid():
            self.device_details.update_info()
            self.picker_details.update_info()

    @Slot(object, object, object)
    def _on_storage_result(self, total, free, battery):
        worker = self.sender()
        if self._storage_workers.get(worker.udid) is not worker:
            return
        cached = self._device_info_cache.setdefault(worker.udid, {})
        if battery is not None:
            cached["battery"] = {"udid": worker.udid, **battery}
        if total and total > 0 and free is not None:
            cached["storage"] = {"udid": worker.udid, "total": int(total),
                                 "free": int(free),
                                 "capacity": cached.get("capacity")}
            self._update_picker_labels()
        if worker.udid == self.window.device_manager.get_current_device_udid():
            self.window._storage_info = cached.get("storage")
            self.window._battery_info = cached.get("battery")
            self.device_details.update_info()
            self.picker_details.update_info()

    def _on_storage_finished(self):
        worker = self.sender()
        if self._storage_workers.get(worker.udid) is worker:
            del self._storage_workers[worker.udid]
        self._device_info_cache.setdefault(worker.udid, {})["checked"] = time.monotonic()
        if worker is self._storage_thread:
            self._storage_thread = None
        worker.deleteLater()
        if worker.udid == self.window.device_manager.get_current_device_udid():
            self.device_details.update_info()
            self.picker_details.update_info()

    def stop_device_info(self):
        self._device_info_stopping = True
        deadline = time.monotonic() + 5
        return all(worker.wait(max(0, int((deadline - time.monotonic()) * 1000)))
                   for worker in list(self._storage_workers.values()))

    # ---------- navigation ----------

    @Slot()
    def open_settings(self):
        self.window.show_ios_page(4)

    @Slot()
    def open_logs(self):
        from src.gui.dialogs.log_viewer import LogViewerDialog
        dialog = LogViewerDialog(self.window)
        dialog.exec()

    def open_presets_section(self):
        self.window.open_presets_section()

    def switch_to_ios_page(self, index: int):
        self.window.bottom_navigation.navigate(index)

    def open_apply_classic(self):
        self.window.show_ios_page(6)

    def reset_tweaks(self):
        from src.gui.dialogs.reset_dialog import ResetDialog
        dialog = ResetDialog(
            device_manager=self.window.device_manager,
            apply_reset=self.window.apply_changes)
        dialog.exec()

    def _refresh_home_counts(self, index):
        if index == 0:
            self.device_details._update_selection_counts()

    # ---------- catalog badge ----------

    def refresh_catalog_badge(self):
        worker = getattr(self, "_catalog_badge_worker", None)
        if worker is not None and worker.isRunning():
            self._catalog_badge_pending = True
            return
        self._catalog_badge_pending = False
        from src.gui.thread_workers.catalog_badge import CatalogBadgeThread
        worker = CatalogBadgeThread(self.window)
        worker.counted.connect(self._apply_catalog_badge)
        worker.finished.connect(self._catalog_badge_finished)
        worker.finished.connect(worker.deleteLater)
        self._catalog_badge_worker = worker
        worker.start()

    def _apply_catalog_badge(self, updates):
        if updates:
            text = QCoreApplication.translate(
                "Nugget", "{0} update(s) available").format(updates)
        else:
            text = QCoreApplication.translate(
                "Nugget", "Presets & templates from the community")
        self._cards_controller.set_row_caption("catalog", text)

    def _catalog_badge_finished(self):
        self._catalog_badge_worker = None
        if getattr(self, "_catalog_badge_pending", False):
            self._catalog_badge_pending = False
            QTimer.singleShot(0, self.refresh_catalog_badge)
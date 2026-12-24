"""Floating dock controller (QML port of the old ``LiquidDock`` widget).

The dock is drawn by ``dock.qml`` as an overlay of the page stack scene. This
object owns the persisted order, hidden-feature gating, popups and navigation,
and keeps the small method surface the window and experience call.
"""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QPointF, QRect, Slot
from PySide6.QtQuick import QQuickItem

from src.gui.credits import TELEGRAM_LABEL, TELEGRAM_URL
from src.gui.ios.feature_icons import FEATURE_ICONS
from src.gui.qml_support import QmlPage
from src.gui.theme import ColorThemeManager
from src.gui.theme.theme_manager import connect_visible_theme

#: The plug the device entry shows (same artwork the floating pill used).
_USB_ICON = Path(__file__).resolve().parent / 'liquid' / 'assets' / 'usb.svg'
if not _USB_ICON.is_file():
    # Windows checkouts may materialize the liquid symlink as a text file.
    _USB_ICON = Path(__file__).resolve().parents[2] / 'awesomeui' / 'liquid' / 'assets' / 'usb.svg'
DEVICE_ICON = str(_USB_ICON)

ENTRIES = {
    'tweaks': ('Tweaks', 'toggles', 1),
    'daemons': ('Daemons', 'hdd', 3),
    'status': ('Status Bar', 'app-indicator', 5),
    'posterboard': ('PosterBoard', 'wallpaper', 2),
    'icons': ('Icon Themes', 'brush', 10),
    'passcode': ('Passcode Theme', 'lock', 11),
    'catalog': ('Community Catalog', 'globe', 13),
    'presets': ('Presets', 'folder', None),
    'templates': ('Templates', 'file-earmark-text', 14),
    'apply': ('Apply Changes', 'check-circle', 6),
}
DEFAULT = ['tweaks', 'daemons', 'status', 'presets']
MAX_DOCK_ITEMS = 5


class _PopupProxy:
    """The ``popup`` handle the rest of the window uses (isVisible/hide)."""

    def __init__(self, dock):
        self._dock = dock

    def isVisible(self):
        return bool(self._dock._popup_visible)

    def hide(self):
        self._dock.hide_popup()


class DockController(QmlPage):
    """Dock state and actions, rendered by ``dock.qml``."""

    def __init__(self, window, parent=None):
        self.window = window
        self._native_bar = None
        self._popup_visible = False
        self._popup_items: list = []
        self._popup_title = ""
        self._panel = ""
        self._hidden_features: set = set()
        self._expanded = True
        self._device_label = "Connect device"
        self._device_connected = False
        self.edge = window.settings.value('liquid/dock_edge', 'bottom')
        if self.edge not in ('top', 'bottom', 'left', 'right'):
            self.edge = 'bottom'
        try:
            saved = json.loads(window.settings.value(
                'liquid/dock_items', json.dumps(DEFAULT)))
        except (ValueError, TypeError):
            saved = DEFAULT
        self.order = list(dict.fromkeys(
            key for key in saved if key in ENTRIES))[:MAX_DOCK_ITEMS]
        if not window.settings.value('liquid/presets_movable', False, type=bool):
            if 'presets' not in self.order and len(self.order) < MAX_DOCK_ITEMS:
                self.order.append('presets')
            self.save_order()
            window.settings.setValue('liquid/presets_movable', True)
        self.save_order()
        super().__init__(
            window.ios_pages.qml_engine(), "dock.qml", parent=window)
        self.popup = _PopupProxy(self)
        self.item.setProperty("backdrop", window.ios_pages.container_item())
        self.item.setProperty("deviceIcon", DEVICE_ICON)
        self.item.setProperty("deviceLabel", self._device_label)
        self.item.setProperty("deviceConnected", self._device_connected)
        self.item.navigateRequested.connect(self.navigate)
        self.item.presetsRequested.connect(self.open_presets)
        self.item.moreRequested.connect(self.open_more)
        self.item.settingsRequested.connect(lambda: self.navigate(4))
        self.item.popupEntryClicked.connect(self._activate_popup_entry)
        self.item.deviceRequested.connect(self.toggle_device_drawer)
        self.item.deviceHovered.connect(self._device_hovered)
        self._sync()
        window.ios_pages.currentChanged.connect(self.sync)
        connect_visible_theme(self)
        ColorThemeManager.instance().theme_changed.connect(self._sync_backend)

    # ---------- state ----------

    def _entry_icon(self, key: str) -> str:
        name, icon, _page = ENTRIES[key]
        return FEATURE_ICONS.get(name, ':/icon/' + icon + '.svg')

    def _items(self) -> list:
        index = self.window.ios_pages.currentIndex()
        items = []
        for key in self.order:
            name, _icon, page = ENTRIES[key]
            if name in self._hidden_features:
                continue
            items.append({
                "key": key,
                "label": name,
                "icon": self._entry_icon(key),
                "page": page,
                "selected": page == index,
            })
        return items

    def _sync_backend(self):
        native = ColorThemeManager.instance().native_windows and self._expanded
        if native:
            from src.gui.theme.windows_native import CommandBar
            if self._native_bar is None:
                self._native_bar = CommandBar(self)
            self.hide_popup()
            self._native_bar.sync()
            for button in self._native_bar.buttons:
                button.retheme()
        elif self._native_bar is not None:
            self._native_bar.hide()
        self.item.setVisible(not native)

    def _sync(self) -> None:
        self.item.setProperty("items", self._items())
        self.item.setProperty("edge", self.edge)
        self.item.setProperty("vertical", self.edge in ('left', 'right'))
        self.item.setProperty("expanded", self._expanded)
        if self._expanded and ColorThemeManager.instance().native_windows:
            if self._native_bar is None:
                self._sync_backend()
            else:
                self._native_bar.sync()

    def sync(self, *_args) -> None:
        self._sync()

    def retheme(self) -> None:
        self.apply_theme()
        self._sync()

    def _retheme(self) -> None:
        self.retheme()

    # ---------- device entry ----------

    def set_device_state(self, label, connected) -> None:
        """Label/indicator of the dock's device entry (set by the experience)."""
        label = str(label or "Connect device")
        connected = bool(connected)
        if (label, connected) == (self._device_label, self._device_connected):
            return
        self._device_label = label
        self._device_connected = connected
        self.item.setProperty("deviceLabel", label)
        self.item.setProperty("deviceConnected", connected)
        if self._native_bar and not self._native_bar.isHidden():
            self._native_bar.sync()

    def toggle_device_drawer(self) -> None:
        liquid = getattr(self.window, 'liquid', None)
        if liquid is not None:
            liquid.device.toggle()

    def _device_hovered(self, hovered) -> None:
        liquid = getattr(self.window, 'liquid', None)
        if liquid is not None:
            liquid._on_device_hover(bool(hovered))

    def device_rect_in_window(self) -> QRect:
        """The device entry's rect in main-window coordinates."""
        if self._native_bar and not self._native_bar.isHidden():
            return self._native_bar.device_rect()
        # Two DeviceEntry instances exist (horizontal row and vertical
        # column); only the one matching the dock's edge is visible.
        candidates = (self.item.findChildren(QQuickItem, "deviceDockEntry")
                      if self.item is not None else [])
        item = next((entry for entry in candidates if entry.isVisible()), None)
        if item is None:
            return QRect()
        point = item.mapToGlobal(QPointF(0, 0)).toPoint()
        point = self.window.mapFromGlobal(point)
        return QRect(point.x(), point.y(),
                     max(1, int(item.width())), max(1, int(item.height())))

    # ---------- geometry ----------

    def rect_in_window(self) -> QRect:
        """The drawn dock's rect in main-window coordinates."""
        item = self.item
        point = item.mapToGlobal(QPointF(0, 0)).toPoint()
        point = self.window.mapFromGlobal(point)
        rect = item.property("dockGeometry")
        if rect is None:
            return QRect(point.x(), point.y(), 64, 56)
        return QRect(point.x() + int(rect.x()), point.y() + int(rect.y()),
                     int(rect.width()), int(rect.height()))

    def position(self, animate_items=False) -> None:
        return None

    # ---------- navigation ----------

    def navigate(self, page) -> None:
        if page is None:
            return
        if any(index == page and name in self._hidden_features
               for name, _, index in ENTRIES.values()):
            return
        self.hide_popup()
        if self.window.ios_pages.currentIndex() == page:
            return
        self.window.show_ios_page(page)
        self.sync()

    # ---------- popups ----------

    def hide_popup(self) -> None:
        self._popup_visible = False
        self.item.setProperty("popupVisible", False)

    def _show_popup(self, title: str, items: list) -> None:
        self._popup_title = title
        self._popup_items = items
        if ColorThemeManager.instance().native_windows:
            from src.gui.theme.windows_native import popup
            index = popup(self.window, items)
            if index is not None:
                if index >= 0:
                    self._activate_popup_entry(index)
                return
        self._popup_visible = True
        self.item.setProperty("popupTitle", title)
        self.item.setProperty("popupItems", items)
        self.item.setProperty("popupVisible", True)

    def open_more(self) -> None:
        if self._popup_visible and self._panel == 'more':
            self.hide_popup()
            return
        self._panel = 'more'
        items = []
        for name, icon, url in (
                ('Discord', 'discord', 'https://discord.gg/F7ssrHjdgK'),
                (TELEGRAM_LABEL, 'chat', TELEGRAM_URL),
                ('GitHub', 'github', 'https://github.com/GoldensHQ/GoldenNugget')):
            items.append({
                "label": name,
                "icon": ':/icon/' + icon + '.svg',
                "prefix": "",
                "action": ("external", url),
            })
        for key in ['templates', *(entry for entry in ENTRIES if entry != 'templates')]:
            name, icon, page = ENTRIES[key]
            if name in self._hidden_features:
                continue
            if key in self.order:
                continue
            items.append({
                "label": name,
                "icon": self._entry_icon(key),
                "prefix": "",
                "action": ("pin", key),
            })
        if ColorThemeManager.instance().native_windows:
            items.append({"label": "Report a bug…", "separator": True,
                          "action": ("bug", None)})
        self._show_popup('More', items)

    def open_presets(self) -> None:
        if self._popup_visible and self._panel == 'presets':
            self.hide_popup()
            return
        self._panel = 'presets'
        try:
            icons = json.loads(
                self.window.settings.value('liquid/preset_icons', '{}'))
        except (ValueError, TypeError):
            icons = {}
        names = self.window.preset_manager.list_presets()
        items = []
        if not names:
            items.append({
                "label": "Save a preset to keep a configuration here.",
                "icon": "", "prefix": "", "action": None,
            })
        for name in names:
            items.append({
                "label": name,
                "icon": "",
                "prefix": icons.get(name, '📁') + '  ',
                "action": ("preset", name),
            })
        items.append({
            "label": "Manage all presets →",
            "icon": "", "prefix": "", "action": ("manage", None),
        })
        self._show_popup('Your presets', items)

    @Slot(int)
    def _activate_popup_entry(self, index: int) -> None:
        if not (0 <= index < len(self._popup_items)):
            return
        action = self._popup_items[index].get("action")
        if not action:
            return
        kind, payload = action
        if kind == "external":
            from PySide6.QtCore import QUrl
            from PySide6.QtGui import QDesktopServices
            QDesktopServices.openUrl(QUrl(payload))
        elif kind == "bug":
            self.window.window_chrome._open_bug_report()
        elif kind == "pin":
            self._move_item(payload, True)
            return
        elif kind == "preset":
            self.hide_popup()
            self.window.liquid.load_preset(payload)
            return
        elif kind == "manage":
            self.navigate(12)
            return
        self.hide_popup()

    # ---------- order ----------

    def save_order(self) -> None:
        self.window.settings.setValue('liquid/dock_items', json.dumps(self.order))

    def _move_item(self, key, pinned: bool) -> None:
        if key not in ENTRIES:
            return
        if pinned and key not in self.order and len(self.order) >= MAX_DOCK_ITEMS:
            return
        if pinned and key not in self.order:
            self.order.append(key)
        elif not pinned and len(self.order) > 1:
            self.order.remove(key)
        self.save_order()
        self.hide_popup()
        self._sync()

    # ---------- features / edge / operation ----------

    def set_hidden_features(self, features) -> None:
        self._hidden_features = set(features or ())
        self._sync()

    def set_edge(self, edge) -> None:
        self.hide_popup()
        self.edge = edge
        self.window.settings.setValue('liquid/dock_edge', edge)
        self._sync()
        if hasattr(self.window, 'liquid'):
            self.window.liquid.reserve_dock_space()
            self.window.liquid.position_device()

    def operation_active(self) -> bool:
        return (self.window.apply_in_progress
                or getattr(self.window, '_cache_restore_in_progress', False)
                or getattr(self.window, '_operation_result_visible', False))

    def update_operation(self) -> None:
        if self.operation_active():
            self.set_expanded(True)

    def set_expanded(self, value: bool) -> None:
        if not value and self.operation_active():
            return
        if value == self._expanded:
            return
        self._expanded = bool(value)
        if ColorThemeManager.instance().native_windows:
            self._sync_backend()
        self.item.setProperty("expanded", self._expanded)

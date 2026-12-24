"""Win32 adapters. Imported only on Windows with the Qt windows platform."""
from __future__ import annotations

import ctypes as c
from ctypes import wintypes as w

from PySide6.QtCore import QEvent, QRect, Qt, QTimer, Signal
from PySide6.QtWidgets import QApplication, QBoxLayout, QWidget

from src.gui.theme.theme_manager import ColorThemeManager

_user = c.WinDLL("user32", use_last_error=True)
_gdi = c.WinDLL("gdi32")
_theme = c.WinDLL("uxtheme")
_dwm = c.WinDLL("dwmapi")


def _bind(lib, name, result, *args):
    fn = getattr(lib, name)
    fn.restype = result
    fn.argtypes = args
    return fn


_ptr = c.c_void_p
_int = c.c_int
_dwm_set = _bind(_dwm, "DwmSetWindowAttribute", w.LONG, w.HWND, w.DWORD, _ptr, w.DWORD)
_set_pos = _bind(_user, "SetWindowPos", w.BOOL, w.HWND, w.HWND, _int, _int, _int, _int, w.UINT)
_create_menu = _bind(_user, "CreatePopupMenu", w.HMENU)
_append = _bind(_user, "AppendMenuW", w.BOOL, w.HMENU, w.UINT, c.c_size_t, w.LPCWSTR)
_destroy_menu = _bind(_user, "DestroyMenu", w.BOOL, w.HMENU)
_cursor = _bind(_user, "GetCursorPos", w.BOOL, c.POINTER(w.POINT))
_track = _bind(_user, "TrackPopupMenuEx", w.UINT, w.HMENU, w.UINT, _int, _int, w.HWND, _ptr)
_create = _bind(_user, "CreateWindowExW", w.HWND, w.DWORD, w.LPCWSTR, w.LPCWSTR,
                w.DWORD, _int, _int, _int, _int, w.HWND, w.HMENU, w.HINSTANCE, _ptr)
_move = _bind(_user, "MoveWindow", w.BOOL, w.HWND, _int, _int, _int, _int, w.BOOL)
_enable = _bind(_user, "EnableWindow", w.BOOL, w.HWND, w.BOOL)
_text = _bind(_user, "SetWindowTextW", w.BOOL, w.HWND, w.LPCWSTR)
_send = _bind(_user, "SendMessageW", c.c_ssize_t, w.HWND, w.UINT, c.c_size_t, c.c_ssize_t)
_visual_style = _bind(_theme, "SetWindowTheme", w.LONG, w.HWND, w.LPCWSTR, w.LPCWSTR)
_font = _bind(_gdi, "CreateFontW", w.HFONT, *([_int] * 5), *([w.DWORD] * 8), w.LPCWSTR)
_delete = _bind(_gdi, "DeleteObject", w.BOOL, w.HGDIOBJ)


def refresh_frame(window):
    # Qt changes WS_CAPTION on an existing HWND. Force Windows to recompute
    # the non-client area before Qt restores the saved client geometry.
    # SWP_FRAMECHANGED | NOACTIVATE | NOZORDER | NOMOVE | NOSIZE
    _set_pos(int(window.winId()), None, 0, 0, 0, 0, 0x37)


def style_frame(window, dark):
    # DWMWA_USE_IMMERSIVE_DARK_MODE. Windows owns the caption, snap UI and edges.
    value = w.BOOL(dark)
    _dwm_set(int(window.winId()), 20, c.byref(value), c.sizeof(value))


def popup(owner, items):
    """Return a zero-based choice, -1 for cancellation or None for fallback."""
    point = w.POINT()
    if not _cursor(c.byref(point)):
        return None
    menu = _create_menu()
    if not menu:
        return None
    try:
        for index, item in enumerate(items):
            if index and item.get("separator") and not _append(menu, 0x800, 0, None):
                return None
            label = (item.get("prefix", "") + item["label"]).replace("&", "&&")
            flags = (0 if item.get("action") else 1) | (8 if item.get("checked") else 0)
            if not _append(menu, flags, index + 1, label):
                return None
        # TPM_RETURNCMD | TPM_NONOTIFY. Always release HMENU before dispatch.
        return _track(menu, 0x180, point.x, point.y, int(owner.winId()), None) - 1
    finally:
        _destroy_menu(menu)


class _TaskButton(c.Structure):
    _pack_ = 1
    _fields_ = [("id", _int), ("text", w.LPCWSTR)]


class _TaskConfig(c.Structure):
    # commctrl.h declares TASKDIALOGCONFIG under pshpack1.
    _pack_ = 1
    _fields_ = [
        ("size", w.UINT), ("owner", w.HWND), ("module", w.HINSTANCE),
        ("flags", w.UINT), ("common", w.UINT), ("title", w.LPCWSTR),
        ("icon", _ptr), ("instruction", w.LPCWSTR), ("content", w.LPCWSTR),
        ("count", w.UINT), ("buttons", c.POINTER(_TaskButton)), ("default", _int),
        ("radioCount", w.UINT), ("radio", _ptr), ("defaultRadio", _int),
        ("verification", _ptr), ("details", _ptr), ("expanded", _ptr),
        ("collapsed", _ptr), ("footerIcon", _ptr), ("footer", _ptr),
        ("callback", _ptr), ("data", _ptr), ("width", w.UINT),
    ]


def confirm(parent, title, message, accept, cancel, destructive, subject):
    """Use a system modal with Cancel as the safe default, preserving all copy."""
    try:
        task = _bind(c.WinDLL("comctl32"), "TaskDialogIndirect", w.LONG,
                     c.POINTER(_TaskConfig), c.POINTER(_int), _ptr, _ptr)
    except (AttributeError, OSError):
        return None
    owner = QWidget.window(parent) if isinstance(parent, QWidget) else QApplication.activeWindow()
    buttons = (_TaskButton * 2)(_TaskButton(101, accept), _TaskButton(2, cancel))
    config = _TaskConfig(
        size=c.sizeof(_TaskConfig), owner=int(owner.winId()) if owner else None,
        flags=0x1008, title="GoldenNugget", instruction=title,
        content="\n\n".join(filter(None, (subject, message))),
        icon=0xffff if destructive else 0xfffd, count=2, buttons=buttons, default=2,
    )
    result = _int()
    if task(c.byref(config), c.byref(result), None, None) < 0:
        return None
    return result.value == 101


class NativeButton(QWidget):
    """Qt layout slot containing a real USER32 BUTTON child window."""

    clicked = Signal()
    hoverChanged = Signal(bool)

    def enterEvent(self, event):
        super().enterEvent(event)
        self.hoverChanged.emit(True)

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.hoverChanged.emit(False)

    def __init__(self, parent, label, primary=False):
        super().__init__(parent)
        self._handle = None
        self._fonts = []
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(label)
        # Native children are owned and destroyed by their QWidget host HWND.
        self.setAttribute(Qt.WidgetAttribute.WA_DontCreateNativeAncestors)
        self.setAttribute(Qt.WidgetAttribute.WA_NativeWindow)
        # WS_CHILD | WS_VISIBLE | WS_TABSTOP | BS_PUSHBUTTON / BS_DEFPUSHBUTTON
        self._handle = _create(0, "BUTTON", label.replace("&", "&&"),
                               0x50010000 | int(primary), 0, 0, 1, 1,
                               int(self.winId()), 1, None, None)
        if not self._handle:
            self.deleteLater()
            raise c.WinError(c.get_last_error())
        self._refresh_font()
        self.retheme()
        # A slot on the dying QObject cannot receive its own destroyed signal.
        fonts = self._fonts
        self.destroyed.connect(lambda: _delete(fonts.pop()) if fonts else None)

    def _refresh_font(self):
        font = _font(-round(14 * self.devicePixelRatioF()), 0, 0, 0, 400,
                     0, 0, 0, 1, 0, 0, 5, 0, "Segoe UI")
        if font:
            _send(self._handle, 0x30, font, 1)  # WM_SETFONT
            if self._fonts:
                _delete(self._fonts.pop())
            self._fonts.append(font)

    def retheme(self):
        dark = ColorThemeManager.instance().dark
        _visual_style(self._handle, "DarkMode_Explorer" if dark else "Explorer", None)

    def set_label(self, label):
        if label != self.accessibleName():
            self.setAccessibleName(label)
            _text(self._handle, label.replace("&", "&&"))

    def _resize_child(self):
        scale = self.devicePixelRatioF()
        _move(self._handle, 0, 0, round(self.width() * scale), round(self.height() * scale), True)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._handle:
            self._resize_child()

    def changeEvent(self, event):
        super().changeEvent(event)
        if self._handle and event.type() == QEvent.Type.EnabledChange:
            _enable(self._handle, self.isEnabled())

    def event(self, event):
        if event.type() == QEvent.Type.DevicePixelRatioChange and self._handle:
            self._refresh_font()
            self._resize_child()
        return super().event(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.clicked.emit()
            return
        super().keyPressEvent(event)

    def nativeEvent(self, event_type, message):
        msg = w.MSG.from_address(int(message))
        if (msg.message == 0x111 and msg.lParam == self._handle
                and msg.wParam >> 16 == 0 and self.isEnabled()):  # WM_COMMAND / BN_CLICKED
            QTimer.singleShot(0, self, self.clicked.emit)
            return True, 0
        return super().nativeEvent(event_type, message)


class ConnectionActions(QWidget):
    """Place OS buttons in the space reserved by the connection view."""

    def __init__(self, view, controller):
        super().__init__(view)
        self.view = view
        self.controller = controller
        layout = QBoxLayout(QBoxLayout.Direction.TopToBottom, self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        self.refresh = NativeButton(self, controller.refreshLabel, primary=True)
        self.browse = NativeButton(self, controller.continueLabel)
        self.refresh.clicked.connect(controller.refresh)
        self.browse.clicked.connect(controller.continueWithoutPhone)
        layout.addWidget(self.refresh)
        layout.addWidget(self.browse)
        view.quick.rootObject().slotChanged.connect(self.place)
        controller.changed.connect(self.sync)

    def sync(self):
        self.refresh.setEnabled(not self.controller.busy)
        self.refresh.retheme()
        self.browse.retheme()
        self.place()

    def place(self):
        root = self.view.quick.rootObject()
        if root is not None:
            width = max(236, self.fontMetrics().horizontalAdvance(self.controller.continueLabel) + 52)
            self.setGeometry(round((root.width() - width) / 2), round(root.property("slotTop")),
                             width, 94)


class CommandBar(QWidget):
    """Native navigation hosted beside the shared QML scene."""

    def __init__(self, dock):
        super().__init__(dock.window.ios_pages.parentWidget())
        self.dock = dock
        self.setObjectName("windowsCommandBar")
        self.box = QBoxLayout(QBoxLayout.Direction.LeftToRight, self)
        self.box.setContentsMargins(10, 7, 10, 7)
        self.box.setSpacing(6)
        self.box.addStretch()
        self.buttons = []
        self.actions = []
        self.box.addStretch()
        self.parentWidget().layout().addWidget(self)

    def sync(self):
        dock = self.dock
        direction = QBoxLayout.Direction
        vertical = dock.edge in ("left", "right")
        self.parentWidget().layout().setDirection({
            "left": direction.RightToLeft, "right": direction.LeftToRight,
            "top": direction.BottomToTop, "bottom": direction.TopToBottom,
        }[dock.edge])
        self.box.setDirection(direction.TopToBottom if vertical else direction.LeftToRight)
        label = ("● " if dock._device_connected else "") + dock._device_label
        commands = [(label, dock.toggle_device_drawer, False)]
        for item in dock._items():
            page = item["page"]
            run = dock.open_presets if item["key"] == "presets" else (
                lambda page=page: dock.navigate(page))
            commands.append((item["label"], run, item["selected"]))
        commands.extend([("More…", dock.open_more, False),
                         ("Settings", lambda: dock.navigate(4),
                          dock.window.ios_pages.currentIndex() == 4)])
        self.actions = [run for _, run, _ in commands]
        while len(self.buttons) < len(commands):
            index = len(self.buttons)
            button = NativeButton(self, commands[index][0])
            if index == 0:
                button.hoverChanged.connect(dock._device_hovered)
            button.setFixedHeight(34)
            button.clicked.connect(lambda index=index: self._activate(index))
            self.box.insertWidget(index + 1, button)
            self.buttons.append(button)
        for i, button in enumerate(self.buttons):
            button.setVisible(i < len(commands))
            if i >= len(commands):
                continue
            label, _, selected = commands[i]
            limit = 126 if vertical else (130 if i == 0 else 86)
            text = self.fontMetrics().elidedText(label, Qt.TextElideMode.ElideRight, limit)
            button.set_label(text)
            button.setToolTip(label)
            button.setFixedWidth(148 if vertical else min(limit + 24, max(
                80, self.fontMetrics().horizontalAdvance(text) + 32)))
            _send(button._handle, 0xF4, int(selected), True)  # BM_SETSTYLE
        self.show()

    def _activate(self, index):
        if index < len(self.actions):
            self.actions[index]()

    def device_rect(self):
        button = self.buttons[0]
        return QRect(button.mapTo(self.dock.window, button.rect().topLeft()), button.size())

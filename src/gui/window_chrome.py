"""The app draws its own window frame.

The main window is frameless: the operating system paints no title bar next to
the app's surfaces, so the window's edge *is* the app's edge on macOS, Windows
and Linux alike. Everything the native frame used to provide is done here:

* **Window buttons** — close / minimize / zoom, drawn from the app's palette
  and floated in the window's top-left corner, where a title bar puts them.
  They stay above the page content, so they are visible on every page.
* **Rounded corners** — the window is clipped to a rounded rect
  (``rounded_region``), and the clip is dropped while maximized or full screen.

The corners are the one place where this cannot be done portably: a rounding
radius belongs to the window *frame*, a frameless window has none, and Qt
exposes no API for it. So the OS is asked first, through
``src/gui/native_corners.py`` — macOS clips the content view's layer (an
antialiased edge, and the native drop shadow survives) and Windows 11 rounds
through ``DwmSetWindowAttribute`` — and the mask below is the fallback for
everything else (Linux, Windows 10, a platform call that fails). The mask is
exact in shape but 1-bit, so that edge stays hard.
* **Moving** — the shared header drags the window; a double click zooms it.
* **Resizing** — the window edges and corners resize it, with the matching
  cursor. ``startSystemResize`` is tried first so the platform keeps its own
  resize loop where it has one; otherwise the geometry is driven directly.

The visible chrome (caption buttons, window name, version label, bug button and
the frosted top strip) is drawn by ``src/gui/qml/window_chrome.qml``; this
module keeps the window-level behavior and feeds the view through
:class:`ChromeController`. Nothing here talks to a platform API: the same code
path runs on every OS.

The surface that sits in the top-left corner must leave room for the buttons —
the header through ``LiquidNavBar.set_leading_inset``.
"""
# QML-MIGRATION (host to be rewritten): content is QML; the QtWidgets host/chrome -> QtQuick/QML. See docs/QML_MIGRATION.md.

import math
import platform
import sys
import time

from PySide6.QtCore import (
    Property,
    QEvent,
    QObject,
    QPoint,
    QRect,
    Qt,
    QTimer,
    Signal,
    Slot,
)
from PySide6.QtGui import QCursor, QGuiApplication, QPainter, QPolygon, QRegion
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractItemView,
    QAbstractSlider,
    QApplication,
    QComboBox,
    QLineEdit,
    QScrollBar,
    QTabBar,
    QWidget,
)
from shiboken6 import isValid as _qt_is_valid

from awesomeui.liquid.controls import blurred_backdrop
from src.gui import native_corners
from src.gui.qml_support import QmlIcons, ThemedIconProvider, qml_url, theme_palette
from src.gui.theme import ColorThemeManager
from src.version import display_version


def _macos_corner_radius_override() -> int | None:
    """Read the user's global corner-radius override (NSConvolutionOverride1)."""
    try:
        import subprocess
        out = subprocess.check_output(
            ["defaults", "read", "-g", "NSConvolutionOverride1"],
            stderr=subprocess.DEVNULL, text=True, timeout=2,
        ).strip()
        return int(round(float(out)))
    except Exception:
        return None


def _macos_major_version() -> int:
    try:
        ver = platform.mac_ver()[0]
        return int(ver.split(".")[0]) if ver else 0
    except Exception:
        return 0


def system_corner_radius() -> int:
    """Corner radius taken from the OS instead of a hardcoded constant."""
    if sys.platform == "darwin":
        override = _macos_corner_radius_override()
        if override is not None:
            return override
        # macOS 26 (Tahoe) ships a larger radius for plain windows.
        return 16 if _macos_major_version() >= 26 else 10
    if sys.platform == "win32":
        try:
            build = int(platform.version().split(".")[2])
        except (ValueError, IndexError, AttributeError):
            build = 0
        # Windows 11 rounds window corners (8px); Windows 10 does not.
        return 8 if build >= 22000 else 0
    return 10


#: Radius of the window's corners (masked out of the rectangle).
CORNER_RADIUS = system_corner_radius()

#: Points per corner in the mask. ``QPainterPath.toFillPolygon`` flattens a
#: 10px arc to four vertices, which reads as a chamfer; sampling the arc
#: ourselves keeps every step well under a pixel.
CORNER_STEPS = 10

#: How close to an edge the pointer has to be to resize (px).
RESIZE_MARGIN = 5

#: Buttons style. ``"mac"`` = macOS traffic lights top-left (cocoa only);
#: ``"flat"`` = the desktop's own caption-button look — right-aligned flat
#: buttons with glyphs on Windows and Linux, where every native title bar
#: puts close in the top-right corner.
CHROME_STYLE = ("mac" if QGuiApplication.platformName() == "cocoa" else "flat")

#: Flat style (the OS caption buttons): Windows 11 title-bar metrics.
FLAT_BUTTON_W = 44
FLAT_BUTTON_H = 32
FLAT_GAP = 0
FLAT_EDGE_INSET = 8
CONTROLS_RIGHT = CHROME_STYLE != "mac"

#: The native caption-button hover: close lights up red (Windows convention).
_CLOSE_HOVER_COLOR = "#e81123"

#: Traffic-light buttons (mac style): diameter, gap and where the group starts.
#: The buttons sit high in the header's reserved band, not centred in it; the
#: header's own content begins at ``TOP_MARGIN`` (44px), well below them.
if sys.platform == "darwin" and _macos_major_version() >= 26:
    BUTTON_SIZE = 14  # macOS 26 (Tahoe) traffic-light diameter
    BUTTON_GAP = 9    # Tahoe center-to-center spacing
else:
    BUTTON_SIZE = 12  # pre-Tahoe traffic-light diameter
    BUTTON_GAP = 8
CONTROLS_LEFT = 12
CONTROLS_TOP = 6

#: "Report a bug" button placed next to the version label.
BUG_BUTTON_SIZE = 18 if not CONTROLS_RIGHT else 20
BUG_BUTTON_GAP = 8

_CONTROLS_WIDTH = (3 * BUTTON_SIZE + 2 * BUTTON_GAP) if not CONTROLS_RIGHT else 3 * FLAT_BUTTON_W

#: Left space a top surface has to reserve for the window controls.
CONTROLS_INSET = (CONTROLS_LEFT + _CONTROLS_WIDTH + 8
                  if not CONTROLS_RIGHT else 76)

#: Right space a top surface reserves for the flat caption buttons.
CONTROLS_TRAILING_INSET = (FLAT_EDGE_INSET + 3 * FLAT_BUTTON_W + 8
                           if CONTROLS_RIGHT else 0)

#: Space the version label keeps from the window edge on its side.
VERSION_RIGHT_INSET = 16

#: Room a page that starts at the window's top edge reserves for the buttons
#: (the home page has no shared header, so it pads its own content instead).
CONTENT_TOP_INSET = 34

#: The blank strip across the window's top that drags it, whatever page is
#: showing. Buttons and inputs inside it keep their own behaviour.
DRAG_STRIP_HEIGHT = 42

#: Pointer travel before a press becomes a window drag (px).
#: ``QApplication.startDragDistance()`` is 10 px: the window stood still for
#: the first 10 px of every drag and then jumped by that amount when the
#: gesture finally started. Two pixels keep clicks and double clicks intact
#: without a visible lag.
_DRAG_START_PX = 2

#: Minimum interval between manual ``window.move()`` calls during a drag (s).
#: On Windows, flooding the compositor with move() calls on every mouse event
#: makes the window stutter; 60 fps matches the typical refresh rate. Linux's
#: compositor smooths this out, which is why the regression is Windows-only.
_DRAG_THROTTLE_SEC = 0.016

#: Backdrop downscale for the title strip; the upscale in QML is the blur
#: (same trick as the floating dock).
_STRIP_BLUR_FACTOR = 8

#: How long a backdrop grab mutes further invalidation. The grab repaints the
#: page, whose Paint events must not re-arm the strip, or it repaints forever.
_STRIP_GRAB_MUTE_SEC = 0.03

#: The widgets whose press stays a click, never a window drag.
_INTERACTIVE = (QAbstractButton, QAbstractSlider, QLineEdit, QAbstractItemView,
                QComboBox, QTabBar)

_CLOSE_COLOR = "#ff5f57"
_MINIMIZE_COLOR = "#febc2e"
_ZOOM_COLOR = "#28c840"
_INACTIVE_COLOR = "#4d4d4d"

#: How often the edge cursor is refreshed. Polling the pointer instead of
#: turning on mouse tracking for the whole widget tree keeps the app's mouse
#: overhead where it was — but the cursor still follows the window edges over
#: every page.
_CURSOR_POLL_MS = 120


def _top_level(widget):
    """The window *widget* belongs to.

    ``QWidget.window()`` cannot be used here: several pages keep their own
    ``self.window`` reference, which shadows the Qt method on the wrapped
    widget. Walking the parent chain avoids that collision.
    """
    while widget is not None:
        parent = widget.parentWidget()
        if parent is None:
            return widget
        widget = parent
    return None


def rounded_region(rect: QRect, radius: int = CORNER_RADIUS,
                   steps: int = CORNER_STEPS) -> QRegion:
    """A :class:`QRegion` of *rect* with its corners cut along a real arc.

    ``QWidget.setMask`` takes a 1-bit region, so there is no antialiasing to be
    had — but the shape itself must follow the arc: a ``QPainterPath``
    flattened by Qt turns a 10px corner into a four-vertex chamfer, which is
    the difference between "rounded" and "cut". The arc is sampled here
    instead, one vertex every few degrees.

    True native rounding (antialiased, with the window shadow) is not reachable
    from Qt: the radius belongs to the window frame a frameless window does not
    have. See the module docstring.
    """
    left, top = rect.left(), rect.top()
    right, bottom = rect.right(), rect.bottom()
    r = max(0.0, min(float(radius), rect.width() / 2.0, rect.height() / 2.0))
    if r <= 0:
        return QRegion(rect)
    corners = (
        (left + r, top + r, 180.0, 270.0),      # top-left
        (right - r, top + r, 270.0, 360.0),     # top-right
        (right - r, bottom - r, 0.0, 90.0),     # bottom-right
        (left + r, bottom - r, 90.0, 180.0),    # bottom-left
    )
    points = []
    for cx, cy, start, end in corners:
        for step in range(steps + 1):
            angle = math.radians(start + (end - start) * step / steps)
            points.append(QPoint(round(cx + r * math.cos(angle)),
                                 round(cy + r * math.sin(angle))))
    return QRegion(QPolygon(points))


def cursor_for_edges(edges) -> Qt.CursorShape | None:
    """The resize cursor for a set of ``Qt.Edges`` (None when not on an edge)."""
    if not edges:
        return None
    left = bool(edges & Qt.Edge.LeftEdge)
    right = bool(edges & Qt.Edge.RightEdge)
    top = bool(edges & Qt.Edge.TopEdge)
    bottom = bool(edges & Qt.Edge.BottomEdge)
    if left:
        return Qt.CursorShape.SizeFDiagCursor if top else \
            Qt.CursorShape.SizeBDiagCursor if bottom else \
            Qt.CursorShape.SizeHorCursor
    if right:
        return Qt.CursorShape.SizeBDiagCursor if top else \
            Qt.CursorShape.SizeFDiagCursor if bottom else \
            Qt.CursorShape.SizeHorCursor
    if top or bottom:
        return Qt.CursorShape.SizeVerCursor
    return None


class _TitleStripBackdrop(QWidget):
    """The frosted read of the page under the QML title strip.

    QML cannot sample the widget stack below it, and handing it the image
    through an image provider put the read a frame behind the content. A plain
    widget under the QML overlay paints it in its own paintEvent instead, in
    the same paint pass as the content it blurs — exactly like the floating
    dock's frost. The QML strip draws only the tint on top.
    """

    def __init__(self, chrome: "WindowChrome", parent):
        super().__init__(parent)
        self._chrome = chrome
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)

    def paintEvent(self, event):
        self._chrome._paint_strip_backdrop(self)


class ChromeController(QObject):
    """QML-facing state of the window chrome (see ``window_chrome.qml``)."""

    changed = Signal()

    def __init__(self, chrome: "WindowChrome"):
        super().__init__(chrome)
        self._chrome = chrome
        self._compact = False
        self._header_names_page = False
        self._active = False
        self._window_title = ""
        self._version_text = display_version()
        self._bug_icon = ""

    # ---- constants -------------------------------------------------------

    @Property(bool, constant=True)
    def flat(self):
        return CONTROLS_RIGHT

    @Property(bool, constant=True)
    def controlsRight(self):
        return CONTROLS_RIGHT

    @Property(int, constant=True)
    def buttonSize(self):
        return BUTTON_SIZE

    @Property(int, constant=True)
    def buttonGap(self):
        return BUTTON_GAP

    @Property(int, constant=True)
    def flatButtonWidth(self):
        return FLAT_BUTTON_W

    @Property(int, constant=True)
    def flatButtonHeight(self):
        return FLAT_BUTTON_H

    @Property(int, constant=True)
    def edgeInset(self):
        return FLAT_EDGE_INSET

    @Property(str, constant=True)
    def closeColor(self):
        return _CLOSE_COLOR

    @Property(str, constant=True)
    def minimizeColor(self):
        return _MINIMIZE_COLOR

    @Property(str, constant=True)
    def zoomColor(self):
        return _ZOOM_COLOR

    @Property(str, constant=True)
    def inactiveColor(self):
        return _INACTIVE_COLOR

    @Property(str, constant=True)
    def closeHoverColor(self):
        return _CLOSE_HOVER_COLOR

    # ---- live state ------------------------------------------------------

    @Property(bool, notify=changed)
    def compact(self):
        return self._compact

    @Property(bool, notify=changed)
    def headerNamesPage(self):
        return self._header_names_page

    @Property(bool, notify=changed)
    def active(self):
        return self._active

    @Property(str, notify=changed)
    def windowTitle(self):
        return self._window_title

    @Property(str, notify=changed)
    def versionText(self):
        return self._version_text

    @Property(str, notify=changed)
    def bugIcon(self):
        return self._bug_icon

    def set_compact(self, value: bool) -> None:
        value = bool(value)
        if value != self._compact:
            self._compact = value
            self.changed.emit()

    def set_header_names_page(self, value: bool) -> None:
        value = bool(value)
        if value != self._header_names_page:
            self._header_names_page = value
            self.changed.emit()

    def set_active(self, value: bool) -> None:
        value = bool(value)
        if value != self._active:
            self._active = value
            self.changed.emit()

    def set_window_title(self, value: str) -> None:
        value = value or ""
        if value != self._window_title:
            self._window_title = value
            self.changed.emit()

    def set_bug_icon(self, value: str) -> None:
        value = value or ""
        if value != self._bug_icon:
            self._bug_icon = value
            self.changed.emit()

    # ---- actions ---------------------------------------------------------

    @Slot(float, float)
    def press(self, x: float, y: float) -> None:
        self._chrome.press_strip(QPoint(round(x), round(y)))

    @Slot(float, float)
    def drag(self, x: float, y: float) -> None:
        self._chrome.drag_strip(QPoint(round(x), round(y)))

    @Slot()
    def release(self) -> None:
        self._chrome.release_strip()

    @Slot(float, float)
    def doubleClick(self, x: float, y: float) -> None:
        self._chrome.double_click_strip()

    @Slot()
    def closeWindow(self) -> None:
        self._chrome._window.close()

    @Slot()
    def minimizeWindow(self) -> None:
        self._chrome._window.showMinimized()

    @Slot()
    def zoomWindow(self) -> None:
        window_controls_zoom(self._chrome._window)

    @Slot()
    def openBugReport(self) -> None:
        self._chrome._open_bug_report()


def window_controls_zoom(window):
    """Toggle the window between zoomed and normal.

    The chrome implements the zoom itself (see ``WindowChrome.toggle_zoom``),
    so a frameless window never covers the taskbar on Windows and behaves the
    same on every desktop. A window without chrome falls back to the platform.
    """
    chrome = getattr(window, "window_chrome", None)
    if isinstance(chrome, WindowChrome):
        chrome.toggle_zoom()
    elif window.isMaximized():
        window.showNormal()
    else:
        window.showMaximized()


class WindowChrome(QObject):
    """Frameless chrome for one top-level window.

    *header* is the surface the window can be dragged by; it also gets the
    button room reserved.
    """

    def __init__(self, window, header=None, pages=()):
        super().__init__(window)
        self._window = window
        self._torn_down = False
        self._header = header
        self._resize_grab = None
        self._move_grab = None
        self._move_dragging = False
        self._system_move_active = False
        self._drag_start_local = None
        self._last_manual_move = 0.0
        self._cursor_widget = None
        self._cursor_backup = None
        self._zoomed = False
        self._pre_zoom_geometry = None
        # Floating glass surfaces that frost the content under them (the
        # dock). Each exposes ``blur_zone()`` and ``invalidate_backdrop()``.
        self._blurred_overlays = []
        # The title strip's frosted read of the page (see _paint_strip_backdrop).
        self._strip_image = None
        self._strip_dirty = True
        self._strip_grabbing = False
        self._strip_mute_until = 0.0

        flags = window.windowFlags()
        window.setWindowFlags(flags | Qt.WindowType.FramelessWindowHint)
        # macOS has to be told before the native window exists that it may show
        # through the corners (see native_corners).
        native_corners.prepare_window(window)

        self._controller = ChromeController(self)
        self._overlay = QQuickWidget(window)
        self._strip_widget = _TitleStripBackdrop(self, window)
        # The QML view references the controller through its context. Keep the
        # controller under the view so it is destroyed AFTER the QML engine:
        # a controller that dies first turns every binding into
        # "Cannot read property ... of null" during teardown.
        self._controller.setParent(self._overlay)
        self._overlay.setObjectName("windowChrome")
        self._overlay.setResizeMode(QQuickWidget.ResizeMode.SizeRootObjectToView)
        self._overlay.setClearColor(Qt.GlobalColor.transparent)
        self._overlay.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._overlay.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        # Required for a transparent QQuickWidget to composite correctly over
        # the widget below it (Qt docs); without it the overlay leaves stale
        # trails behind the caption buttons while the window moves.
        self._overlay.setAttribute(Qt.WidgetAttribute.WA_AlwaysStackOnTop, True)
        self._overlay.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        engine = self._overlay.engine()
        engine.addImageProvider("gnicon", ThemedIconProvider())
        context = engine.rootContext()
        context.setContextProperty("chromeController", self._controller)
        context.setContextProperty("themePalette", theme_palette())
        context.setContextProperty("qmlIcons", QmlIcons(self._overlay))
        self._overlay.setSource(qml_url("window_chrome.qml"))

        ColorThemeManager.instance().theme_changed.connect(self._retheme)

        if header is not None and hasattr(header, "set_leading_inset"):
            header.set_leading_inset(0 if CONTROLS_RIGHT else CONTROLS_INSET)
        if header is not None and hasattr(header, "set_trailing_inset"):
            header.set_trailing_inset(CONTROLS_TRAILING_INSET)
        # The shared header is a QML item here, not a QWidget, so its visibility
        # changes never reach the widget Show/Hide path in eventFilter. Follow
        # the item itself: the title strip must stand down as soon as a page
        # names itself, not whenever a later overlay makes _keep_raised relayout.
        header_item = getattr(header, "item", None)
        if header_item is not None and hasattr(header_item, "visibleChanged"):
            header_item.visibleChanged.connect(self._sync_title)
        for page in pages:
            # Pages without the shared header reach the window's top edge, so
            # they make room for the buttons themselves.
            if hasattr(page, "set_top_inset"):
                page.set_top_inset(CONTENT_TOP_INSET)

        window.installEventFilter(self)
        window.destroyed.connect(self._on_window_destroyed)
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)
            if hasattr(app, "aboutToQuit"):
                app.aboutToQuit.connect(self.teardown)

        # The edge cursor follows the pointer over every page without turning
        # on mouse tracking across the widget tree.
        self._cursor_timer = QTimer(self)
        self._cursor_timer.setInterval(_CURSOR_POLL_MS)
        self._cursor_timer.timeout.connect(self._poll_cursor)
        self._cursor_timer.start()

        self._retheme_bug_icon()
        self._relayout()

    # ---- lifetime --------------------------------------------------------

    def _window_alive(self) -> bool:
        """False once the window's C++ object is gone (app teardown).

        Qt deletes the window while the QML scene is still being torn down,
        and the QML ``visibleChanged`` signal then calls back into
        ``_sync_title``. Touching the dead wrapper raises
        ``RuntimeError: Internal C++ object (MainWindow) already deleted``.
        """
        if self._torn_down or self._window is None:
            return False
        return _qt_is_valid(self._window)

    def _on_window_destroyed(self, *_args) -> None:
        # Runs inside ~QObject: only mark the chrome dead, never touch the
        # window or the app from here.
        self._torn_down = True
        timer = getattr(self, "_cursor_timer", None)
        if timer is not None:
            try:
                timer.stop()
            except RuntimeError:
                pass

    def teardown(self) -> None:
        """Detach from the app and the window before Qt tears them down."""
        if self._torn_down:
            return
        self._torn_down = True
        timer = getattr(self, "_cursor_timer", None)
        if timer is not None:
            timer.stop()
        app = QApplication.instance()
        if app is not None:
            try:
                app.removeEventFilter(self)
            except RuntimeError:
                pass
        try:
            self._window.removeEventFilter(self)
        except RuntimeError:
            pass
        header_item = getattr(self._header, "item", None)
        if header_item is not None:
            try:
                header_item.visibleChanged.disconnect(self._sync_title)
            except (RuntimeError, TypeError):
                pass
        try:
            ColorThemeManager.instance().theme_changed.disconnect(self._retheme)
        except (RuntimeError, TypeError):
            pass

    # ---- QML chrome ------------------------------------------------------

    def _open_bug_report(self):
        from src.gui.dialogs.bug_report_dialog import BugReportDialog
        BugReportDialog(self._window).exec()

    def _retheme_bug_icon(self):
        color = ColorThemeManager.instance().colors.text_secondary
        self._controller.set_bug_icon(
            QmlIcons(self._overlay).url(":/icon/bug.svg", color, BUG_BUTTON_SIZE))

    # ---- zoom ------------------------------------------------------------

    def toggle_zoom(self):
        """Fill the screen's work area, or go back to the previous geometry.

        Deliberately not ``showMaximized``: a maximized frameless window covers
        the taskbar on Windows, and a native maximize also re-creates the
        window's decorations on some desktops. Filling the available geometry
        is the same thing on every OS.
        """
        if not self._window_alive():
            return
        window = self._window
        if self._zoomed:
            self._zoomed = False
            if self._pre_zoom_geometry is not None:
                window.setGeometry(self._pre_zoom_geometry)
            self._apply_shape()
            return
        screen = window.screen()
        area = screen.availableGeometry() if screen is not None else None
        if area is None:
            window.showMaximized()
            return
        self._pre_zoom_geometry = window.geometry()
        self._zoomed = True
        window.setGeometry(area)
        self._apply_shape()

    # ---- window events ---------------------------------------------------

    def _chrome_surface(self, watched) -> bool:
        """True for widgets this chrome owns (never part of the backdrop grab)."""
        return watched is self._window or watched is self._overlay

    def register_blurred_overlay(self, widget):
        """Keep a floating glass surface's blurred backdrop in sync.

        The surface exposes ``blur_zone()`` (its rect in window coordinates)
        and ``invalidate_backdrop()``. A repaint underneath it makes the
        blurred read stale exactly like a repaint under the title strip, so it
        is invalidated from the same Paint-event watch instead of running a
        second app-level filter of its own.
        """
        if widget not in self._blurred_overlays:
            self._blurred_overlays.append(widget)

    def _invalidate_overlays(self, watched, rect):
        """Re-frost every registered overlay that *rect* (window coords) hits."""
        for overlay in tuple(self._blurred_overlays):
            if overlay is watched or overlay.isAncestorOf(watched):
                # The overlay's own paint never appears in its backdrop (the
                # grab takes the central widget alone), so it cannot stale it.
                continue
            if rect.intersects(overlay.blur_zone()):
                overlay.invalidate_backdrop()

    def eventFilter(self, watched, event):
        if self._torn_down:
            return False
        if watched is self._window:
            if not self._window_alive():
                return False
            etype = event.type()
            if etype == QEvent.Type.WindowTitleChange:
                self._controller.set_window_title(self._window.windowTitle())
                self._relayout()
            elif etype in (QEvent.Type.Resize, QEvent.Type.Show,
                           QEvent.Type.WindowStateChange):
                self._relayout()
            elif etype in (QEvent.Type.ActivationChange,
                           QEvent.Type.WindowActivate,
                           QEvent.Type.WindowDeactivate):
                # The frameless chrome (traffic lights / caption buttons) derives
                # its colour from isActiveWindow(); repaint immediately on an
                # activation change instead of waiting for a hover-triggered
                # repaint, so the accent greys out right away.
                self._controller.set_active(self._window.isActiveWindow())
            return False
        if not isinstance(watched, QWidget):
            return False
        etype = event.type()
        # Gate on the event type BEFORE the _top_level() parent-chain walk:
        # the app-level filter sees every event of every object (~15k/s), and
        # only these five types are handled. This alone was ~10% of a
        # hover-storm profile.
        if etype not in (QEvent.Type.Paint, QEvent.Type.MouseButtonPress,
                         QEvent.Type.MouseMove, QEvent.Type.MouseButtonRelease,
                         QEvent.Type.MouseButtonDblClick,
                         QEvent.Type.Show, QEvent.Type.Hide,
                         QEvent.Type.ShowToParent, QEvent.Type.HideToParent):
            return False
        if _top_level(watched) is not self._window:
            return False
        if not self._window_alive():
            return False
        # A child widget gets ShowToParent/HideToParent, not Show/Hide — the
        # header is hidden and shown by the page switch, so both kinds count.
        if watched is self._header and etype in (
                QEvent.Type.Show, QEvent.Type.ShowToParent,
                QEvent.Type.Hide, QEvent.Type.HideToParent):
            self._sync_title()
            return False
        if etype == QEvent.Type.Paint and not self._chrome_surface(watched):
            # Whatever repaints inside the strip makes the blurred backdrop
            # stale (a page redraw, a drawer sliding under it, a popup) — one
            # extra strip-sized grab per frame at most, coalesced by update().
            # Chrome-owned widgets are excluded: they never appear in the
            # backdrop (the grab takes the central widget alone), so their
            # paints cannot make it stale. The event's rect is the DIRTY
            # region: testing the widget's full rect instead re-armed the
            # strip for every repaint anywhere in the shell (its rect always
            # starts at y=0), e.g. under the bottom hover overlay.
            rect = event.rect().translated(
                watched.mapTo(self._window, watched.rect().topLeft()))
            self._invalidate_overlays(watched, rect)
            if rect.intersects(
                    QRect(0, 0, self._overlay.width(), DRAG_STRIP_HEIGHT)):
                self._invalidate_strip_backdrop()
        if watched is self._overlay:
            # The QML chrome owns its own pointer gestures (drag strip, caption
            # buttons); the generic widget path below must not double-handle.
            return False
        if etype == QEvent.Type.MouseButtonPress:
            return self._press(watched, event)
        if etype == QEvent.Type.MouseMove:
            return self._move(watched, event)
        if etype == QEvent.Type.MouseButtonRelease:
            self._resize_grab = None
            self._move_grab = None
            self._move_dragging = False
            self._invalidate_strip_backdrop()
            return False
        if etype == QEvent.Type.MouseButtonDblClick:
            if event.button() == Qt.MouseButton.LeftButton and \
                    self._is_drag_target(watched, self._local(watched, event)):
                window_controls_zoom(self._window)
                return True
        return False

    def _relayout(self):
        """Re-place the QML chrome and re-cut the window's rounded corners."""
        if not self._window_alive():
            return
        if not _qt_is_valid(self._overlay) or not _qt_is_valid(self._strip_widget):
            return
        window = self._window
        header = self._header
        header_names_page = header is not None and header.isVisible()
        self._controller.set_header_names_page(header_names_page)
        self._controller.set_active(window.isActiveWindow())
        self._controller.set_window_title(window.windowTitle())
        self._controller.set_compact(header_names_page)
        if header_names_page:
            self._strip_widget.hide()
            if CONTROLS_RIGHT:
                self._overlay.setGeometry(
                    max(0, window.width() - 3 * FLAT_BUTTON_W - FLAT_EDGE_INSET),
                    FLAT_EDGE_INSET, 3 * FLAT_BUTTON_W, FLAT_BUTTON_H)
            else:
                self._overlay.setGeometry(
                    CONTROLS_LEFT, CONTROLS_TOP,
                    3 * BUTTON_SIZE + 2 * BUTTON_GAP, BUTTON_SIZE)
        else:
            self._strip_widget.setGeometry(
                0, 0, window.width(), DRAG_STRIP_HEIGHT)
            self._strip_widget.show()
            self._overlay.setGeometry(0, 0, window.width(), DRAG_STRIP_HEIGHT)
        self._strip_widget.raise_()
        self._overlay.raise_()
        self._invalidate_strip_backdrop(force=True)
        self._apply_shape()

    def _sync_title(self):
        """The shared header took over (or gave back) the top strip."""
        self._relayout()

    def _retheme(self):
        if not self._window_alive() or not _qt_is_valid(self._overlay):
            return
        context = self._overlay.engine().rootContext()
        context.setContextProperty("themePalette", theme_palette())
        self._retheme_bug_icon()
        self._relayout()

    # ---- title strip backdrop --------------------------------------------

    def _gesture_active(self) -> bool:
        """True while the OS or the fallback owns a move/resize gesture."""
        return (self._system_move_active or self._move_dragging
                or self._resize_grab is not None)

    def _invalidate_strip_backdrop(self, force: bool = False):
        """Mark the strip's frosted read stale and repaint the overlay.

        A repaint anywhere in the strip makes the read stale (a page redraw, a
        drawer sliding under it), exactly like the dock's frost. It is rebuilt
        synchronously in the overlay's paintEvent, so the read is never a
        frame behind the content; the short mute keeps the grab's own repaints
        from re-arming it forever.
        """
        if self._torn_down or not self._window_alive() or \
                self._strip_grabbing or self._controller.compact:
            return
        if not force and time.monotonic() < self._strip_mute_until:
            return
        self._strip_dirty = True
        self._strip_widget.update()

    def _paint_strip_backdrop(self, widget):
        """Draw the blurred page under the strip before the QML scene paints."""
        if self._controller.compact or self._gesture_active():
            return
        if self._strip_dirty:
            self._rebuild_strip_backdrop()
        image = self._strip_image
        if image is None or image.isNull():
            return
        painter = QPainter(widget)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        painter.drawImage(QRect(0, 0, widget.width(), DRAG_STRIP_HEIGHT), image)
        painter.end()

    def _rebuild_strip_backdrop(self):
        """Blur a fresh grab of the page content under the strip."""
        self._strip_dirty = False
        width = self._overlay.width()
        height = DRAG_STRIP_HEIGHT
        shell = self._window.centralWidget()
        self._strip_image = None
        if shell is None or width < 8 or height < 4:
            return
        self._strip_grabbing = True
        try:
            self._strip_image = blurred_backdrop(
                shell, QRect(0, 0, width, height), _STRIP_BLUR_FACTOR)
        finally:
            self._strip_grabbing = False
            self._strip_mute_until = time.monotonic() + _STRIP_GRAB_MUTE_SEC

    def _apply_shape(self):
        window = self._window
        if self._zoomed or window.isMaximized() or window.isFullScreen():
            native_corners.clear(window)
            if window.mask():
                window.clearMask()
            return
        # Ask the OS first: its clip is antialiased and keeps the window's drop
        # shadow, which a 1-bit mask can never do. Only macOS and Windows 11
        # answer, and on Windows 10 the call fails — then the mask takes over.
        if native_corners.apply(window, CORNER_RADIUS):
            if window.mask():
                window.clearMask()
            return
        rect = window.rect()
        if rect.width() <= 0 or rect.height() <= 0:
            return
        # A region counts a pixel as inside when its *centre* is, so the shape
        # has to reach one pixel past the window or the last row and column
        # would be clipped away (Qt clamps the mask to the widget anyway).
        window.setMask(rounded_region(rect.adjusted(0, 0, 1, 1)))

    # ---- pointer ---------------------------------------------------------

    def _local(self, widget, event) -> QPoint:
        return widget.mapTo(self._window, event.position().toPoint())

    def _edges_at(self, point: QPoint):
        rect = self._window.rect()
        if not rect.contains(point):
            return Qt.Edges()
        edges = Qt.Edges()
        if point.x() <= RESIZE_MARGIN:
            edges |= Qt.Edge.LeftEdge
        elif point.x() >= rect.width() - 1 - RESIZE_MARGIN:
            edges |= Qt.Edge.RightEdge
        if point.y() <= RESIZE_MARGIN:
            edges |= Qt.Edge.TopEdge
        elif point.y() >= rect.height() - 1 - RESIZE_MARGIN:
            edges |= Qt.Edge.BottomEdge
        return edges

    def press_strip(self, point: QPoint):
        """A press on the QML drag strip (window coordinates)."""
        if not self._window_alive():
            return
        # A press always begins a new gesture. A release outside the window
        # never reaches this filter, so a stale grab has to be dropped here or
        # the next move would keep dragging from the old anchor.
        self._resize_grab = None
        self._move_grab = None
        self._move_dragging = False
        self._drag_start_local = None
        self._last_manual_move = 0.0
        if self._zoomed or self._window.isMaximized() or \
                self._window.isFullScreen():
            return
        edges = self._edges_at(point)
        if edges:
            if not self._request_system_resize(edges):
                self._resize_grab = (edges, QCursor.pos(),
                                     self._window.geometry())
            return
        self._move_grab = (QCursor.pos(), self._window.pos())
        self._drag_start_local = point
        self._move_dragging = False

    def drag_strip(self, local_point: QPoint | None = None):
        if self._resize_grab is not None:
            self._resize(QCursor.pos())
            return
        if self._move_grab is not None:
            self._drag_cursor(local_point)

    def release_strip(self):
        self._resize_grab = None
        self._move_grab = None
        self._move_dragging = False
        self._drag_start_local = None
        self._system_move_active = False
        self._last_manual_move = 0.0
        self._invalidate_strip_backdrop()

    def double_click_strip(self):
        if self._window_alive():
            window_controls_zoom(self._window)

    def _press(self, watched, event):
        # A press always begins a new gesture. A release outside the window
        # never reaches this filter, so a stale grab has to be dropped here or
        # the next move would keep dragging from the old anchor.
        self._resize_grab = None
        self._move_grab = None
        self._move_dragging = False
        self._drag_start_local = None
        self._last_manual_move = 0.0
        if event.button() != Qt.MouseButton.LeftButton:
            return False
        if self._zoomed or self._window.isMaximized() or \
                self._window.isFullScreen():
            return False
        if isinstance(watched, QScrollBar):
            return False  # the scrollbar owns its edge strip
        point = self._local(watched, event)
        edges = self._edges_at(point)
        if edges:
            if not self._request_system_resize(edges):
                self._resize_grab = (edges, event.globalPosition().toPoint(),
                                     self._window.geometry())
            return True
        if self._is_drag_target(watched, point):
            self._move_grab = (event.globalPosition().toPoint(),
                               self._window.pos())
            self._move_dragging = False
        return False

    def _request_system_move(self) -> bool:
        """Let the platform move the window; False when it has no such loop.

        ``startSystemMove`` hands the drag to the window manager, which is what
        keeps snapping and edge docking working. Not every platform plugin
        implements it (this macOS box returns False), so the caller always has
        the manual fallback.
        """
        handle = self._window.windowHandle()
        return bool(handle is not None and handle.startSystemMove())

    def _request_system_resize(self, edges) -> bool:
        """Let the platform resize the window (see ``_request_system_move``)."""
        handle = self._window.windowHandle()
        return bool(handle is not None and handle.startSystemResize(edges))

    def _begin_system_move(self) -> bool:
        """Hand the active drag to the OS without fighting its move loop.

        Where ``startSystemMove`` runs a native modal loop, Qt can still deliver
        QML mouse-move events to the drag strip while that loop is active. With
        ``_move_grab`` still set, every re-entrant ``drag_strip`` call would
        also run ``window.move()`` to the manual offset at the same time the OS
        moves the window natively — the two fight and the window stutters.
        Clearing the grab *before* the call makes those callbacks no-ops; if
        the platform has no system move, the grab is restored for the manual
        fallback.
        """
        grab = self._move_grab
        self._move_grab = None
        self._move_dragging = False
        self._system_move_active = True
        try:
            if self._request_system_move():
                return True
        finally:
            self._system_move_active = False
        self._move_grab = grab
        self._move_dragging = True
        return False

    def _move(self, watched, event):
        if self._resize_grab is not None:
            self._resize(event.globalPosition().toPoint())
            return True
        if self._move_grab is not None:
            return self._drag(event)
        return False

    def _drag(self, event):
        if not (event.buttons() & Qt.MouseButton.LeftButton):
            self._move_grab = None
            self._move_dragging = False
            self._last_manual_move = 0.0
            return False
        start_global, start_pos = self._move_grab
        delta = event.globalPosition().toPoint() - start_global
        if not self._move_dragging:
            if delta.manhattanLength() < _DRAG_START_PX:
                return False
            self._move_dragging = True
            if self._begin_system_move():
                return True
        now = time.monotonic()
        if now - self._last_manual_move < _DRAG_THROTTLE_SEC:
            return True
        target = start_pos + delta
        if target == self._window.pos():
            return True
        self._last_manual_move = now
        self._window.move(target)
        return True

    def _drag_cursor(self, local_point: QPoint | None = None):
        """Manual window drag for the QML strip (it has no QMouseEvent).

        *local_point* is the QML mouse position in overlay coordinates, passed
        through from ``ChromeController.drag``. Using it instead of polling
        ``QCursor.pos()`` keeps the delta in sync with the QML event stream and
        avoids an extra round-trip to the cursor on every event.

        Manual ``window.move()`` calls are throttled to ~60 fps: on Windows,
        flooding the DWM compositor with move() calls on every mouse event
        makes the window stutter. Linux's compositor smooths this out, which is
        why the regression is Windows-only. ``startSystemMove()`` is tried first
        so the OS handles the drag natively where it can.
        """
        if not (QApplication.mouseButtons() & Qt.MouseButton.LeftButton):
            self._move_grab = None
            self._move_dragging = False
            self._last_manual_move = 0.0
            return
        start_global, start_pos = self._move_grab
        if local_point is not None:
            # QML local coordinates are relative to the overlay, which moves
            # with the window. Computing the delta in local space keeps it
            # consistent regardless of where the window has moved to since the
            # press (mapToGlobal would otherwise be skewed by the move).
            start_local = self._drag_start_local
            if start_local is not None:
                delta = local_point - start_local
            else:
                delta = QCursor.pos() - start_global
        else:
            delta = QCursor.pos() - start_global
        if not self._move_dragging:
            if delta.manhattanLength() < _DRAG_START_PX:
                return
            self._move_dragging = True
            if self._begin_system_move():
                return
        now = time.monotonic()
        if now - self._last_manual_move < _DRAG_THROTTLE_SEC:
            return
        target = start_pos + delta
        if target == self._window.pos():
            return
        self._last_manual_move = now
        self._window.move(target)

    def _resize(self, current: QPoint):
        edges, start_global, start_geometry = self._resize_grab
        delta = current - start_global
        geometry = QRect(start_geometry)
        minimum = self._window.minimumSize()
        if edges & Qt.Edge.LeftEdge:
            left = min(geometry.left() + delta.x(),
                       geometry.right() - minimum.width() + 1)
            geometry.setLeft(left)
        elif edges & Qt.Edge.RightEdge:
            geometry.setRight(max(geometry.right() + delta.x(),
                                  geometry.left() + minimum.width() - 1))
        if edges & Qt.Edge.TopEdge:
            top = min(geometry.top() + delta.y(),
                      geometry.bottom() - minimum.height() + 1)
            geometry.setTop(top)
        elif edges & Qt.Edge.BottomEdge:
            geometry.setBottom(max(geometry.bottom() + delta.y(),
                                   geometry.top() + minimum.height() - 1))
        if geometry != self._window.geometry():
            self._window.setGeometry(geometry)

    def _is_drag_target(self, widget, point=None) -> bool:
        """True when a press here should move the window.

        Two places act as the title bar: the blank strip across the window's
        top (which is what the home page shows above its content, and what the
        header shows around its title) and the chrome surfaces themselves.
        Anything that accepts a press — a button, a scrollbar, an input — keeps
        it, so no control is ever swallowed by a drag.
        """
        strip = None
        if point is not None:
            strip = 0 <= widget.mapTo(self._window, point).y() <= DRAG_STRIP_HEIGHT
        if strip:
            # One seamless strip: the zone never splits on what happens to
            # sit under the pointer. Only a control that lives in the strip
            # itself keeps its press — the walk starts at the pressed widget
            # and stops at the first ancestor whose top edge falls below the
            # strip (pixels of such a control can never be in the strip). A
            # deep page container buried under interactive ancestors no
            # longer carves the zone into holes.
            walk = widget
            while walk is not None and walk is not self._window:
                if isinstance(walk, _INTERACTIVE):
                    return False
                if walk is not widget and \
                        walk.mapTo(self._window, walk.rect().topLeft()).y() > DRAG_STRIP_HEIGHT:
                    break
                walk = walk.parentWidget()
            return True
        if self._accepts_press(widget):
            return False
        return False

    def _accepts_press(self, widget) -> bool:
        """True when *widget* (or a parent below the window) handles clicks."""
        walk = widget
        while walk is not None and walk is not self._window:
            if isinstance(walk, _INTERACTIVE):
                return True
            walk = walk.parentWidget()
        return False

    # ---- edge cursor -----------------------------------------------------

    def _poll_cursor(self):
        if not self._window_alive():
            return
        window = self._window
        if not window.isVisible() or not window.isActiveWindow() or \
                self._zoomed or window.isMaximized() or window.isFullScreen() or \
                self._system_move_active or self._move_dragging or \
                self._resize_grab is not None or \
                QApplication.mouseButtons() != Qt.MouseButton.NoButton:
            return
        self._keep_raised()
        position = QCursor.pos()
        widget = QApplication.widgetAt(position)
        if widget is None or _top_level(widget) is not window:
            self._set_edge_cursor(None, None)
            return
        self._set_edge_cursor(widget, self._edges_at(window.mapFromGlobal(position)))

    def _set_edge_cursor(self, widget, edges):
        shape = cursor_for_edges(edges)
        if isinstance(widget, QScrollBar):
            widget, shape = None, None
        if self._cursor_widget is not None and \
                (self._cursor_widget is not widget or shape is None):
            self._restore_cursor()
        if widget is None or shape is None or self._cursor_widget is widget:
            return
        self._cursor_backup = widget.cursor()
        widget.setCursor(shape)
        self._cursor_widget = widget

    def _keep_raised(self):
        """Float the chrome over whatever the app stacks on the window.

        The liquid surfaces (drawers, dock, workspace panel, popups) are built
        after the chrome, so as window children they start ABOVE the buttons,
        the title and the version label — and their scroll bars can cross the
        top strip. The chrome is meant to stay visible in every mode (buttons
        are raised again on every relayout), so whenever the topmost window
        child is not one of ours, raise the chrome back over it. The check is
        cheap enough for the 120 ms cursor poll.
        """
        ours = (self._overlay,)
        for child in reversed(self._window.children()):
            if isinstance(child, QWidget):
                if child in ours:
                    return
                self._relayout()
                return

    def _restore_cursor(self):
        widget, backup = self._cursor_widget, self._cursor_backup
        self._cursor_widget = None
        self._cursor_backup = None
        if widget is None:
            return
        try:
            if backup is None:
                widget.unsetCursor()
            else:
                widget.setCursor(backup)
        except RuntimeError:
            pass  # the page was rebuilt while the pointer sat on its edge


def install_window_chrome(window, header=None, pages=(),
                          enabled: bool = True):
    """Give *window* the app's own frame instead of the OS one.

    Returns the :class:`WindowChrome` (or None when disabled). *header* is the
    surface that can drag the window (and that reserves room for the buttons);
    *pages* are the pages that reach the window's top edge and therefore pad
    their own content.
    """
    if not enabled:
        return None
    chrome = WindowChrome(window, header=header, pages=pages)
    # The free helpers (``window_controls_zoom``) find the chrome this way.
    window.window_chrome = chrome
    return chrome

"""Startup loading screen.

The main window is built synchronously, and the first moments after
``show()`` are busy (device check, first paint, lazy pages). This small
frameless window is put on screen before that work starts, so the user sees
"loading" instead of an empty desktop or a half-built interface.

It never takes focus or input: clicks pass through to whatever is below.
"""

from __future__ import annotations

import time

from PySide6.QtCore import QEasingCurve, QEvent, QPropertyAnimation, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QApplication, QWidget

WIDTH = 460
HEIGHT = 300
RADIUS = 20
PULSE_MS = 30
SETTLE_MS = 1200   # stays up this long after show() to cover the first busy frames
FADE_MS = 220
MIN_SHOW_MS = 800  # never flash shorter than this

# Waiting for the interface instead of a fixed timer: the window counts as
# ready when its first pages are built and the event loop is idle for
# QUIET_MS. A blocking task (device scan, page build) simply stalls the poll,
# so the screen stays up for as long as the work takes.
POLL_MS = 100
BUSY_MS = 150      # a tick this late means the event loop was blocked
QUIET_MS = 600
READY_MIN_MS = 1500   # never close sooner than this, even if it looks idle
READY_MAX_MS = 20000  # hard cap, so a stuck task can never hide the app

_FALLBACK = {
    "bg": "#111113",
    "card": "#1F1F22",
    "border": "#333338",
    "text": "#F5F5F7",
    "muted": "#98989F",
    "accent": "#0A84FF",
}


def _colors() -> dict:
    """Current theme colours, with a dark fallback for a very early start."""
    try:
        from src.gui.theme import ColorThemeManager

        colors = ColorThemeManager.instance().colors
        return {
            "bg": colors.bg_primary,
            "card": colors.bg_secondary,
            "border": colors.border,
            "text": colors.text_primary,
            "muted": colors.text_secondary,
            "accent": colors.accent,
        }
    except Exception:
        return dict(_FALLBACK)


class LoadingScreen(QWidget):
    """Frameless "GoldenNugget is loading" window with a moving progress pill."""

    def __init__(self, app: QApplication):
        super().__init__(
            None,
            Qt.SplashScreen
            | Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint,
        )
        self._app = app
        self._stage = ""
        self._phase = 0.0
        self._shown_at = time.monotonic()
        self._closing = False
        self._fade = None
        self._icon_key = None
        self._icon = None
        self._poll = None
        self._covering = False
        self._cover_window = None
        self._ready_window = None
        self._ready_check = None
        self._quiet_since = None
        self._last_poll = None
        self._hidden_for_modal = False
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setWindowFlag(Qt.WindowDoesNotAcceptFocus, True)
        self.setFixedSize(WIDTH, HEIGHT)
        self._center()
        self._timer = QTimer(self)
        self._timer.setInterval(PULSE_MS)
        self._timer.timeout.connect(self._tick)

    # ---------- public ----------

    def set_stage(self, text: str) -> None:
        """Replace the line under the title (what the app is doing now)."""
        self._stage = text or ""
        self.update()

    def cover(self, window) -> None:
        """Grow to the main window's size and sit exactly on top of it.

        While the interface builds itself the window behind is half-drawn
        (empty tiles, jumping layouts). Covering the whole window hides that
        instead of letting it show around a small card.
        """
        self._covering = True
        self._cover_window = window
        # The card size was fixed on purpose; a window-sized cover needs room.
        self.setMinimumSize(0, 0)
        self.setMaximumSize(16777215, 16777215)
        window.installEventFilter(self)
        self._match_window()
        self.raise_()
        self.update()

    def _match_window(self) -> None:
        window = self._cover_window
        if window is None:
            return
        try:
            self.setGeometry(window.frameGeometry())
        except RuntimeError:
            # The window is gone (shutdown); keep the current geometry.
            self._cover_window = None

    def eventFilter(self, watched, event):
        if watched is self._cover_window and event.type() in (
                QEvent.Type.Resize, QEvent.Type.Move):
            self._match_window()
        return False

    def finish(self, window=None) -> None:
        """Fade out after a fixed settle time."""
        if self._closing:
            return
        self._closing = True
        elapsed_ms = (time.monotonic() - self._shown_at) * 1000.0
        delay = max(SETTLE_MS, MIN_SHOW_MS - elapsed_ms)
        QTimer.singleShot(int(delay), self._fade_out)

    def finish_when_ready(self, window, ready_check=None) -> None:
        """Fade out when the main window has settled, not after a fixed time.

        ``ready_check`` (optional) reports whether the app finished its own
        startup work (e.g. the page prewarm). The screen also closes as soon
        as a modal dialog opens, so it never covers one, and at the hard cap.
        """
        if self._closing:
            return
        self._ready_window = window
        self._ready_check = ready_check
        self._quiet_since = None
        self._last_poll = time.monotonic()
        self._poll = QTimer(self)
        self._poll.setInterval(POLL_MS)
        self._poll.timeout.connect(self._poll_ready)
        self._poll.start()
        QTimer.singleShot(READY_MAX_MS, self._force_finish)

    def _poll_ready(self) -> None:
        now = time.monotonic()
        # How late this tick is: the event loop was blocked by the work the
        # screen is covering. Qt 6 has no hasPendingEvents() any more, so the
        # timer delay is the busy signal.
        late_ms = (now - self._last_poll) * 1000.0 - POLL_MS
        self._last_poll = now
        if self._closing:
            self._stop_poll()
            return
        # A modal dialog must never sit behind the loading screen, but the
        # screen still has to cover the window afterwards: hide it for the
        # dialog and bring it back when the dialog is gone.
        if QApplication.activeModalWidget() is not None:
            self._quiet_since = None
            if self.isVisible():
                self.hide()
                self._hidden_for_modal = True
            return
        if self._hidden_for_modal:
            self._hidden_for_modal = False
            self._match_window()
            self.show()
            self.raise_()
        elapsed_ms = (now - self._shown_at) * 1000.0
        if elapsed_ms < READY_MIN_MS or late_ms > BUSY_MS:
            self._quiet_since = None
            return
        if self._ready_check is not None:
            try:
                if not self._ready_check():
                    self._quiet_since = None
                    return
            except RuntimeError:
                # The window is gone; nothing left to wait for.
                self._stop_poll()
                self.finish()
                return
        handle = self._ready_window.windowHandle() if self._ready_window is not None else None
        if handle is not None and not handle.isExposed():
            self._quiet_since = None
            return
        if self._quiet_since is None:
            self._quiet_since = now
            return
        if (now - self._quiet_since) * 1000.0 >= QUIET_MS:
            self._stop_poll()
            self.finish()

    def _force_finish(self) -> None:
        if self._closing:
            return
        self._stop_poll()
        self.finish()

    def _stop_poll(self) -> None:
        poll = getattr(self, "_poll", None)
        if poll is not None:
            poll.stop()

    # ---------- behaviour ----------

    def _center(self) -> None:
        screen = self._app.primaryScreen()
        if screen is None:
            return
        area = screen.availableGeometry()
        self.move(
            area.x() + (area.width() - self.width()) // 2,
            area.y() + (area.height() - self.height()) // 2,
        )

    def _tick(self) -> None:
        self._phase = (self._phase + 0.025) % 1.0
        self.update()

    def _fade_out(self) -> None:
        self._stop_poll()
        try:
            self._timer.stop()
        except RuntimeError:
            # The window is already gone (shutdown).
            return
        animation = QPropertyAnimation(self, b"windowOpacity", self)
        animation.setDuration(FADE_MS)
        animation.setStartValue(self.windowOpacity())
        animation.setEndValue(0.0)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        animation.finished.connect(self._closed)
        self._fade = animation
        animation.start()

    def _closed(self) -> None:
        self.close()
        self.deleteLater()

    def _app_icon(self):
        icon = self._app.windowIcon()
        key = 0 if icon.isNull() else icon.cacheKey()
        if key != self._icon_key:
            self._icon_key = key
            self._icon = icon.pixmap(64, 64) if key else None
        return self._icon

    # ---------- painting ----------

    def showEvent(self, event):
        super().showEvent(event)
        self._timer.start()

    def hideEvent(self, event):
        self._timer.stop()
        super().hideEvent(event)

    def paintEvent(self, event):
        colors = _colors()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        if self._covering:
            card = QRectF(self.rect())
            radius = 14
            background = colors["bg"]
        else:
            card = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0)
            radius = RADIUS
            background = colors["card"]
        path = QPainterPath()
        path.addRoundedRect(card, radius, radius)
        painter.fillPath(path, QColor(background))
        if not self._covering:
            painter.strokePath(path, QPen(QColor(colors["border"]), 1))

        icon = self._app_icon()
        icon_size = 64
        y = 52
        if icon is not None:
            painter.drawPixmap(int((self.width() - icon_size) / 2), y, icon)
            y += icon_size + 24
        else:
            y += 10

        title_font = QFont(self.font())
        title_font.setPointSizeF(19)
        title_font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(title_font)
        painter.setPen(QColor(colors["text"]))
        painter.drawText(
            QRectF(0, y, self.width(), 32),
            Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
            "GoldenNugget",
        )
        y += 34

        if self._stage:
            stage_font = QFont(self.font())
            stage_font.setPointSizeF(12)
            painter.setFont(stage_font)
            painter.setPen(QColor(colors["muted"]))
            painter.drawText(
                QRectF(0, y, self.width(), 24),
                Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
                self._stage,
            )

        track_x = self.width() * 0.22
        track_w = self.width() - 2 * track_x
        track = QRectF(track_x, self.height() - 54, track_w, 4)
        track_path = QPainterPath()
        track_path.addRoundedRect(track, 2, 2)
        painter.fillPath(track_path, QColor(colors["border"]))

        # Ping-pong with a smooth step, so the pill eases at both ends.
        p = 1.0 - abs(2.0 * self._phase - 1.0)
        p = p * p * (3.0 - 2.0 * p)
        pill_w = track_w * 0.34
        pill = QRectF(track.x() + (track_w - pill_w) * p, track.y(), pill_w, track.height())
        pill_path = QPainterPath()
        pill_path.addRoundedRect(pill, 2, 2)
        painter.fillPath(pill_path, QColor(colors["accent"]))
        painter.end()


def show_loading_screen(app: QApplication, stage: str = "") -> LoadingScreen:
    """Put the loading screen on screen and paint it before the caller blocks."""
    screen = LoadingScreen(app)
    screen.set_stage(stage)
    screen.show()
    # Force the first paint now: everything after this call may block the
    # event loop for a while (imports, window build, first device check).
    app.processEvents()
    return screen

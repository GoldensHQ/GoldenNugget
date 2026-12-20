"""In-window startup loading phase.

The main window is built synchronously, and the first moments after
``show()`` are busy (first paint, device check, lazy page builds). This widget
is a child of the main window that covers its whole surface and draws a small
"GoldenNugget is loading" card, so the user never watches a half-built
interface.

It is deliberately NOT a second top-level window: a ``Qt.SplashScreen`` /
stays-on-top window cannot be placed or stacked reliably under the Wayland
sandbox (where a client may not position its own windows), so on Linux it
either never showed or showed in the wrong place. A child widget has no such
problem — it lives inside the app's own surface on every platform.

It never takes input: mouse events pass through to whatever is below.
"""
# QML-MIGRATION (to be rewritten): QtWidgets UI -> QtQuick/QML. See docs/QML_MIGRATION.md.


from __future__ import annotations

import time

from PySide6.QtCore import QEasingCurve, QEvent, QPropertyAnimation, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QApplication, QGraphicsOpacityEffect, QWidget

CARD_WIDTH = 460
CARD_HEIGHT = 300
RADIUS = 20
PULSE_MS = 30
FADE_MS = 220

# Waiting for the interface instead of a fixed timer: the overlay counts as
# done when the app finished its own startup work and the event loop has been
# idle for QUIET_MS. A blocking task (device scan, page build) simply stalls
# the poll, so the screen stays up for as long as the work takes.
POLL_MS = 100
BUSY_MS = 150      # a tick this late means the event loop was blocked
QUIET_MS = 600
READY_MIN_MS = 600    # never close sooner than this, even if it looks idle
READY_MAX_MS = 20000  # hard cap, so a stuck task can never hide the app
RAISE_EVERY_TICKS = 10  # keep the overlay above anything the window raises

# Input the phase swallows: the interface behind it is half-built, so a click,
# a key or a scroll must not reach a page, the dock or the window buttons.
_BLOCKED_EVENTS = frozenset({
    QEvent.Type.MouseButtonPress,
    QEvent.Type.MouseButtonRelease,
    QEvent.Type.MouseButtonDblClick,
    QEvent.Type.MouseMove,
    QEvent.Type.Wheel,
    QEvent.Type.ContextMenu,
    QEvent.Type.KeyPress,
    QEvent.Type.KeyRelease,
    QEvent.Type.ShortcutOverride,
    QEvent.Type.TouchBegin,
    QEvent.Type.TouchUpdate,
    QEvent.Type.TouchEnd,
    QEvent.Type.TouchCancel,
})

_FALLBACK = {
    "bg": "#111113",
    "card": "#1F1F22",
    "border": "#333338",
    "text": "#F5F5F7",
    "muted": "#98989F",
    "accent": "#0A84FF",
}


def _top_level(widget: QWidget):
    """Walk to the window that owns ``widget``.

    Never call ``QWidget.window()`` here: several pages keep their own
    ``self.window`` attribute, which shadows the Qt method and raises
    ``TypeError: 'MainWindow' object is not callable``.
    """
    # ``isWindow`` (not the parent chain alone): a dialog keeps its parent
    # widget, so walking only parents would report the main window for every
    # startup dialog and swallow its input.
    while not widget.isWindow():
        parent = widget.parentWidget()
        if parent is None:
            return widget
        widget = parent
    return widget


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


class LoadingOverlay(QWidget):
    """Covers the main window's surface with a "loading" phase."""

    def __init__(self, parent: QWidget, stage: str = ""):
        super().__init__(parent)
        self._stage = stage or ""
        self._phase = 0.0
        self._shown_at = time.monotonic()
        self._closing = False
        self._effect = None
        self._icon_key = None
        self._icon = None
        self._poll = None
        self._app = QApplication.instance()
        self._ticks = 0
        self._ready_check = None
        self._quiet_since = None
        self._last_poll = None
        self.setFocusPolicy(Qt.NoFocus)
        self._timer = QTimer(self)
        self._timer.setInterval(PULSE_MS)
        self._timer.timeout.connect(self._tick)
        parent.installEventFilter(self)
        self._match_parent()

    # ---------- public ----------

    def set_stage(self, text: str) -> None:
        """Replace the line under the title (what the app is doing now)."""
        self._stage = text or ""
        self.update()

    def finish_when_ready(self, ready_check=None) -> None:
        """Fade out when the window has settled.

        ``ready_check`` (optional) reports whether the app finished its own
        startup work (e.g. the page prewarm). The screen also closes when a
        modal dialog opens, so it never waits on one, and at the hard cap.
        """
        if self._closing:
            return
        self._ready_check = ready_check
        self._quiet_since = None
        self._last_poll = time.monotonic()
        self._poll = QTimer(self)
        self._poll.setInterval(POLL_MS)
        self._poll.timeout.connect(self._poll_ready)
        self._poll.start()
        QTimer.singleShot(READY_MAX_MS, self._force_finish)

    def finish(self) -> None:
        """Fade out now (after the minimum on-screen time)."""
        if self._closing:
            return
        self._closing = True
        elapsed_ms = (time.monotonic() - self._shown_at) * 1000.0
        delay = max(0.0, READY_MIN_MS - elapsed_ms)
        QTimer.singleShot(int(delay), self._fade_out)

    # ---------- behaviour ----------

    def _match_parent(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        try:
            self.setGeometry(parent.rect())
        except RuntimeError:
            # The window is gone (shutdown); keep the current geometry.
            pass

    def eventFilter(self, watched, event):
        parent = self.parentWidget()
        if parent is not None and watched is parent and event.type() in (
                QEvent.Type.Resize, QEvent.Type.Move):
            self._match_parent()
            self.raise_()
            return False
        # Application-wide filter: while this phase is up nothing behind it
        # may react. Only events for this window are swallowed, so a startup
        # dialog (its own top-level window) still works normally.
        if self.isVisible() and isinstance(watched, QWidget) \
                and event.type() in _BLOCKED_EVENTS \
                and _top_level(watched) is parent:
            return True
        return False

    def showEvent(self, event):
        super().showEvent(event)
        self._match_parent()
        self.raise_()
        self._timer.start()
        if self._app is not None:
            self._app.installEventFilter(self)

    def hideEvent(self, event):
        self._timer.stop()
        if self._app is not None:
            self._app.removeEventFilter(self)
        super().hideEvent(event)

    def _poll_ready(self) -> None:
        if self._closing:
            self._stop_poll()
            return
        now = time.monotonic()
        # How late this tick is: the event loop was blocked by the work this
        # overlay is covering (Qt 6 has no hasPendingEvents() any more, so the
        # timer delay is the busy signal).
        late_ms = (now - self._last_poll) * 1000.0 - POLL_MS
        self._last_poll = now
        # A startup dialog takes over; it brings its own window, so the phase
        # is over as soon as one opens (the window behind stays covered here).
        if QApplication.activeModalWidget() is not None:
            self._quiet_since = None
            return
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
                self._closed()
                return
        parent = self.parentWidget()
        handle = parent.windowHandle() if parent is not None else None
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

    def _tick(self) -> None:
        self._phase = (self._phase + 0.025) % 1.0
        self._ticks += 1
        # The window chrome raises its buttons on every relayout, so the
        # overlay has to win that race repeatedly instead of once at show().
        if self._ticks % RAISE_EVERY_TICKS == 0:
            self.raise_()
        self.update()

    def _fade_out(self) -> None:
        self._stop_poll()
        try:
            self._timer.stop()
        except RuntimeError:
            return
        # A child widget has no windowOpacity property; the fade is a graphics
        # effect animated on its own opacity value.
        try:
            self._effect = QGraphicsOpacityEffect(self)
            self._effect.setOpacity(1.0)
            self.setGraphicsEffect(self._effect)
            animation = QPropertyAnimation(self._effect, b"opacity", self)
        except RuntimeError:
            self._closed()
            return
        animation.setDuration(FADE_MS)
        animation.setStartValue(1.0)
        animation.setEndValue(0.0)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        animation.finished.connect(self._closed)
        animation.start()

    def _closed(self) -> None:
        try:
            self.hide()
            self.deleteLater()
        except RuntimeError:
            # Already destroyed with its window.
            pass

    def _app_icon(self):
        app = QApplication.instance()
        if app is None:
            return None
        icon = app.windowIcon()
        key = 0 if icon.isNull() else icon.cacheKey()
        if key != self._icon_key:
            self._icon_key = key
            self._icon = icon.pixmap(64, 64) if key else None
        return self._icon

    # ---------- painting ----------

    def paintEvent(self, event):
        colors = _colors()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        # Fill the whole window surface (the card corners match the window's
        # own rounded corners, so nothing of the page below shows around it).
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()), RADIUS, RADIUS)
        painter.fillPath(path, QColor(colors["bg"]))

        # The card itself is centred in the window.
        card_w = min(CARD_WIDTH, self.width())
        card_h = min(CARD_HEIGHT, self.height())
        card = QRectF(
            (self.width() - card_w) / 2.0,
            (self.height() - card_h) / 2.0,
            card_w, card_h,
        )
        card_path = QPainterPath()
        card_path.addRoundedRect(card, RADIUS, RADIUS)
        painter.fillPath(card_path, QColor(colors["card"]))
        painter.strokePath(card_path, QPen(QColor(colors["border"]), 1))

        icon = self._app_icon()
        icon_size = 64
        y = card.y() + 52
        if icon is not None:
            painter.drawPixmap(
                int(card.x() + (card.width() - icon_size) / 2), int(y), icon)
            y += icon_size + 24
        else:
            y += 10

        title_font = QFont(self.font())
        title_font.setPointSizeF(19)
        title_font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(title_font)
        painter.setPen(QColor(colors["text"]))
        painter.drawText(
            QRectF(card.x(), y, card.width(), 32),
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
                QRectF(card.x(), y, card.width(), 24),
                Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
                self._stage,
            )

        track_x = card.x() + card.width() * 0.22
        track_w = card.width() - 2 * (card.width() * 0.22)
        track = QRectF(track_x, card.bottom() - 54, track_w, 4)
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


def attach_loading_overlay(window: QWidget, stage: str = "") -> LoadingOverlay:
    """Cover ``window`` with the loading phase and return the overlay."""
    overlay = LoadingOverlay(window, stage)
    overlay.show()
    overlay.raise_()
    return overlay

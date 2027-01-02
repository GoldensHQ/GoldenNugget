"""
prgress bR slop
"""

import shutil
import sys
import threading
import time

from src.utils.progress_text import STAGE_TITLES, eta_line, percent, status_body

_BAR_WIDTH = 24
_REDRAW_SECS = 0.05


class ProgressBar:
    def __init__(self, stream=None, tty=None):
        self._stream = stream if stream is not None else sys.stderr
        self._tty = self._stream.isatty() if tty is None else tty
        self._lock = threading.RLock()
        self._stage = "prepare"
        self._category = ""
        self._percent = -1
        self._afc_percent = -1
        self._status = ""
        self._eta = ""
        self._last_text = ""
        self._last_draw = 0.0
        self._line_len = 0
        self._finished = False

    def _title(self) -> str:
        if self._category == "restart":
            return "Restarting iPhone"
        if self._category == "authentication":
            return "Unlock your iPhone"
        if self._stage == "backup" and self._category not in ("", "backup"):
            return f"Back up — {self._category}"
        if self._stage == "tweaks" and self._category:
            return f"Apply changes — {self._category}"
        return STAGE_TITLES.get(self._stage, self._stage)

    def set_stage(self, stage: str, category: str = ""):
        with self._lock:
            if stage != self._stage:
                self._percent = -1
                self._eta = ""
                self._status = ""
            self._stage = stage or "prepare"
            self._category = category or ""
            self._draw(force=True)

    def set_afc(self, value):
        with self._lock:
            try:
                self._afc_percent = max(0, min(100, round(float(value))))
            except (TypeError, ValueError):
                return
            self._draw()

    def update(self, value):
        """``update_label`` / ``progress_callback`` sink from the backend."""
        with self._lock:
            if isinstance(value, str):
                self._apply_text(value)
            elif isinstance(value, (int, float)) and not isinstance(value, bool):
                self._percent = max(0, min(100, round(float(value))))
                self._status = ""
                self._draw()
            else:
                return
            self._draw()

    def _apply_text(self, text: str):
        value = percent(text)
        if value is not None:
            if self._category == "authentication":
                self._category = ""
            self._percent = value
        eta = eta_line(text)
        if eta:
            self._eta = eta
        if self._stage == "media" or self._category == "afc" or "over AFC" in text:
            if value is not None:
                self._afc_percent = value
        self._status = status_body(text, eta)

    def _render_line(self) -> str:
        width = max(40, shutil.get_terminal_size((80, 20)).columns)
        if self._stage == "media" and self._afc_percent >= 0:
            value = self._afc_percent
            prefix = "photos"
        else:
            value = self._percent
            prefix = ""
        bar_progress = max(0, min(100, value))
        filled = round(_BAR_WIDTH * bar_progress / 100)
        bar = "#" * filled + "-" * (_BAR_WIDTH - filled)
        pct = f"{bar_progress:3d}%" if value >= 0 else "  ? "
        title = self._title()
        if prefix:
            title = f"{title} ({prefix})"
        text = f"[{bar}] {pct} {title}"
        status = " ".join(self._status.split())
        if status and status != title:
            text += f" · {status}"
        if self._eta:
            text += f" · {self._eta}"
        return text[:width - 1]

    def _draw(self, force: bool = False):
        if self._finished:
            return
        now = time.monotonic()
        if self._tty:
            if not force and now - self._last_draw < _REDRAW_SECS:
                return
            line = self._render_line()
            if line == self._last_text and not force:
                return
            self._last_text = line
            self._last_draw = now
            pad = max(0, self._line_len - len(line))
            try:
                self._stream.write("\r" + line + " " * pad + "\x1b[K")
                self._stream.flush()
            except Exception:
                pass
            self._line_len = len(line)
        else:
            line = self._render_line()
            if line != self._last_text:
                self._last_text = line
                self._stream.write(line + "\n")
                self._stream.flush()

    def finish(self, message: str = ""):
        with self._lock:
            if self._finished:
                return
            self._draw(force=True)
            self._finished = True
            if self._tty:
                try:
                    self._stream.write("\r\x1b[K")
                    if message:
                        self._stream.write(message + "\n")
                    self._stream.flush()
                except Exception:
                    pass
            elif message:
                self._stream.write(message + "\n")
                self._stream.flush()

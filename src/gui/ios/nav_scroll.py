"""Scroll-spy plumbing for pages that expose categories in the shared header.

The QML lists report the row at the top of their viewport; the page maps that
row to one of its ``nav_categories`` pills and highlights it in ``NavBar``.
The mapping stays on each page because its row/category layout is page-specific.
"""

import time

from PySide6.QtCore import QTimer

# Ignore scroll reports while a pill's own jump settles so the jump does not
# fight the clicked pill; a report that arrives in that window is re-applied
# afterwards so a quick manual scroll right after the click still wins.
_CLICK_GRACE_SECS = 0.4


class NavScrollSync:
    """Publishes the top list row as the active shared-header category."""

    def _reset_nav_scroll(self) -> None:
        self._nav_top_row = None
        self._nav_sync_scheduled = False

    def _set_nav_top_row(self, row: int) -> None:
        self._nav_top_row = int(row)
        self._sync_nav_pill()

    def _sync_nav_pill(self) -> None:
        window = getattr(self, "window", None)
        if window is None:
            return
        pages = getattr(window, "ios_pages", None)
        current_widget = getattr(pages, "currentWidget", None)
        if not callable(current_widget) or current_widget() is not self:
            return
        nav = getattr(window, "ios_nav", None)
        if nav is None:
            return
        remaining = _CLICK_GRACE_SECS - (
            time.monotonic() - getattr(nav, "selection_started", 0.0))
        if remaining > 0:
            # A scroll during the grace window must still win once the
            # programmatic jump (which reports no further scroll) settles.
            if not self._nav_sync_scheduled:
                self._nav_sync_scheduled = True
                QTimer.singleShot(int(remaining * 1000) + 20,
                                  self._flush_nav_pill)
            return
        nav.set_selected_category(self._nav_index())

    def _flush_nav_pill(self) -> None:
        self._nav_sync_scheduled = False
        self._sync_nav_pill()

    def _nav_index(self) -> int:
        mapper = getattr(self, "_nav_index_for_row", None)
        if not callable(mapper):
            return -1
        row = getattr(self, "_nav_top_row", None)
        if row is None:
            row = 0
        try:
            return int(mapper(int(row)))
        except (TypeError, ValueError):
            return -1

    def nav_selected_index(self) -> int:
        return self._nav_index()

"""Main-thread prompt relay shared by the QThread workers.

Modal dialogs must be built on the main thread (macOS raises
``NSInternalInconsistencyException`` otherwise), so a worker thread emits a
queued signal carrying a result box and blocks on that box while the main
thread shows the dialog and fills it in.

A class using this mixin declares the signals it needs — ``request_text`` for
:meth:`prompt_password` and ``choice_prompt`` for :meth:`prompt_user_choice` —
and inherits ``PromptRelayMixin`` before ``QThread``.
"""
from __future__ import annotations

import queue


class PromptRelayMixin:
    #: A stale worker must never wait for a prompt forever.
    _PROMPT_TIMEOUT_SEC = 10 * 60

    def prompt_password(self, title: str, label: str):
        box = queue.Queue(maxsize=1)
        self.request_text.emit(title, label, box)
        try:
            return box.get(timeout=self._PROMPT_TIMEOUT_SEC)
        except queue.Empty:
            return None

    def prompt_user_choice(self, title: str, text: str) -> str:
        """Ask for a two-way decision; returns "abort" or "resume"."""
        box = queue.Queue(maxsize=1)
        self.choice_prompt.emit(title, text, box)
        try:
            return box.get(timeout=self._PROMPT_TIMEOUT_SEC)
        except queue.Empty:
            return "abort"

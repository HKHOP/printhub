"""Shared refresh plumbing: QThreadPool jobs with per-kind de-duplication.

Each tab owns one RefreshRunner. Duplicate requests for the same kind are
dropped while one is in flight, so rapid tab switching can't pile up
threads or race stale results into widgets. Results are delivered via Qt
signals on the UI thread; slots only touch data they were handed.
"""

from __future__ import annotations

from PyQt6.QtCore import QThreadPool

from .workers import RefreshRunnable, _Signals


class RefreshRunner:
    def __init__(self, parent):
        self.signals = _Signals(parent)
        self._busy: set[str] = set()
        self.signals.finished.connect(self._on_finished)
        self.signals.failed.connect(self._on_failed)
        self._handlers: dict[str, tuple] = {}

    # -- internal ---------------------------------------------------------
    def _on_finished(self, kind: str, payload):
        self._busy.discard(kind)
        handlers = self._handlers.pop(kind, None)
        if handlers and handlers[0]:
            handlers[0](payload)

    def _on_failed(self, kind: str, message: str):
        self._busy.discard(kind)
        handlers = self._handlers.pop(kind, None)
        if handlers and handlers[1]:
            handlers[1](message)

    # -- public API -------------------------------------------------------
    def run(self, kind: str, on_finished=None, on_failed=None, action=None) -> bool:
        """Start a background refresh. Returns False if already in flight."""
        if kind in self._busy:
            return False
        self._busy.add(kind)
        self._handlers[kind] = (on_finished, on_failed)
        QThreadPool.globalInstance().start(RefreshRunnable(kind, self.signals, action))
        return True

    def is_busy(self, kind: str) -> bool:
        return kind in self._busy

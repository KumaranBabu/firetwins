"""Burst coalescing for widgets that rebuild everything on every model event (3D scene, project tree).

The first couple of dozen events of a burst refresh at once, so an edit, or an edit followed by an undo, behaves exactly as
before. Beyond that, events that arrive while the Qt event loop has not yet had a turn (a script or an import issuing
hundreds of commands) only mark the widget dirty, and one trailing refresh runs when control returns to the loop.
"""
from __future__ import annotations

import logging
from typing import Callable

from PySide6.QtCore import QObject, QTimer

_log = logging.getLogger(__name__)


_IMMEDIATE = 25                             # refreshes allowed per event-loop turn before coalescing starts


class RefreshCoalescer(QObject):
    def __init__(self, parent: QObject, refresh: Callable[[], None]) -> None:
        super().__init__(parent)
        self._refresh = refresh
        self._dirty = False
        self._guard = False
        self._count = 0
        self.skipped = 0                    # refreshes saved so far (for tests and diagnostics)

    def request(self) -> None:
        if not self._guard:
            self._guard = True
            self._count = 0
            QTimer.singleShot(0, self._release)
        self._count += 1
        if self._count > _IMMEDIATE:
            self._dirty = True
            self.skipped += 1
            return
        self._dirty = False
        self._run()

    def flush(self) -> None:
        """Run a pending trailing refresh now (before reading the widget, or before it is closed)."""
        if self._dirty:
            self._dirty = False
            self._run()

    def _release(self) -> None:
        self._guard = False
        self._count = 0
        self.flush()

    def _run(self) -> None:
        try:
            self._refresh()
        except RuntimeError:                # the C++ widget was deleted before the timer fired
            _log.debug("refresh skipped: widget gone", exc_info=True)

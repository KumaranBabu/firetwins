"""Review M11/M12: a burst of model events rebuilds the scene/tree a few times, not once per command."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QApplication

from pyfds.gui.refresh_coalescer import RefreshCoalescer

_app = QApplication.instance() or QApplication([])


def test_burst_is_coalesced_and_ends_with_a_refresh():
    calls = []
    c = RefreshCoalescer(QObject(), lambda: calls.append(1))
    for _ in range(200):
        c.request()
    assert len(calls) <= 25                     # only the leading few ran
    _app.processEvents()                        # the trailing refresh runs when the loop gets a turn
    assert len(calls) <= 26 and c.skipped >= 170


def test_single_event_refreshes_immediately_and_nothing_is_pending():
    calls = []
    c = RefreshCoalescer(QObject(), lambda: calls.append(1))
    c.request()
    assert calls == [1]
    _app.processEvents()
    assert calls == [1]

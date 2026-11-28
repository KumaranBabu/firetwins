"""Pause / Resume / Stop for a running simulation: the runner freezes the process tree, the adapters and API expose it, and the
Run Monitor panel has the small buttons for it."""
from __future__ import annotations

import sys
import time
from pathlib import Path

import pytest

from pyfds.execution import adapters as ad
from pyfds.execution.runner import SimulationRunner

COUNTER = (
    "import sys, time\n"
    "out = sys.argv[1]\n"
    "i = 0\n"
    "while True:\n"
    "    i += 1\n"
    "    open(out, 'w').write(str(i))\n"
    "    print('step', i, flush=True)\n"
    "    time.sleep(0.05)\n"
)


def _count(path: Path) -> int:
    try:
        return int(path.read_text() or 0)
    except (OSError, ValueError):
        return 0


def _wait_for(cond, seconds=10.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.05)
    return False


@pytest.fixture
def running(tmp_path):
    script = tmp_path / "counter.py"
    script.write_text(COUNTER, encoding="utf-8")
    counter = tmp_path / "count.txt"
    runner = SimulationRunner(fds_binary=sys.executable)
    runner.run(str(tmp_path / "case.fds"), command=[sys.executable, "-u", str(script), str(counter)])
    assert _wait_for(lambda: _count(counter) > 3), "the test process did not start"
    yield runner, counter
    runner.cancel()
    runner.wait(10)


def test_pause_freezes_the_process_and_resume_continues_it(running):
    runner, counter = running
    runner.pause()
    assert runner.is_paused
    time.sleep(0.3)                                   # let anything already in flight land
    frozen = _count(counter)
    time.sleep(1.0)
    assert _count(counter) == frozen                  # nothing happened for a second
    runner.resume()
    assert not runner.is_paused
    assert _wait_for(lambda: _count(counter) > frozen + 3)


def test_cancel_works_on_a_paused_run(running):
    runner, counter = running
    runner.pause()
    runner.cancel()
    assert runner.wait(15)                            # the frozen process was continued, then ended
    assert not runner.is_running


def test_pause_without_a_running_process_is_an_error():
    with pytest.raises(RuntimeError, match="no simulation"):
        SimulationRunner(fds_binary=sys.executable).pause()


def test_resume_when_not_paused_does_nothing():
    SimulationRunner(fds_binary=sys.executable).resume()


def test_time_spent_paused_does_not_count_towards_the_timeout(tmp_path):
    script = tmp_path / "counter.py"
    script.write_text(COUNTER, encoding="utf-8")
    counter = tmp_path / "count.txt"
    runner = SimulationRunner(fds_binary=sys.executable)
    runner.run(str(tmp_path / "case.fds"), command=[sys.executable, "-u", str(script), str(counter)], timeout=3)
    assert _wait_for(lambda: _count(counter) > 3)
    runner.pause()
    time.sleep(4.0)                                   # longer than the whole timeout
    runner.resume()
    time.sleep(0.5)
    assert runner.is_running                          # not killed for the time it was frozen
    runner.cancel()
    runner.wait(10)


def test_adapter_pause_and_resume_set_the_flag(running):
    runner, _ = running
    handle = ad.RunHandle(adapter="local", work_dir=".", state=ad.RUNNING, extra={"runner": runner})
    adapter = ad.LocalAdapter()
    adapter.pause(handle)
    assert handle.extra["paused"] is True
    adapter.resume(handle)
    assert handle.extra["paused"] is False


def test_adapter_refuses_when_not_running_cluster_and_cloud():
    adapter = ad.LocalAdapter()
    with pytest.raises(ValueError, match="not running"):
        adapter.pause(ad.RunHandle(adapter="local", work_dir=".", state=ad.DONE, extra={}))
    cluster = ad.ClusterAdapter([("a", 1)], 1)
    with pytest.raises(ValueError, match="cluster"):
        cluster.pause(ad.RunHandle(adapter="cluster", work_dir=".", state=ad.RUNNING, extra={}))
    with pytest.raises(ValueError, match="this computer"):
        ad.SolverAdapter.pause(cluster, ad.RunHandle(adapter="cloud", work_dir="."))


def test_panel_buttons_follow_the_run_state(tmp_path):
    from PySide6.QtWidgets import QApplication
    from pyfds.gui.run_monitor import RunMonitorPanel
    QApplication.instance() or QApplication([])
    calls = []
    panel = RunMonitorPanel(interval_ms=100000)
    panel.on_stop = lambda: calls.append("stop")
    panel.on_pause = lambda: calls.append("pause")
    panel.on_resume = lambda: calls.append("resume")
    assert not panel.pause_button.isEnabled() and not panel.stop_button.isEnabled()      # no run yet

    out = tmp_path / "out"
    out.mkdir()
    (out / "case.out").write_text(" Time Step      1   Step Size: 0.01 s, Total Time: 1.00 s\n", encoding="utf-8")
    panel.watch(str(out), "case", 10.0)
    assert panel.state == "running"
    assert panel.pause_button.isEnabled() and panel.stop_button.isEnabled()
    assert panel.pause_button.text() == "Pause"

    panel.pause_button.click()
    panel.set_paused(True)
    assert panel.pause_button.text() == "Resume" and panel.headline.text() == "Paused"
    panel.pause_button.click()
    panel.stop_button.click()
    assert calls == ["pause", "resume", "stop"]

    (out / "case.out").write_text(" STOP: FDS completed successfully (CHID: case)\n", encoding="utf-8")
    panel.refresh()
    assert not panel.pause_button.isEnabled() and not panel.stop_button.isEnabled() and not panel.paused
    panel.timer.stop()


def test_main_window_pause_resume_stop_go_through_the_api(monkeypatch, tmp_path):
    from PySide6.QtWidgets import QApplication, QMessageBox
    from pyfds.gui.main_window import MainWindow
    QApplication.instance() or QApplication([])
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: None)
    w = MainWindow()
    assert w.run_panel.on_pause == w._on_pause_run and w.run_panel.on_stop == w._on_stop_simulation
    log = []
    monkeypatch.setattr(w, "_run_is_active", lambda: True)
    w._run_handle = object()
    monkeypatch.setattr(w.api.solvers, "pause", lambda h: log.append("pause"))
    monkeypatch.setattr(w.api.solvers, "resume", lambda h: log.append("resume"))
    monkeypatch.setattr(w.api.solvers, "stop", lambda h: log.append("stop"))
    w._on_pause_run()
    assert w.run_panel.paused and log == ["pause"]
    w._on_continue_run()
    assert not w.run_panel.paused and log == ["pause", "resume"]
    w._on_pause_run()
    w._on_stop_simulation()
    assert not w.run_panel.paused and log[-1] == "stop"
    monkeypatch.setattr(w, "_run_is_active", lambda: False)       # closing must not ask about a (pretend) running simulation
    w._run_handle = None
    w.close()

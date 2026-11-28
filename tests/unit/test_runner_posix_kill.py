"""Linux/macOS: Cancel and Kill end the whole run (launcher plus every child), because the run has its own process group."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import pytest

from pyfds.execution.runner import SimulationRunner

pytestmark = pytest.mark.skipif(os.name == "nt", reason="process groups are the POSIX mechanism; Windows uses taskkill")

# a launcher that starts a grandchild (like mpiexec starting FDS ranks), records both pids and then waits
PARENT = (
    "import os, subprocess, sys, time\n"
    "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'])\n"
    "open(sys.argv[1], 'w').write(f'{os.getpid()} {child.pid}')\n"
    "print('started', flush=True)\n"
    "time.sleep(120)\n"
)


def _pids(path: Path):
    try:
        a, b = path.read_text().split()
        return int(a), int(b)
    except (OSError, ValueError):
        return None


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    try:                                              # a zombie is dead for our purposes
        return Path(f"/proc/{pid}/stat").read_text().split(") ")[-1].split()[0] != "Z"
    except OSError:
        return True


def _wait_for(cond, seconds=10.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.05)
    return False


@pytest.mark.parametrize("how", ["cancel", "kill"])
def test_stopping_a_run_ends_its_children_too(tmp_path, how):
    script = tmp_path / "parent.py"
    script.write_text(PARENT, encoding="utf-8")
    pidfile = tmp_path / "pids.txt"
    runner = SimulationRunner(fds_binary=sys.executable)
    runner.run(str(tmp_path / "case.fds"), command=[sys.executable, "-u", str(script), str(pidfile)])
    try:
        assert _wait_for(lambda: _pids(pidfile) is not None), "the test launcher did not start"
        parent, child = _pids(pidfile)
        assert os.getpgid(parent) != os.getpgid(os.getpid()), "the run must have its own process group"
        getattr(runner, how)()
        assert _wait_for(lambda: not _alive(parent) and not _alive(child)), "launcher and child must both be gone"
    finally:
        runner.kill()
        runner.wait(10)

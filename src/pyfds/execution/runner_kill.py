"""Stopping an FDS run together with its MPI ranks, and the environment the Linux FDS installer's MPI runtime needs
(used by ``SimulationRunner``; split out of ``runner.py`` to keep it under the module size budget)."""
from __future__ import annotations

import os
import subprocess
from typing import Optional


def kill_tree(process: Optional[subprocess.Popen], input_path: str = "", force: bool = True) -> bool:
    """End the launcher together with its FDS ranks. Returns False where the plain process call should be used.

    Linux/macOS: the run was started in its own session (``start_new_session``), so the whole process group (mpiexec, its
    proxies and every FDS rank) gets SIGTERM, or SIGKILL when *force*.

    Windows: end the launcher, its FDS ranks and the hydra proxy that started them. The proxy is not a child of mpiexec, so
    ending mpiexec alone leaves the ranks running and holding the output pipe open (the runner would never return). The ranks
    are found by their command line (this run's input file), then their proxies."""
    if process is None:
        return False
    if os.name != "nt":
        import signal
        try:
            os.killpg(os.getpgid(process.pid), signal.SIGKILL if force else signal.SIGTERM)
            return True
        except ProcessLookupError:
            return True                                  # already gone
        except OSError:
            return False
    try:
        marker = input_path or ""
        if marker:
            # the path travels in an environment variable and is matched literally (-like would read [ ] * ? in it as wildcards)
            script = ("$m = $env:PYFDS_KILL_MARKER; $r = Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'fds*.exe' -and "
                      "$_.CommandLine -and $_.CommandLine.Contains($m) }; "
                      "$p = $r | ForEach-Object { $_.ParentProcessId } | Sort-Object -Unique; "
                      "foreach ($i in $p) { $q = Get-Process -Id $i -ErrorAction SilentlyContinue; "
                      "if ($q -and $q.ProcessName -like 'hydra*') { Stop-Process -Id $i -Force } }; "
                      "$r | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }")
            subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, timeout=30,
                           env={**os.environ, "PYFDS_KILL_MARKER": marker})
        subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True, timeout=15)
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def linux_runtime_env(env: dict, fds_dir: str) -> None:
    """The official Linux FDS installer keeps its Intel MPI runtime (or Open MPI) under ``<install>/bin`` and expects the user to
    ``source FDS6VARS.sh``; started without that, ``fds`` dies with "libimf.so: cannot open shared object file". Do what the
    script does, for the install the run actually uses. Variables the user already set are kept (prepended to, never replaced)."""
    def prepend(name: str, value: str) -> None:
        env[name] = os.pathsep.join([value] + ([env[name]] if env.get(name) else []))

    intel, ompi = os.path.join(fds_dir, "INTEL"), os.path.join(fds_dir, "openmpi_64")
    if os.path.isdir(intel):
        prepend("PATH", os.path.join(intel, "bin"))
        prepend("LD_LIBRARY_PATH", os.path.join(intel, "lib"))
        env.setdefault("FI_PROVIDER_PATH", os.path.join(intel, "prov"))
    elif os.path.isdir(ompi):
        prepend("PATH", os.path.join(ompi, "bin"))
        prepend("LD_LIBRARY_PATH", os.path.join(ompi, "lib"))
        env.setdefault("OPAL_PREFIX", ompi)
    else:
        return
    env.setdefault("OMP_NUM_THREADS", "4")               # what FDS6VARS.sh sets

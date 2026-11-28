"""Finding the operating-system processes of one FDS run (used by ``SimulationRunner.pause``)."""
from __future__ import annotations

from typing import List


def run_processes(pid: int, input_path: str = "") -> List["psutil.Process"]:  # noqa: F821  (psutil is imported on use)
    """The launched process and its children, plus (MPI on Windows) the FDS ranks found by this run's input file and the
    hydra/mpiexec proxies that started them, which are not children of the launcher."""
    import psutil
    family = {}
    try:
        root = psutil.Process(pid)
        for pr in [root] + root.children(recursive=True):
            family[pr.pid] = pr
    except psutil.Error:
        pass
    if input_path:
        for pr in psutil.process_iter(["name", "cmdline"]):
            try:
                if (pr.info["name"] or "").lower().startswith("fds") and input_path in " ".join(pr.info["cmdline"] or []):
                    family[pr.pid] = pr
                    parent = pr.parent()
                    if parent is not None and parent.name().lower().startswith(("hydra", "mpiexec", "smpd")):
                        family[parent.pid] = parent
            except psutil.Error:
                continue
    return list(family.values())

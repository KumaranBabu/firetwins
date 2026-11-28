"""The official Linux FDS installer layout (~/FDS/FDS6/bin with INTEL/ or openmpi_64/ beside ``fds``): FireTwins finds it and runs it
without the user having sourced FDS6VARS.sh."""
from __future__ import annotations

import os
from pathlib import Path

from pyfds.execution import installs
from pyfds.execution.runner_kill import linux_runtime_env as _linux_runtime_env


def _fake_install(root: Path, flavour: str) -> Path:
    bin_dir = root / "FDS" / "FDS6" / "bin"
    (bin_dir / flavour / "bin").mkdir(parents=True)
    (bin_dir / flavour / "lib").mkdir()
    for p in (bin_dir / "fds", bin_dir / flavour / "bin" / "mpiexec"):
        p.write_text("#!/bin/sh\n")
    return bin_dir


def test_discovery_finds_the_default_linux_install_and_its_mpiexec(monkeypatch, tmp_path):
    bin_dir = _fake_install(tmp_path, "INTEL")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.delenv("FDS_BIN", raising=False)
    monkeypatch.setattr(installs.shutil, "which", lambda name: None)
    found = [i for i in installs.discover(probe=False) if Path(i.path) == bin_dir / "fds"]
    assert found, "~/FDS/FDS6/bin/fds was not discovered"
    assert Path(found[0].mpiexec) == bin_dir / "INTEL" / "bin" / "mpiexec"


def test_intel_runtime_environment_is_set_like_fds6vars(tmp_path):
    bin_dir = _fake_install(tmp_path, "INTEL")
    env = {"PATH": "/usr/bin", "LD_LIBRARY_PATH": "/mine"}
    _linux_runtime_env(env, str(bin_dir))
    assert env["PATH"].split(os.pathsep)[:2] == [str(bin_dir / "INTEL" / "bin"), "/usr/bin"]
    assert env["LD_LIBRARY_PATH"].split(os.pathsep) == [str(bin_dir / "INTEL" / "lib"), "/mine"]   # the user's entry is kept
    assert env["FI_PROVIDER_PATH"] == str(bin_dir / "INTEL" / "prov") and env["OMP_NUM_THREADS"] == "4"


def test_openmpi_runtime_environment(tmp_path):
    bin_dir = _fake_install(tmp_path, "openmpi_64")
    env = {"PATH": "/usr/bin"}
    _linux_runtime_env(env, str(bin_dir))
    assert env["OPAL_PREFIX"] == str(bin_dir / "openmpi_64")
    assert env["LD_LIBRARY_PATH"] == str(bin_dir / "openmpi_64" / "lib")


def test_user_settings_win_and_other_layouts_are_left_alone(tmp_path):
    bin_dir = _fake_install(tmp_path, "INTEL")
    env = {"FI_PROVIDER_PATH": "/custom", "OMP_NUM_THREADS": "8"}
    _linux_runtime_env(env, str(bin_dir))
    assert env["FI_PROVIDER_PATH"] == "/custom" and env["OMP_NUM_THREADS"] == "8"
    plain = tmp_path / "plain"
    plain.mkdir()
    env2 = {"PATH": "/usr/bin"}
    _linux_runtime_env(env2, str(plain))
    assert env2 == {"PATH": "/usr/bin"}


def test_version_probe_uses_the_runtime_environment(tmp_path):
    bin_dir = _fake_install(tmp_path, "INTEL")
    if os.name != "nt":
        env = installs._bin_env(bin_dir / "fds")
        assert str(bin_dir / "INTEL" / "lib") in env["LD_LIBRARY_PATH"].split(os.pathsep)

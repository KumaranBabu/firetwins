"""Overlay patches: build (packaging/build_patch.py), verify/apply/remove (pyfds_boot), the start-up guard and the import hook."""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

import pyfds_boot

ROOT = Path(__file__).resolve().parents[2]
BASE = {"version": "0.3.0", "python": pyfds_boot.python_tag()}


def _builder():
    spec = importlib.util.spec_from_file_location("build_patch", ROOT / "packaging" / "build_patch.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def user(tmp_path, monkeypatch):
    monkeypatch.setenv("PYFDS_USER_DIR", str(tmp_path / "user"))
    monkeypatch.setenv("PYFDS_BASE_VERSION", "0.3.0")
    monkeypatch.setattr(pyfds_boot, "STATUS", "none")
    monkeypatch.setattr(pyfds_boot, "ACTIVE", None)
    return tmp_path / "user"


@pytest.fixture
def patch_file(tmp_path):
    """A patch with a new module and a replacement of the real pyfds.core.events."""
    src = tmp_path / "src" / "pyfds"
    (src / "core").mkdir(parents=True)
    (src / "zz_probe.py").write_text("VALUE = 42\n", encoding="utf-8")
    shutil.copy(ROOT / "src" / "pyfds" / "core" / "events.py", src / "core" / "events.py")
    with open(src / "core" / "events.py", "a", encoding="utf-8") as f:
        f.write("\nPATCHED = True\n")
    return _builder().build(1, "0.3.0", tmp_path / "out", source=tmp_path / "src", protect=False)


def test_build_writes_a_manifest_with_hashes_and_a_sha_file(patch_file):
    with zipfile.ZipFile(patch_file) as zf:
        manifest = json.loads(zf.read("manifest.json"))
    assert manifest["base_version"] == "0.3.0" and manifest["number"] == 1 and manifest["python"] == pyfds_boot.python_tag()
    assert set(manifest["files"]) == {"pyfds/zz_probe.pyc", "pyfds/core/events.pyc"}
    side = patch_file.with_name(patch_file.name + ".sha256").read_text()
    assert side.split()[0] == pyfds_boot.sha256_file(patch_file)


def test_apply_stores_the_patch_and_marks_it_active(user, patch_file):
    info = pyfds_boot.apply_patch(patch_file)
    assert info["number"] == 1 and info["files"] == 2
    assert (user / "patches" / "pyfds-patch-1.pyfdspatch").is_file()
    assert pyfds_boot.active_patch()["sha256"] == pyfds_boot.sha256_file(patch_file)


def test_a_newer_patch_replaces_the_older_one(user, patch_file, tmp_path):
    pyfds_boot.apply_patch(patch_file)
    src = tmp_path / "src"
    newer = _builder().build(2, "0.3.0", tmp_path / "out2", source=src, protect=False)
    pyfds_boot.apply_patch(newer)
    assert [p.name for p in (user / "patches").glob("*.pyfdspatch")] == ["pyfds-patch-2.pyfdspatch"]
    assert pyfds_boot.active_patch()["number"] == 2


def test_wrong_base_version_is_refused(user, patch_file, monkeypatch):
    monkeypatch.setenv("PYFDS_BASE_VERSION", "0.4.0")
    with pytest.raises(pyfds_boot.PatchError, match="0.3.0.*0.4.0"):
        pyfds_boot.apply_patch(patch_file)


def test_not_a_packaged_install_is_refused(user, patch_file, monkeypatch):
    monkeypatch.delenv("PYFDS_BASE_VERSION")
    with pytest.raises(pyfds_boot.PatchError, match="not a packaged"):
        pyfds_boot.apply_patch(patch_file)


def test_a_damaged_member_is_refused(user, patch_file, tmp_path):
    bad = tmp_path / "bad.pyfdspatch"
    with zipfile.ZipFile(patch_file) as src, zipfile.ZipFile(bad, "w") as dst:
        for item in src.infolist():
            data = src.read(item.filename)
            dst.writestr(item.filename, data + b"x" if item.filename.endswith("zz_probe.pyc") else data)
    with pytest.raises(pyfds_boot.PatchError, match="checksum"):
        pyfds_boot.apply_patch(bad)


def test_unlisted_or_unsafe_entries_are_refused(user, patch_file, tmp_path):
    extra = tmp_path / "extra.pyfdspatch"
    shutil.copy(patch_file, extra)
    with zipfile.ZipFile(extra, "a") as zf:
        zf.writestr("pyfds/evil.pyc", b"x")
    with pytest.raises(pyfds_boot.PatchError, match="do not match"):
        pyfds_boot.apply_patch(extra)
    manifest = {"product": "pyfds", "format": 1, "number": 9, "base_version": "0.3.0", "python": pyfds_boot.python_tag(),
                "files": {"../evil.pyc": "0" * 64}}
    evil = tmp_path / "evil.pyfdspatch"
    with zipfile.ZipFile(evil, "w") as zf:
        zf.writestr("manifest.json", json.dumps(manifest))
        zf.writestr("../evil.pyc", b"x")
    with pytest.raises(pyfds_boot.PatchError, match="not allowed"):
        pyfds_boot.apply_patch(evil)


def test_garbage_files_are_refused(user, tmp_path):
    junk = tmp_path / "junk.pyfdspatch"
    junk.write_bytes(b"not a zip")
    with pytest.raises(pyfds_boot.PatchError, match="not a valid"):
        pyfds_boot.apply_patch(junk)


def test_remove_returns_to_the_original(user, patch_file):
    pyfds_boot.apply_patch(patch_file)
    assert pyfds_boot.remove_patch() is True
    assert pyfds_boot.active_patch() is None and not list((user / "patches").glob("*.pyfdspatch"))
    assert pyfds_boot.remove_patch() is False


def test_a_tampered_stored_patch_is_not_used(user, patch_file):
    pyfds_boot.apply_patch(patch_file)
    stored = user / "patches" / "pyfds-patch-1.pyfdspatch"
    stored.write_bytes(stored.read_bytes() + b"tamper")
    assert pyfds_boot.active_patch() is None


def test_two_unfinished_starts_switch_the_patch_off(user, patch_file, monkeypatch):
    pyfds_boot.apply_patch(patch_file)
    monkeypatch.setattr(sys, "meta_path", list(sys.meta_path))               # boot() installs a finder: undo afterwards
    assert pyfds_boot.boot() == "active"                                      # start 1 never reaches started_ok()
    assert pyfds_boot.boot() == "active"                                      # start 2 neither
    assert pyfds_boot.boot() == "rolled-back"                                 # start 3: dropped
    assert (user / "patches" / "active.json.failed").exists() and pyfds_boot.active_patch() is None


def test_a_good_start_resets_the_guard(user, patch_file, monkeypatch):
    pyfds_boot.apply_patch(patch_file)
    monkeypatch.setattr(sys, "meta_path", list(sys.meta_path))
    for _ in range(4):
        assert pyfds_boot.boot() == "active"
        pyfds_boot.started_ok()


def test_no_patch_switch_and_source_runs_are_left_alone(user, patch_file, monkeypatch):
    pyfds_boot.apply_patch(patch_file)
    monkeypatch.setenv("PYFDS_NO_PATCH", "1")
    assert pyfds_boot.boot() == "disabled"
    monkeypatch.delenv("PYFDS_NO_PATCH")
    monkeypatch.delenv("PYFDS_BASE_VERSION")
    assert pyfds_boot.boot() == "none"


def test_the_import_hook_serves_new_and_replaced_modules_before_the_originals(user, patch_file):
    pyfds_boot.apply_patch(patch_file)
    code = ("import pyfds_boot; print(pyfds_boot.boot()); import pyfds.zz_probe as p, pyfds.core.events as e; "
            "print(p.VALUE, e.PATCHED, p.__file__.endswith('zz_probe.pyc'))")
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), PYTHONDONTWRITEBYTECODE="1")
    out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr
    assert out.stdout.split() == ["active", "42", "True", "True"]


def test_without_the_patch_the_original_module_is_used(user):
    code = "import pyfds_boot; print(pyfds_boot.boot()); import pyfds.core.events as e; print(hasattr(e, 'PATCHED'))"
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), PYTHONDONTWRITEBYTECODE="1")
    out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=120)
    assert out.stdout.split() == ["none", "False"]


def test_patch_dialog_applies_and_removes(user, patch_file, monkeypatch):
    from PySide6.QtWidgets import QApplication, QMessageBox
    from pyfds.gui.patch_dialog import PatchDialog
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: None)
    dlg = PatchDialog()
    assert dlg.apply_button.isEnabled() and not dlg.remove_button.isEnabled()
    assert dlg.apply_file(str(patch_file))["number"] == 1
    assert dlg.remove_button.isEnabled() and "Waiting for restart: patch 1" in dlg.state.text()
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    dlg.remove()
    assert not dlg.remove_button.isEnabled() and pyfds_boot.active_patch() is None
    assert app is not None


def test_a_patched_package_still_reaches_the_modules_that_are_not_in_the_patch(user, tmp_path):
    """Replacing pyfds/__init__.py (or a subpackage's) must not hide the packaged submodules (the bug seen in the frozen exe)."""
    src = tmp_path / "src2" / "pyfds"
    (src / "core").mkdir(parents=True)
    shutil.copy(ROOT / "src" / "pyfds" / "__init__.py", src / "__init__.py")
    with open(src / "__init__.py", "a", encoding="utf-8") as f:
        f.write("\nPATCHED_INIT = True\n")
    shutil.copy(ROOT / "src" / "pyfds" / "core" / "__init__.py", src / "core" / "__init__.py")
    with open(src / "core" / "__init__.py", "a", encoding="utf-8") as f:
        f.write("\nPATCHED_CORE = True\n")
    pyfds_boot.apply_patch(_builder().build(1, "0.3.0", tmp_path / "out3", source=tmp_path / "src2", protect=False))
    code = ("import pyfds_boot; print(pyfds_boot.boot()); import pyfds, pyfds.api, pyfds.core.events, pyfds.core; "
            "print(pyfds.PATCHED_INIT, pyfds.core.PATCHED_CORE, pyfds.__file__.endswith('__init__.pyc'))")
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), PYTHONDONTWRITEBYTECODE="1")
    out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr
    assert out.stdout.split() == ["active", "True", "True", "True"]

"""Start-up helpers that must run BEFORE the ``pyfds`` package is imported (so this module uses the standard library only).

* ``user_dir()``       where settings, libraries, logs and patches live (one definition, also used by ``pyfds.core.config``).
* the overlay patch    a ``.pyfdspatch`` file is a zip of compiled ``pyfds`` modules plus a ``manifest.json``. ``apply_patch`` checks
                       it and stores it in ``<user_dir>/patches``; ``boot()`` (called by ``main.py`` first thing) puts an import hook in
                       front of the packaged modules so the patched ones win. The installed program is never modified; ``remove_patch``
                       (or ``--no-patch`` on the command line) returns to the original.
* a start-up guard     if a patched start never reaches the main window twice in a row, the patch is switched off by itself.

Build patches with ``packaging/build_patch.py``. A patch carries Python code only: new libraries, compiled extensions or a new
Python version need a full installer.
"""
from __future__ import annotations

import hashlib
import importlib.machinery
import json
import os
import shutil
import sys
import time
import zipfile
from pathlib import Path
from typing import Dict, Optional

PATCH_SUFFIX = ".pyfdspatch"
PATCH_FORMAT = 1
MAX_FAILED_STARTS = 2                  # a patched start that does not reach the main window this many times in a row is dropped

#: Outcome of ``boot()``: "none" | "disabled" | "active" | "rolled-back" | "rejected: <why>" ; ``ACTIVE`` describes the patch when active.
STATUS = "none"
ACTIVE: Optional[dict] = None


class PatchError(Exception):
    """A patch file that must not be used; the message says why in plain words."""


def frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def package_app_id() -> str:
    """Microsoft Store / MSIX build: the Application id of the tile that started this process ("FireTwins" or "FireTwinsResults");
    "" when the program is not packaged. (A manifest <Application> cannot carry arguments, so tiles are told apart by this id.)"""
    if sys.platform != "win32":
        return ""
    try:
        import ctypes
        from ctypes import wintypes
        n = wintypes.UINT(256)
        buf = ctypes.create_unicode_buffer(256)
        if ctypes.windll.kernel32.GetCurrentApplicationUserModelId(ctypes.byref(n), buf) != 0:   # APPMODEL_ERROR_NO_APPLICATION
            return ""
        return buf.value.rpartition("!")[2]
    except Exception:
        return ""


def store_edition() -> bool:
    """True in the Microsoft Store (MSIX) build. Store policy: the program is updated only by the Store, so the overlay patches and
    the Check for Updates entry are switched off. ``PYFDS_STORE_EDITION=1`` forces it (tests)."""
    return bool(os.environ.get("PYFDS_STORE_EDITION")) or bool(package_app_id())


def user_dir() -> Path:
    """``$PYFDS_USER_DIR``; else ``%LOCALAPPDATA%\\FireTwins`` for the packaged program (it may sit in a read-only folder);
    else ``user_data/`` beside the source checkout."""
    base = os.environ.get("PYFDS_USER_DIR")
    if base:
        return Path(base)
    if frozen():
        if sys.platform == "win32":
            root = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
            new, old = Path(root) / "FireTwins", Path(root) / "PyFDS"       # old name = versions before the rename: keep their library
            return old if old.is_dir() and not new.exists() else new
        if sys.platform == "darwin":
            return Path.home() / "Library" / "Application Support" / "FireTwins"
        return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "pyfds"
    return Path(__file__).resolve().parents[1] / "user_data"


def patches_dir() -> Path:
    return user_dir() / "patches"


def python_tag() -> str:
    return f"{sys.version_info[0]}.{sys.version_info[1]}"


def base_info() -> Optional[dict]:
    """What the packaged program was built from (``{"version": ..., "python": ...}``); None when running from source.
    ``PYFDS_BASE_VERSION`` stands in for it in tests."""
    fake = os.environ.get("PYFDS_BASE_VERSION")
    if fake:
        return {"version": fake, "python": python_tag()}
    if frozen():
        try:
            return json.loads((Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "pyfds_base.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
    return None


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _safe_member(name: str) -> bool:
    p = name.replace("\\", "/")
    return bool(p) and not p.startswith("/") and ":" not in p and ".." not in p.split("/")


def verify_patch(path, base: Optional[dict] = None) -> dict:
    """Check a patch file completely (zip, manifest, Python version, base version, every file's SHA-256); return the manifest."""
    path = Path(path)
    base = base if base is not None else base_info()
    if base is None:
        raise PatchError("This copy of FireTwins is not a packaged installation, so patches do not apply to it.")
    try:
        zf = zipfile.ZipFile(path)
    except (OSError, zipfile.BadZipFile):
        raise PatchError("The file is not a valid FireTwins patch (it cannot be opened as an archive).") from None
    with zf:
        try:
            manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        except (KeyError, ValueError):
            raise PatchError("The file is not a FireTwins patch (manifest.json is missing or unreadable).") from None
        if manifest.get("product") != "pyfds" or manifest.get("format") != PATCH_FORMAT:
            raise PatchError("The file is not a FireTwins patch of a format this version understands.")
        if manifest.get("python") != python_tag():
            raise PatchError(f"The patch was built for Python {manifest.get('python')}, this program runs Python {python_tag()}.")
        if manifest.get("base_version") != base.get("version"):
            raise PatchError(f"The patch is for FireTwins {manifest.get('base_version')}, this is FireTwins {base.get('version')}. "
                             "Ask for the patch that matches this version.")
        files: Dict[str, str] = manifest.get("files") or {}
        names = [n for n in zf.namelist() if n != "manifest.json" and not n.endswith("/")]
        if not files or sorted(names) != sorted(files):
            raise PatchError("The patch contents do not match its manifest (the file is damaged or was altered).")
        for name, digest in files.items():
            if not _safe_member(name) or not name.startswith("pyfds/") or not name.endswith((".pyc", ".py")):
                raise PatchError(f"The patch contains an entry that is not allowed: {name}")
            if hashlib.sha256(zf.read(name)).hexdigest() != digest:
                raise PatchError(f"The patch is damaged: {name} fails its checksum.")
    return manifest


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def apply_patch(path, base: Optional[dict] = None) -> dict:
    """Verify *path*, store it, and make it the active patch (it takes effect at the next start). Returns its description."""
    if store_edition():
        raise PatchError("This copy of FireTwins comes from the Microsoft Store and is updated only through the Store; patches are not used.")
    manifest = verify_patch(path, base)
    folder = patches_dir()
    folder.mkdir(parents=True, exist_ok=True)
    stored =folder / f"pyfds-patch-{manifest['number']}{PATCH_SUFFIX}"
    if Path(path).resolve() != stored.resolve():
        tmp = stored.with_name(stored.name + ".tmp")
        shutil.copyfile(path, tmp)
        os.replace(tmp, stored)
    info = {"file": stored.name, "sha256": sha256_file(stored), "number": manifest["number"],
            "base_version": manifest["base_version"], "created": manifest.get("created", ""),
            "files": len(manifest["files"]), "applied": time.strftime("%Y-%m-%d %H:%M:%S")}
    _write_json(folder / "active.json", info)
    (folder / "booting.json").unlink(missing_ok=True)
    for old in folder.glob("*" + PATCH_SUFFIX):                        # only the active patch is kept
        if old.name != stored.name:
            old.unlink(missing_ok=True)
    return info


def remove_patch() -> bool:
    """Go back to the original program at the next start. True when a patch was active."""
    folder = patches_dir()
    had = (folder / "active.json").exists()
    (folder / "active.json").unlink(missing_ok=True)
    (folder / "booting.json").unlink(missing_ok=True)
    for old in folder.glob("*" + PATCH_SUFFIX):
        old.unlink(missing_ok=True)
    return had


def active_patch(base: Optional[dict] = None) -> Optional[dict]:
    """The stored patch's description when it is intact and fits this program, else None."""
    base = base if base is not None else base_info()
    folder = patches_dir()
    try:
        info = json.loads((folder / "active.json").read_text(encoding="utf-8"))
        stored = folder / info["file"]
        if base is None or info["base_version"] != base.get("version") or sha256_file(stored) != info["sha256"]:
            return None
        with zipfile.ZipFile(stored) as zf:
            if json.loads(zf.read("manifest.json").decode("utf-8")).get("python") != python_tag():
                return None
    except (OSError, ValueError, KeyError, zipfile.BadZipFile):
        return None
    info["path"] = str(stored)
    return info


class _PatchFinder:
    """Meta-path finder that answers for the modules inside the patch, ahead of the ones packed in the program."""

    def __init__(self, archive: str, names: set):
        self.archive = archive
        self.names = names

    def find_spec(self, fullname, path=None, target=None):
        if fullname not in self.names:
            return None
        parent = self.archive + os.sep + os.sep.join(fullname.split(".")[:-1]) if "." in fullname else self.archive
        spec = importlib.machinery.PathFinder.find_spec(fullname, [parent])
        if spec is not None and spec.submodule_search_locations is not None:
            # A patched package must still reach its modules that are NOT in the patch: keep the original locations on its
            # search path (the packaged program finds its modules through the parent's __path__).
            outside = [p for p in (path if path is not None else sys.path) if not str(p).startswith(self.archive)]
            original = importlib.machinery.PathFinder.find_spec(fullname, outside)
            for location in (original.submodule_search_locations or []) if original is not None else []:
                if location not in spec.submodule_search_locations:
                    spec.submodule_search_locations.append(location)
        return spec


def _module_names(archive: str) -> set:
    names = set()
    with zipfile.ZipFile(archive) as zf:
        for n in zf.namelist():
            if n.endswith((".pyc", ".py")) and n.startswith("pyfds/"):    # .py = PyArmor-protected module
                mod = n[: n.rindex(".")].replace("/", ".")
                names.add(mod[: -len(".__init__")] if mod.endswith(".__init__") else mod)
    return names


def boot() -> str:
    """Install the active patch, if any. Call first thing, before ``import pyfds``. Returns (and stores in ``STATUS``) what happened."""
    global STATUS, ACTIVE
    if "--no-patch" in sys.argv or os.environ.get("PYFDS_NO_PATCH") or store_edition():
        STATUS = "disabled"
        return STATUS
    base = base_info()
    if base is None:
        STATUS = "none"
        return STATUS
    folder = patches_dir()
    info = active_patch(base)
    if info is None:
        STATUS = "rejected: the stored patch is damaged or does not fit this version" if (folder / "active.json").exists() else "none"
        return STATUS
    guard = folder / "booting.json"
    try:
        failed = int(json.loads(guard.read_text(encoding="utf-8")).get("count", 0))
    except (OSError, ValueError, AttributeError):
        failed = 0
    if failed >= MAX_FAILED_STARTS:
        (folder / "active.json").replace(folder / "active.json.failed")
        guard.unlink(missing_ok=True)
        STATUS = "rolled-back"
        return STATUS
    try:
        _write_json(guard, {"count": failed + 1, "patch": info["number"]})
        names = _module_names(info["path"])
    except (OSError, zipfile.BadZipFile) as exc:
        STATUS = f"rejected: {exc}"
        return STATUS
    sys.meta_path.insert(0, _PatchFinder(info["path"], names))
    ACTIVE = info
    STATUS = "active"
    return STATUS


def started_ok() -> None:
    """The main window is up: this start counts as good (clears the failed-start counter)."""
    try:
        (patches_dir() / "booting.json").unlink(missing_ok=True)
    except OSError:
        pass

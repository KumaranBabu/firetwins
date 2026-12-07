"""Start-up helpers that must run BEFORE the ``pyfds`` package is imported (so this module uses the standard library only).

* ``user_dir()``       where settings, libraries and logs live (one definition, also used by ``pyfds.core.config``).
* ``base_info()``      what the packaged program was built from.
* ``store_edition()``  whether this is the Microsoft Store build.

The program is updated only by installing a newer version (installer from the GitHub release, or the Store). The earlier overlay-patch
mechanism (``.pyfdspatch``) was retired: a patch is code that runs with the user's rights and nothing authenticated it.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Optional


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
    """True in the Microsoft Store (MSIX) build. Store policy: the program is updated only by the Store, so the Check for Updates
    entry is switched off. ``PYFDS_STORE_EDITION=1`` forces it (tests)."""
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


def base_info() -> Optional[dict]:
    """What the packaged program was built from (``{"version": ..., "python": ...}``); None when running from source.
    ``PYFDS_BASE_VERSION`` stands in for it in tests."""
    fake = os.environ.get("PYFDS_BASE_VERSION")
    if fake:
        return {"version": fake}
    if frozen():
        try:
            return json.loads((Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "pyfds_base.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
    return None

"""Trust list for the add-ons folder: a Python file dropped into ``<user data>/addons`` is code that runs with the user's rights,
so it is loaded only after the user approved that exact content. Approval is stored as a SHA-256 fingerprint, so a file (or a
package) that changes afterwards has to be approved again.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
from pathlib import Path
from typing import Dict, List

logger = logging.getLogger(__name__)


def trust_file() -> Path:
    import pyfds_boot
    return Path(pyfds_boot.user_dir()) / "addons_trusted.json"


def entry_of(py_file: Path) -> Path:
    """What the user approves: a single ``x.py``, or the whole package folder for an ``__init__.py``."""
    py_file = Path(py_file)
    return py_file.parent if py_file.name == "__init__.py" else py_file


def fingerprint(entry: Path) -> str:
    entry = Path(entry)
    h = hashlib.sha256()
    files = sorted(entry.rglob("*.py")) if entry.is_dir() else [entry]
    for f in files:
        h.update(str(f.relative_to(entry) if entry.is_dir() else f.name).encode("utf-8") + b"\0")
        h.update(f.read_bytes() + b"\0")
    return h.hexdigest()


def _load(store: Path) -> Dict[str, str]:
    try:
        data = json.loads(store.read_text(encoding="utf-8"))
        return {str(k): str(v) for k, v in data.items()} if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _key(entry: Path) -> str:
    return str(Path(entry).resolve())


def is_trusted(entry: Path, store: Path = None) -> bool:
    try:
        return _load(store or trust_file()).get(_key(entry)) == fingerprint(entry)
    except OSError:
        return False


def trust(entry: Path, store: Path = None) -> None:
    store = store or trust_file()
    data = _load(store)
    data[_key(entry)] = fingerprint(entry)
    store.parent.mkdir(parents=True, exist_ok=True)
    tmp = store.with_name(store.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=1), encoding="utf-8")
    os.replace(tmp, store)


def untrusted_entries(folder: Path, store: Path = None) -> List[Path]:
    """Python files and packages in *folder* that are not approved (or changed since they were)."""
    folder = Path(folder)
    if not folder.is_dir():
        return []
    entries = [p for p in sorted(folder.glob("*.py")) if not p.name.startswith("_")]
    entries += [p.parent for p in sorted(folder.glob("*/__init__.py"))]
    return [e for e in entries if not is_trusted(e, store)]

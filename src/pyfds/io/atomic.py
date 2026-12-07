"""Write a file so that a crash or a full disk never leaves a half-written project behind."""
from __future__ import annotations

import os
import tempfile
import zipfile
from pathlib import Path


def write_project_zip(path, json_bytes: bytes) -> None:
    """Write ``project.json`` into a zip at *path*: first to a temporary file in the same folder, then
    ``os.replace`` onto the target, so the old file stays intact until the new one is complete."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".~save_", suffix=".tmp", dir=str(target.parent))
    try:
        with os.fdopen(fd, "wb") as fh, zipfile.ZipFile(fh, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("project.json", json_bytes)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, target)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise

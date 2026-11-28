"""Protect the pyfds package with PyArmor:  python packaging/obfuscate.py [out_dir]   (default: build/obf)

Writes ``<out>/pyfds`` (obfuscated modules) and ``<out>/pyarmor_runtime_000000``; build_windows.py picks it up through PYFDS_OBF."""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    return main_to(Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "build" / "obf")


def main_to(out: Path) -> int:
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    rc = subprocess.call([sys.executable, "-m", "pyarmor.cli", "gen", "-r", "-O", str(out), str(ROOT / "src" / "pyfds")], cwd=ROOT)
    if rc == 0:                              # non-.py files of the package (none today) are copied unchanged
        for f in (ROOT / "src" / "pyfds").rglob("*"):
            if f.is_file() and f.suffix not in (".py", ".pyc") and "__pycache__" not in f.parts:
                dst = out / "pyfds" / f.relative_to(ROOT / "src" / "pyfds")
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, dst)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())

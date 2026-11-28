"""Build an overlay patch for an installed FireTwins:  python packaging/build_patch.py --number 1 [--base 0.3.0] [--since <git-ref>] [--out dist]

Writes ``<out>/FireTwins-<base>-patch<number>.pyfdspatch`` (+ a ``.sha256`` text file to send alongside). The patch is a zip of the compiled
``pyfds`` modules and a manifest with each file's SHA-256; the installed program loads it in front of its own modules (see
``src/pyfds_boot.py``). Rules of thumb:

* ``--base`` is the version of the INSTALLED program the patch is for (default: the version in pyproject.toml). A patch is refused on
  any other version, so keep one build per released base.
* Patches are cumulative: by default every module is included, so only the newest patch has to be applied. ``--since <ref>`` keeps
  only the modules changed since that git ref (smaller, still applies to the same base).
* Run it with the SAME Python as the packaged program (the ``agent`` conda env): the patch holds bytecode, which is tied to the
  Python minor version (checked when the patch is applied).
* Code only: new/updated libraries, compiled extensions or a new Python version need a full installer.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import py_compile
import re
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pyfds_boot  # noqa: E402  (stdlib-only; shares the format constants with the loader)


def project_version() -> str:
    m = re.search(r'^version\s*=\s*"(.+?)"', (ROOT / "pyproject.toml").read_text(encoding="utf-8"), re.M)
    return m.group(1) if m else "0.0.0"


def changed_since(ref: str) -> set:
    out = subprocess.run(["git", "diff", "--name-only", "--diff-filter=AMR", ref, "--", "src/pyfds"], cwd=ROOT,
                         capture_output=True, text=True, check=True).stdout
    return {line.strip() for line in out.splitlines() if line.strip().endswith(".py")}


def protected_tree(tmp: Path) -> Path:
    """Obfuscate the whole pyfds package with PyArmor (same runtime as the installed program) into ``tmp``; return the folder."""
    import obfuscate
    if obfuscate.main_to(tmp) != 0:
        raise SystemExit("PyArmor failed - cannot build a protected patch (use --plain for an unprotected one)")
    return tmp


def build(number: int, base: str, out_dir: Path, since: str = "", source: Path = SRC, protect: bool = True) -> Path:
    files = sorted(p for p in (source / "pyfds").rglob("*.py"))
    if since:
        keep = changed_since(since)
        files = [p for p in files if p.relative_to(source).as_posix() in {k[len("src/"):] for k in keep}]
        if not files:
            raise SystemExit(f"nothing under src/pyfds changed since {since}")
    entries = {}
    with tempfile.TemporaryDirectory() as tmp:
        obf = protected_tree(Path(tmp) / "obf") if protect else None
        for p in files:
            rel = p.relative_to(source).as_posix()                      # pyfds/gui/x.py
            if obf is not None:                                         # protected: ship the obfuscated .py (the exe holds the runtime)
                entries[rel] = (obf / rel).read_bytes()
                continue
            pyc = Path(tmp) / (rel[:-3].replace("/", "__") + ".pyc")
            py_compile.compile(str(p), cfile=str(pyc), dfile=rel, doraise=True,
                               invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)
            entries[rel[:-3] + ".pyc"] = pyc.read_bytes()
    manifest = {"product": "pyfds", "format": pyfds_boot.PATCH_FORMAT, "number": number, "base_version": base,
                "python": pyfds_boot.python_tag(), "created": time.strftime("%Y-%m-%d %H:%M:%S"),
                "since": since or None, "files": {n: hashlib.sha256(b).hexdigest() for n, b in entries.items()}}
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"FireTwins-{base}-patch{number}{pyfds_boot.PATCH_SUFFIX}"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        zf.writestr("manifest.json", json.dumps(manifest, indent=1))
        for name, data in entries.items():
            zf.writestr(name, data)
    digest = pyfds_boot.sha256_file(target)
    (target.with_name(target.name + ".sha256")).write_text(f"{digest}  {target.name}\n", encoding="utf-8")
    return target


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--number", type=int, required=True, help="patch number (1, 2, ...); higher replaces lower")
    ap.add_argument("--base", default=project_version(), help="version of the installed program this patch is for")
    ap.add_argument("--since", default="", help="only modules changed since this git ref")
    ap.add_argument("--plain", action="store_true", help="ship readable bytecode instead of PyArmor-protected modules")
    ap.add_argument("--out", default=str(ROOT / "dist"), help="output folder (default dist/)")
    a = ap.parse_args()
    target = build(a.number, a.base, Path(a.out), a.since, protect=not a.plain)
    manifest = json.loads(zipfile.ZipFile(target).read("manifest.json"))
    print(f"{target}\n  {len(manifest['files'])} modules, {target.stat().st_size / 1e6:.2f} MB, base {a.base}, python {manifest['python']}")
    print(f"  sha256 {pyfds_boot.sha256_file(target)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

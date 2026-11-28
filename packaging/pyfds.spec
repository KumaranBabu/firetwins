# PyInstaller spec for FireTwins: ONE self-contained exe (Python runtime + all libraries inside).
#   FireTwins.exe            the FDS model editor and run launcher
#   FireTwins.exe --results  the Smokeview-style results viewer (the editor starts it this way)
# Build:  python packaging/build_windows.py        (output: dist/FireTwins.exe)
# FDS and Smokeview are not packed: put the fds_smv folder next to FireTwins.exe, or set the FDS path in Preferences.
# A onefile exe unpacks itself into the TEMP folder on every start (the user's TEMP is on F:), so the first window takes a while.
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = Path(SPECPATH).parent
import os as _os, sys as _sys
_OBF = _os.environ.get("PYFDS_OBF")          # folder made by packaging/obfuscate.py: PyArmor-protected pyfds + runtime
if _OBF:
    _sys.path.insert(0, _OBF)                # collect_submodules("pyfds") and the analysis then see the protected package
hidden = collect_submodules("pyfds") + collect_submodules("pyvistaqt") + collect_submodules("qtpy") + ["PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets"] + (["pyarmor_runtime_000000"] if _OBF else [])
def _plain_imports():
    """Third-party and stdlib modules imported by the PLAIN sources: PyArmor hides them from PyInstaller's analysis of the protected modules."""
    import ast
    found = set()
    for f in (ROOT / "src" / "pyfds").rglob("*.py"):
        try:
            tree = ast.parse(f.read_text(encoding="utf-8"))
        except (SyntaxError, UnicodeDecodeError):
            continue
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                found.update(a.name for a in n.names)
            elif isinstance(n, ast.ImportFrom) and n.level == 0 and n.module:
                found.add(n.module)
                found.update(f"{n.module}.{a.name}" for a in n.names if a.name != "*")
    return sorted(m for m in found if m.split(".")[0] not in ("pyfds", "pyarmor_runtime_000000"))   # stdlib too: it is hidden as well


if _OBF:
    hidden += _plain_imports()
datas = collect_data_files("pyvista") + collect_data_files("imageio_ffmpeg")
binaries = []
# what this build is made from: overlay patches (src/pyfds_boot.py) are only accepted for this exact version
import json, re, sys, time
_version = re.search(r'^version\s*=\s*"(.+?)"', (ROOT / "pyproject.toml").read_text(encoding="utf-8"), re.M).group(1)
_base = Path(SPECPATH) / "pyfds_base.json"
_base.write_text(json.dumps({"version": _version, "python": f"{sys.version_info[0]}.{sys.version_info[1]}",
                             "built": time.strftime("%Y-%m-%d %H:%M:%S")}), encoding="utf-8")
datas.append((str(_base), "."))
# licence texts must travel with every binary (GPL-3.0-or-later core; third-party and add-on notices); Help > About points here
for _lic in ("LICENSE", "THIRD-PARTY-NOTICES.md", "ADDITIONAL-PERMISSION.md"):
    if (ROOT / _lic).exists():
        datas.append((str(ROOT / _lic), "licenses"))
    else:
        raise SystemExit(f"{_lic} is missing from the repo root: a build must carry the licence files")
try:
    import imageio_ffmpeg
    binaries.append((imageio_ffmpeg.get_ffmpeg_exe(), "imageio_ffmpeg/binaries"))
except Exception:
    pass

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=([_OBF] if _OBF else []) + [str(ROOT / "src")],
    binaries=binaries,
    datas=datas,
    hiddenimports=hidden,
    excludes=["tkinter", "pytest", "IPython", "notebook", "PyQt5", "PyQt6", "cv2", "numba", "llvmlite"],
)
# conda's unversioned icuuc.dll (versioned exports) would shadow the Windows one that Qt6Core imports -> "DLL load failed while importing QtCore"
a.binaries = [b for b in a.binaries if _os.path.basename(b[0]).lower() != "icuuc.dll"]
# Microsoft Store certification (WACK "Archive files usage") rejects .gz/.tar archives in the package; neither is needed:
# matplotlib's sample_data (demo data) and dateutil's bundled zoneinfo tarball (Windows time zones come from the system).
a.datas = [d for d in a.datas if not (d[0].replace("\\", "/").endswith("dateutil-zoneinfo.tar.gz")
                                      or "mpl-data/sample_data/" in d[0].replace("\\", "/"))]
ICON = ROOT / "packaging" / "installer" / "pyfds.ico"
icon = str(ICON) if ICON.exists() else None
MANIFEST = str(ROOT / "packaging" / "pyfds.manifest")      # per-monitor DPI awareness (WACK "DPIAwarenessValidation")
import os
if os.environ.get("PYFDS_ONEDIR"):      # folder build: the installer (packaging/installer) packs it; starts in seconds
    exe = EXE(PYZ(a.pure), a.scripts, [], exclude_binaries=True, name="FireTwins", console=False, upx=False, icon=icon, manifest=MANIFEST)
    coll = COLLECT(exe, a.binaries, a.datas, name="FireTwins")
else:
    exe = EXE(PYZ(a.pure), a.scripts, a.binaries, a.datas, [], name="FireTwins", console=False, upx=False, icon=icon, manifest=MANIFEST)

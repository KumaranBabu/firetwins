"""Build the Windows application folder with PyInstaller: ``python packaging/build_windows.py [work_dir] [--onedir] [--protect]`` (--protect: PyArmor-obfuscate the pyfds package).

Output: ``<work_dir>/dist/FireTwins.exe``, one file holding the editor and (``FireTwins.exe --results``) the results viewer (default: ``dist/`` and ``build/`` in the repository, both gitignored).
Then put ``fds_smv/`` next to ``FireTwins.exe`` if the package should find FDS and Smokeview by itself."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main() -> int:
    args = [a for a in sys.argv[1:] if a not in ("--onedir", "--protect")]
    work = Path(args[0]).resolve() if args else HERE.parent
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
           "--distpath", str(work / "dist"), "--workpath", str(work / "build"), str(HERE / "pyfds.spec")]
    print(" ".join(cmd))
    env = dict(os.environ)
    if "--protect" in sys.argv:            # PyArmor-protected pyfds (packaging/obfuscate.py); patches then ship protected modules too
        obf = work / "build" / "obf"
        rc = subprocess.call([sys.executable, str(HERE / "obfuscate.py"), str(obf)])
        if rc:
            return rc
        env["PYFDS_OBF"] = str(obf)
    if "--onedir" in sys.argv:
        env["PYFDS_ONEDIR"] = "1"          # dist/FireTwins/ (folder) instead of dist/FireTwins.exe; the installer packs it
    env.setdefault("PYINSTALLER_CONFIG_DIR", str(work / "build" / ".pyinstaller"))     # its cache stays out of the user profile
    return subprocess.call(cmd, env=env)


if __name__ == "__main__":
    raise SystemExit(main())

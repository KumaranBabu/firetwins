"""Print the version from pyproject.toml (used by build_installer.bat)."""
import re
import sys
from pathlib import Path

m = re.search(r'^version\s*=\s*"(.+?)"', (Path(__file__).resolve().parents[2] / "pyproject.toml").read_text(encoding="utf-8"), re.M)
sys.stdout.write(m.group(1) if m else "0.0.0")

"""Help > About text (split out of test_main_window_part5 to keep that file under the size limit)."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")


def test_about_text_shows_version_and_contact_address():
    from pyfds import __version__
    from pyfds.gui.main_window.actions_tools_help import CONTACT_EMAIL, about_text
    text = about_text()
    assert "GNU General Public License" in text
    assert CONTACT_EMAIL == "firetwins.pyfds@gmail.com"
    assert f"mailto:{CONTACT_EMAIL}" in text and __version__ in text


def test_about_points_to_licenses_folder_and_repo_has_the_files():
    from pathlib import Path
    from pyfds.gui.main_window.actions_tools_help import about_text
    assert "licenses" in about_text()
    root = Path(__file__).resolve().parents[2]
    for name in ("LICENSE", "THIRD-PARTY-NOTICES.md", "ADDITIONAL-PERMISSION.md"):
        assert (root / name).exists(), name
    assert "licenses" in (root / "packaging" / "pyfds.spec").read_text(encoding="utf-8-sig")   # the spec copies them into the build

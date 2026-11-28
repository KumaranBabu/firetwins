"""Microsoft Store (MSIX) edition: updated only by the Store, so overlay patches and Check for Updates are switched off."""
import pytest

import pyfds_boot


def test_not_store_by_default(monkeypatch):
    monkeypatch.delenv("PYFDS_STORE_EDITION", raising=False)
    monkeypatch.setattr(pyfds_boot, "package_app_id", lambda: "")
    assert pyfds_boot.store_edition() is False


def test_package_identity_means_store(monkeypatch):
    monkeypatch.delenv("PYFDS_STORE_EDITION", raising=False)
    monkeypatch.setattr(pyfds_boot, "package_app_id", lambda: "FireTwins")
    assert pyfds_boot.store_edition() is True


def test_store_refuses_patches_and_boot_ignores_them(monkeypatch, tmp_path):
    monkeypatch.setenv("PYFDS_STORE_EDITION", "1")
    monkeypatch.delenv("PYFDS_NO_PATCH", raising=False)
    with pytest.raises(pyfds_boot.PatchError, match="Store"):
        pyfds_boot.apply_patch(tmp_path / "x.pyfdspatch")
    assert pyfds_boot.boot() == "disabled"


def test_store_help_menu_has_no_update_or_patch_entries(monkeypatch, qtbot_or_app=None):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from pyfds.gui.main_window import MainWindow

    def help_texts():
        win = MainWindow()
        menu = [m for m in win.menuBar().findChildren(type(win.menuBar().addMenu("x"))) if m.title() == "&Help"][0]
        texts = [a.text() for a in menu.actions()]
        win.close()
        return texts

    monkeypatch.setenv("PYFDS_STORE_EDITION", "1")
    store = help_texts()
    monkeypatch.delenv("PYFDS_STORE_EDITION")
    monkeypatch.setattr(pyfds_boot, "package_app_id", lambda: "")
    normal = help_texts()
    assert "&Check for Updates..." in normal and "Apply &Patch..." in normal
    assert "&Check for Updates..." not in store and "Apply &Patch..." not in store and "&About FireTwins" in store


def test_packaged_user_dir_follows_the_platform(monkeypatch, tmp_path):
    monkeypatch.delenv("PYFDS_USER_DIR", raising=False)
    monkeypatch.setattr("sys.frozen", True, raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    monkeypatch.setattr("sys.platform", "win32")
    assert pyfds_boot.user_dir() == tmp_path / "local" / "FireTwins"
    monkeypatch.setattr("sys.platform", "linux")
    assert pyfds_boot.user_dir() == tmp_path / "xdg" / "pyfds"
    monkeypatch.delenv("XDG_DATA_HOME")
    assert pyfds_boot.user_dir().parts[-3:] == (".local", "share", "pyfds")

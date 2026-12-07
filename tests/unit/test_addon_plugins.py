"""Add-on extension point: licence states, registry, discovery, and the main-window integration."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from pyfds.plugins import AddonAction, AddonBase, AddonDock, AddonPlugin, LicenceStatus, get_registry
from pyfds.plugins.addon import discover_addons, safe_licence_status, safe_list
from pyfds.plugins.base import PluginMetadata
from pyfds.plugins.loader import PluginRegistry


class _Addon(AddonBase):
    def __init__(self, name="demo", status=None, calls=None):
        self.metadata = PluginMetadata(name=name, version="1.2", description="a test add-on")
        self._status = status or LicenceStatus("trial", days_left=12)
        self.calls = calls if calls is not None else []

    def licence_status(self):
        return self._status

    def actions(self):
        return [AddonAction("Tools", "Demo action", lambda w: self.calls.append("action"), tooltip="does demo")]

    def docks(self):
        from PySide6.QtWidgets import QLabel
        return [AddonDock("DemoAddonDock", "Demo Panel", lambda w: QLabel("demo panel"), visible=True)]


# -- Qt-free ----------------------------------------------------------------------------------
def test_licence_status_states_and_text():
    assert LicenceStatus("licensed").usable and LicenceStatus("trial", 3).usable and LicenceStatus("free").usable
    for bad in ("expired", "invalid", "none"):
        assert not LicenceStatus(bad).usable
    assert "3 days left" in LicenceStatus("trial", 3).describe()
    assert "1 day left" in LicenceStatus("trial", 1).describe()
    with pytest.raises(ValueError):
        LicenceStatus("bogus")


def test_dock_area_is_checked():
    with pytest.raises(ValueError):
        AddonDock("x", "X", lambda w: None, area="middle")


def test_registry_finds_addons_only():
    reg = PluginRegistry()
    reg.register(_Addon())
    reg.register(type("Plain", (), {"name": "plain"})())
    assert [a.metadata.name for a in reg.get_addons()] == ["demo"]
    assert isinstance(reg.get("demo"), AddonPlugin)


def test_a_failing_licence_check_counts_as_invalid():
    class Broken(AddonBase):
        metadata = PluginMetadata(name="broken")

        def licence_status(self):
            raise RuntimeError("boom")

        def actions(self):
            raise RuntimeError("boom")

    b = Broken()
    assert safe_licence_status(b).state == "invalid"
    assert safe_list(b, "actions") == []


def test_discovery_loads_flagged_addon_files_from_a_folder(tmp_path, monkeypatch):
    monkeypatch.setenv("PYFDS_USER_DIR", str(tmp_path / "user"))
    (tmp_path / "hello_addon.py").write_text(
        "from pyfds.plugins.addon import AddonBase, LicenceStatus\n"
        "from pyfds.plugins.base import PluginMetadata\n"
        "PYFDS_PLUGIN = True\n"
        "class Hello(AddonBase):\n"
        "    metadata = PluginMetadata(name='hello-from-folder')\n"
        "    def licence_status(self):\n"
        "        return LicenceStatus('licensed')\n", encoding="utf8")
    (tmp_path / "not_a_plugin.py").write_text("x = 1\n", encoding="utf8")
    folder = tmp_path
    reg = PluginRegistry()
    discover_addons(reg, folder)
    assert "hello-from-folder" not in [a.metadata.name for a in reg.get_addons()]  # not approved yet: never executed
    from pyfds.plugins import trust
    trust.trust(folder / "hello_addon.py")
    reg = PluginRegistry()
    assert discover_addons(reg, folder) >= 1
    assert "hello-from-folder" in [a.metadata.name for a in reg.get_addons()]      # entry-point add-ons may be present too


def test_discovery_survives_a_missing_folder(tmp_path):
    assert discover_addons(PluginRegistry(), tmp_path / "nope") >= 0


# -- main window --------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def qapp():
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _window():
    from pyfds.api import FdsApi
    from pyfds.gui.main_window import MainWindow
    return MainWindow(FdsApi())


def _menu(win, title):
    for act in win.menuBar().actions():
        if act.menu() is not None and act.text().replace("&", "") == title:
            return act.menu()
    return None


def test_usable_addon_adds_working_menu_entry_and_dock(qapp):
    reg = get_registry()
    calls = []
    reg.register(_Addon("t-usable", calls=calls))
    try:
        win = _window()
        act = next(a for a in _menu(win, "Tools").actions() if a.text() == "Demo action")
        assert act.isEnabled() and act.toolTip() == "does demo"
        act.trigger()
        assert calls == ["action"]
        assert "DemoAddonDock" in win._addon_docks
        help_texts = [a.text().replace("&", "") for a in _menu(win, "Help").actions()]
        assert "Installed Add-ons..." in help_texts
        assert help_texts.index("Installed Add-ons...") < help_texts.index("About FireTwins")
    finally:
        reg.unregister("t-usable")


def test_expired_addon_entries_are_disabled_and_explain_why(qapp):
    reg = get_registry()
    reg.register(_Addon("t-expired", status=LicenceStatus("expired", message="renew at the shop")))
    try:
        win = _window()
        act = next(a for a in _menu(win, "Tools").actions() if a.text() == "Demo action")
        assert not act.isEnabled()
        assert "expired" in act.toolTip().lower() and "renew" in act.toolTip()
        assert not win._addon_docks["DemoAddonDock"].isVisible()
    finally:
        reg.unregister("t-expired")


def test_a_failing_action_does_not_crash_the_editor(qapp, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    shown = []
    monkeypatch.setattr(QMessageBox, "critical", lambda *a, **k: shown.append(a[2]))

    class Bad(_Addon):
        def actions(self):
            def boom(w):
                raise RuntimeError("nope")
            return [AddonAction("Add-ons", "Explode", boom)]

    reg = get_registry()
    reg.register(Bad("t-bad"))
    try:
        win = _window()
        menu = _menu(win, "Add-ons")
        assert menu is not None                      # a menu that did not exist is created
        next(a for a in menu.actions() if a.text() == "Explode").trigger()
        assert shown and "nope" in shown[0]
    finally:
        reg.unregister("t-bad")


def test_addon_summary_lists_status(qapp):
    from pyfds.api import FdsApi
    from pyfds.gui.addons import addon_summary
    reg = get_registry()
    api = FdsApi()
    reg.register(_Addon("t-summary"))
    try:
        text = addon_summary(api)
        assert "t-summary 1.2" in text and "Trial (12 days left)" in text
    finally:
        reg.unregister("t-summary")

"""Turns the add-ons registered in the plug-in registry into menu entries and dock panels.

``install_addons(window)`` is called once by ``MainWindow`` after the menus and docks exist. All licence decisions
are made by the add-ons themselves (``licence_status()``); the core only disables the entries of an add-on that is
not usable and shows its status in Help > Installed Add-ons.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QDockWidget, QLabel, QMenu, QMessageBox

logger = logging.getLogger(__name__)

_AREAS = {"left": Qt.LeftDockWidgetArea, "right": Qt.RightDockWidgetArea,
          "bottom": Qt.BottomDockWidgetArea, "top": Qt.TopDockWidgetArea}


class _LazyDock(QDockWidget):
    """A dock that calls ``on_show`` (once per show) shortly after it is actually shown, so heavy panels are built
    only when needed. ``showEvent`` fires whenever the dock really appears, including when the window opens."""

    def __init__(self, title: str, parent=None) -> None:
        super().__init__(title, parent)
        self.on_show = None

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if self.on_show is not None:
            QTimer.singleShot(50, self.on_show)


def _find_menu(w, title: str) -> QMenu:
    for act in w.menuBar().actions():
        if act.menu() is not None and act.text().replace("&", "") == title:
            return act.menu()
    return w.menuBar().addMenu(title)


def _name(addon: Any) -> str:
    return getattr(getattr(addon, "metadata", None), "name", None) or repr(addon)


def confirm_untrusted(w) -> int:
    """Ask once about add-on files in the add-ons folder that are new or changed; approved ones are remembered by fingerprint.
    Returns how many were approved. Declining leaves them unloaded (nothing from them is executed)."""
    from pathlib import Path
    try:
        pending = [Path(p) for p in w.api.plugins.untrusted_addons()]
    except Exception as exc:
        logger.error("add-on trust check failed: %s", exc)
        return 0
    if not pending:
        return 0
    names = "\n".join(f"  \u2022 {p.name}" for p in pending)
    answer = QMessageBox.question(
        w, "Add-ons found",
        f"These add-ons are in your add-ons folder ({w.api.plugins.addons_folder()}) and have not been approved yet:\n\n{names}\n\n"
        "An add-on is program code that runs with your user rights and can read and change your files. "
        "Load them only if you put them there yourself or got them from someone you trust.\n\nLoad these add-ons?",
        QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
    if answer != QMessageBox.Yes:
        return 0
    w.api.plugins.trust_addons([str(p) for p in pending])
    return len(pending)


def install_addons(w, discover: bool = True) -> List[Any]:
    """Load add-ons (entry points and the user add-ons folder), add their entries, return the add-ons installed."""
    if discover:
        confirm_untrusted(w)
        w.api.plugins.discover_addons()
    installed = []
    w._addon_docks = {}
    for addon in w.api.plugins.addons():
        status = w.api.plugins.addon_licence(addon)
        _install_actions(w, addon, status)
        _install_docks(w, addon, status)
        try:
            if hasattr(addon, "on_window_ready"):
                addon.on_window_ready(w)
        except Exception as exc:
            logger.error("add-on %r: on_window_ready failed: %s", _name(addon), exc)
        installed.append(addon)
    _install_help_entry(w)
    return installed


def _install_actions(w, addon: Any, status) -> None:
    menus: Dict[str, QMenu] = {}
    for spec in w.api.plugins.addon_items(addon, "actions"):
        menu = menus.get(spec.menu) or menus.setdefault(spec.menu, _find_menu(w, spec.menu))
        if spec.separator_before:
            menu.addSeparator()
        act = QAction(spec.text, menu)
        if spec.shortcut:
            act.setShortcut(QKeySequence(spec.shortcut))
        if status.usable:
            act.setToolTip(spec.tooltip)
            act.triggered.connect(lambda _c=False, cb=spec.callback, a=addon: _run(w, a, cb))
        else:
            act.setEnabled(False)
            act.setToolTip(f"{_name(addon)}: {status.describe()}")
        menu.addAction(act)


def _run(w, addon: Any, callback) -> None:
    try:
        callback(w)
    except Exception as exc:                     # an add-on failure must not take the editor down
        logger.exception("add-on %r failed", _name(addon))
        QMessageBox.critical(w, _name(addon), f"The add-on stopped with an error:\n{exc}")


def _install_docks(w, addon: Any, status) -> None:
    for spec in w.api.plugins.addon_items(addon, "docks"):
        dock = _LazyDock(spec.title, w)
        dock.setObjectName(spec.object_name)
        if not status.usable:
            dock.setWidget(QLabel(f"{status.describe()}\n\nOpen Help > Installed Add-ons for details.", dock))
            filled = True
        else:
            dock.setWidget(QLabel(f"Loading {spec.title} ...", dock))
            filled = False
        state = {"filled": filled}

        def fill(d=dock, sp=spec, st=state, a=addon) -> None:
            if st["filled"] or not d.isVisible():
                return
            st["filled"] = True
            try:
                d.setWidget(sp.factory(w))
            except Exception as exc:
                logger.exception("add-on %r: dock %r failed", _name(a), sp.title)
                d.setWidget(QLabel(f"{sp.title} could not start:\n{exc}", d))

        dock.on_show = fill
        w.addDockWidget(_AREAS[spec.area], dock)
        pd = getattr(w, "properties_dock", None)
        if pd is not None and spec.area == "right":
            w.tabifyDockWidget(pd, dock)
        dock.setVisible(bool(spec.visible and status.usable))
        w._addon_docks[spec.object_name] = dock


def _install_help_entry(w) -> None:
    help_menu = _find_menu(w, "Help")
    for act in help_menu.actions():
        if act.text().replace("&", "") == "Installed Add-ons...":
            return
    help_menu.insertAction(_before_about(help_menu), _help_action(w, help_menu))


def _help_action(w, menu: QMenu) -> QAction:
    act = QAction("Installed &Add-ons...", menu)
    act.triggered.connect(lambda _c=False: show_installed_addons(w))
    return act


def _before_about(menu: QMenu):
    for act in menu.actions():
        if act.text().replace("&", "").startswith("About"):
            return act
    return None


def addon_summary(api) -> str:
    """Plain text list of the loaded add-ons and their licence status (also used by Help > Installed Add-ons)."""
    addons = api.plugins.addons()
    if not addons:
        return ("No add-ons are installed.\n\nAdd-ons are separate packages (AI assistant, BIM import, compliance "
                "reports, ...). They are loaded from the 'addons' folder in the FireTwins user-data folder or from "
                "installed packages that register in the 'pyfds.plugins' group.")
    lines = []
    for a in addons:
        meta = getattr(a, "metadata", None)
        lines.append(f"{_name(a)} {getattr(meta, 'version', '')}: {api.plugins.addon_licence(a).describe()}")
        if getattr(meta, "description", ""):
            lines.append(f"    {meta.description}")
    return "\n".join(lines)


def show_installed_addons(w) -> None:
    QMessageBox.information(w, "Installed Add-ons", addon_summary(w.api))

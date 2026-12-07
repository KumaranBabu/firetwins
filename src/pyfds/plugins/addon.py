"""Add-on extension point: how a separately licensed package adds menu entries, dock panels and a licence check.

Everything here is Qt-free data; the main window turns it into widgets (``pyfds.gui.addons``). An add-on is a
normal plug-in (``PluginBase``) that also provides:

* ``licence_status()``  -- the add-on's own licence/trial check. The core never looks inside it, so the check can
  live in closed code. An add-on that is not usable gets its menu entries disabled and its docks hidden.
* ``actions()``         -- :class:`AddonAction` menu entries (``callback(window)`` is called when chosen).
* ``docks()``           -- :class:`AddonDock` panels (``factory(window)`` builds the widget when first shown).

Discovery: the ``pyfds.plugins`` entry-point group, and ``<user data>/addons`` (Python files or packages flagged
``PYFDS_PLUGIN = True``). See ``ADDITIONAL-PERMISSION.md`` for the licence terms that apply to add-ons.

Example::

    from pyfds.plugins.addon import AddonBase, AddonAction, LicenceStatus
    from pyfds.plugins.base import PluginMetadata

    PYFDS_PLUGIN = True

    class HelloAddon(AddonBase):
        metadata = PluginMetadata(name="hello", version="1.0", description="Says hello")

        def licence_status(self):
            return LicenceStatus("trial", days_left=30)

        def actions(self):
            return [AddonAction("Tools", "Say hello", lambda window: window.statusBar().showMessage("Hello"))]
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, List, Optional, Protocol, runtime_checkable

from .base import PluginBase

logger = logging.getLogger(__name__)

# licence states; "free" = the add-on needs no licence
LICENCE_STATES = ("licensed", "trial", "free", "expired", "invalid", "none")
USABLE_STATES = ("licensed", "trial", "free")
DOCK_AREAS = ("left", "right", "bottom", "top")


@dataclass(frozen=True)
class LicenceStatus:
    """Result of an add-on's own licence check."""
    state: str = "free"
    days_left: Optional[int] = None
    message: str = ""

    def __post_init__(self) -> None:
        if self.state not in LICENCE_STATES:
            raise ValueError(f"licence state must be one of {LICENCE_STATES}, got {self.state!r}")

    @property
    def usable(self) -> bool:
        return self.state in USABLE_STATES

    def describe(self) -> str:
        text = {"licensed": "Licensed", "trial": "Trial", "free": "No licence needed", "expired": "Licence expired",
                "invalid": "Licence invalid", "none": "Not licensed"}[self.state]
        if self.days_left is not None and self.state in ("trial", "licensed"):
            text += f" ({self.days_left} day{'s' if self.days_left != 1 else ''} left)"
        return f"{text}. {self.message}".strip() if self.message else text


@dataclass
class AddonAction:
    """A menu entry. *menu* is a top-level menu title without ``&`` (for example ``"Tools"``); a title that does not
    exist is created. *callback* is called with the main window."""
    menu: str
    text: str
    callback: Callable[[Any], None]
    shortcut: str = ""
    tooltip: str = ""
    separator_before: bool = False


@dataclass
class AddonDock:
    """A dock panel. *factory(window)* returns the widget and is called the first time the dock is shown."""
    object_name: str
    title: str
    factory: Callable[[Any], Any]
    area: str = "right"
    visible: bool = False

    def __post_init__(self) -> None:
        if self.area not in DOCK_AREAS:
            raise ValueError(f"dock area must be one of {DOCK_AREAS}, got {self.area!r}")


@runtime_checkable
class AddonPlugin(Protocol):
    """What the main window needs from an add-on."""
    metadata: Any

    def licence_status(self) -> LicenceStatus: ...
    def actions(self) -> List[AddonAction]: ...
    def docks(self) -> List[AddonDock]: ...


class AddonBase(PluginBase):
    """Convenience base: no licence needed, no menu entries, no docks. Override what the add-on provides."""

    def licence_status(self) -> LicenceStatus:
        return LicenceStatus("free")

    def actions(self) -> List[AddonAction]:
        return []

    def docks(self) -> List[AddonDock]:
        return []

    def on_window_ready(self, window: Any) -> None:
        """Called once after the main window has installed this add-on's entries."""


def safe_licence_status(addon: Any) -> LicenceStatus:
    """The add-on's licence status; an add-on whose check raises counts as invalid, never as usable."""
    try:
        status = addon.licence_status()
        if isinstance(status, LicenceStatus):
            return status
        logger.error("add-on %r returned %r from licence_status()", _name(addon), status)
    except Exception as exc:
        logger.error("add-on %r: licence check failed: %s", _name(addon), exc)
    return LicenceStatus("invalid", message="licence check failed")


def safe_list(addon: Any, method: str) -> list:
    """``addon.actions()`` / ``addon.docks()``, or an empty list if the add-on's code fails."""
    try:
        return list(getattr(addon, method)() or [])
    except Exception as exc:
        logger.error("add-on %r: %s() failed: %s", _name(addon), method, exc)
        return []


def _name(addon: Any) -> str:
    meta = getattr(addon, "metadata", None)
    return getattr(meta, "name", None) or getattr(addon, "name", None) or repr(addon)


def addons_dir() -> Path:
    """Folder scanned for add-ons: ``<user data dir>/addons``."""
    import pyfds_boot
    return Path(pyfds_boot.user_dir()) / "addons"


def discover_addons(registry: Any = None, directory: Optional[Path] = None, trust_all: bool = False) -> int:
    """Load add-ons from the entry-point group and the add-ons folder; return how many plug-ins were loaded.

    Files in the folder are executed only when the user approved their exact content (``pyfds.plugins.trust``;
    the main window asks at start-up). ``trust_all=True`` skips that check (tests, or a folder you control).

    Failures are logged and skipped: a broken add-on must never stop the editor from starting.
    """
    from .loader import PluginLoader, get_registry
    loader = PluginLoader(registry if registry is not None else get_registry())
    count = 0
    try:
        count += loader.load_entry_points()
    except Exception as exc:
        logger.error("add-on discovery (entry points) failed: %s", exc)
    try:
        folder = Path(directory) if directory is not None else addons_dir()
        if folder.is_dir():
            from . import trust
            approve = None if trust_all else (lambda f: trust.is_trusted(trust.entry_of(f)))
            count += loader.load_directory(str(folder), approve=approve)
    except Exception as exc:
        logger.error("add-on discovery (folder) failed: %s", exc)
    return count

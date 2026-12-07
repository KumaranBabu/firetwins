"""Plugin management.

Split out of the former monolithic ``controller.py``; behaviour unchanged.
"""
from __future__ import annotations

import logging
from typing import Any, List, Optional, TYPE_CHECKING


if TYPE_CHECKING:
    from .facade import FdsApi

logger = logging.getLogger(__name__)


class PluginManager:
    """Load and query plugins."""

    def __init__(self, api: "FdsApi") -> None:
        self._api = api

    def load_directory(self, directory: str, *, recursive: bool = False) -> int:
        from pyfds.plugins.loader import PluginLoader
        return PluginLoader().load_directory(directory, recursive=recursive)

    def load_entry_points(self) -> int:
        from pyfds.plugins.loader import PluginLoader
        return PluginLoader().load_entry_points()

    def register(self, plugin: Any) -> None:
        from pyfds.plugins.loader import get_registry
        get_registry().register(plugin)

    def all_plugins(self) -> List[Any]:
        from pyfds.plugins.loader import get_registry
        return get_registry().all_plugins()

    def get(self, name: str) -> Optional[Any]:
        from pyfds.plugins.loader import get_registry
        return get_registry().get(name)

    # -- add-ons (menu entries, docks, licence state; see pyfds.plugins.addon) -----------------------
    def discover_addons(self) -> int:
        """Load add-ons from the entry-point group and the user add-ons folder."""
        from pyfds.plugins.addon import discover_addons
        return discover_addons()

    def addons_folder(self) -> str:
        """The user add-ons folder (``<user data>/addons``)."""
        from pyfds.plugins.addon import addons_dir
        return str(addons_dir())

    def untrusted_addons(self) -> List[str]:
        """Add-on files/packages in the add-ons folder that the user has not approved (or that changed since)."""
        from pyfds.plugins import trust
        return [str(p) for p in trust.untrusted_entries(self.addons_folder())]

    def trust_addons(self, paths: List[str]) -> None:
        """Remember the user's approval of these add-ons (by content fingerprint)."""
        from pathlib import Path
        from pyfds.plugins import trust
        for p in paths:
            trust.trust(Path(p))

    def addons(self) -> List[Any]:
        from pyfds.plugins.loader import get_registry
        return get_registry().get_addons()

    def addon_licence(self, addon: Any):
        """The add-on's ``LicenceStatus``; a failing licence check counts as invalid."""
        from pyfds.plugins.addon import safe_licence_status
        return safe_licence_status(addon)

    def addon_items(self, addon: Any, kind: str) -> List[Any]:
        """The add-on's ``"actions"`` or ``"docks"``; an empty list if its code fails."""
        from pyfds.plugins.addon import safe_list
        return safe_list(addon, kind)

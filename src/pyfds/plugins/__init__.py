"""FireTwins Plugin Architecture — base interfaces, registry, and loader."""
from .base import (
    PluginBase,
    WriterPlugin,
    ValidationPlugin,
    ParserPlugin,
    WorkflowPlugin,
    PresetPlugin,
    ResultPlugin,
    PluginMetadata,
)
from .addon import AddonAction, AddonBase, AddonDock, AddonPlugin, LicenceStatus, discover_addons
from .loader import PluginLoader, PluginRegistry, get_registry

__all__ = [
    "PluginBase",
    "WriterPlugin", "ValidationPlugin", "ParserPlugin",
    "WorkflowPlugin", "PresetPlugin", "ResultPlugin",
    "PluginMetadata",
    "AddonAction", "AddonBase", "AddonDock", "AddonPlugin", "LicenceStatus", "discover_addons",
    "PluginLoader", "PluginRegistry", "get_registry",
]

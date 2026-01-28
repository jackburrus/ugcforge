"""
UGCForge Plugin Registry

Central registry for all model plugins. Handles:
- Plugin discovery and loading
- Configuration management
- Instance lifecycle
- Capability-based lookup
"""

import asyncio
import importlib.util
import logging
from pathlib import Path
from typing import Optional, Type

import yaml

from .base import (
    BaseModelProvider,
    ModelCapability,
    ModelInfo,
    PluginConfig,
    get_registered_plugins,
)

logger = logging.getLogger(__name__)


class PluginRegistry:
    """
    Central registry for all model plugins.

    Handles:
    - Plugin discovery and loading
    - Configuration management
    - Instance lifecycle
    - Capability-based lookup
    """

    def __init__(self, plugins_dir: Path, config_path: Optional[Path] = None):
        self.plugins_dir = plugins_dir
        self.config_path = config_path

        # Registered plugin classes (by ID)
        self._plugin_classes: dict[str, Type[BaseModelProvider]] = {}

        # Active plugin instances (by ID)
        self._instances: dict[str, BaseModelProvider] = {}

        # Configuration (by ID)
        self._configs: dict[str, PluginConfig] = {}

        # Capability index (capability -> list of plugin IDs)
        self._capability_index: dict[ModelCapability, list[str]] = {}

    async def initialize(self) -> None:
        """Load all plugins and configuration"""
        # Load config
        self._load_config()

        # Discover and register plugins
        await self._discover_plugins()

        # Initialize enabled plugins
        await self._initialize_plugins()

    def _load_config(self) -> None:
        """Load plugin configuration from YAML"""
        if self.config_path and self.config_path.exists():
            with open(self.config_path) as f:
                raw_config = yaml.safe_load(f) or {}

            for plugin_id, settings in raw_config.get("plugins", {}).items():
                self._configs[plugin_id] = PluginConfig(**settings)

            logger.info(f"Loaded config for {len(self._configs)} plugins")

    async def _discover_plugins(self) -> None:
        """Discover all plugin files"""
        if self.plugins_dir.exists():
            for category_dir in self.plugins_dir.iterdir():
                if not category_dir.is_dir() or category_dir.name.startswith("_"):
                    continue

                for plugin_file in category_dir.glob("*.py"):
                    if plugin_file.name.startswith("_"):
                        continue

                    await self._load_plugin_file(plugin_file)

        # Also get any plugins registered via decorator
        self._plugin_classes.update(get_registered_plugins())

        # Build capability index
        self._build_capability_index()

        logger.info(f"Discovered {len(self._plugin_classes)} plugins")

    async def _load_plugin_file(self, path: Path) -> None:
        """Load a single plugin file"""
        try:
            spec = importlib.util.spec_from_file_location(
                f"plugin_{path.stem}",
                path
            )
            if spec and spec.loader:
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)

                # Find plugin classes in module
                for attr_name in dir(module):
                    attr = getattr(module, attr_name)
                    if (
                        isinstance(attr, type) and
                        issubclass(attr, BaseModelProvider) and
                        attr is not BaseModelProvider and
                        hasattr(attr, 'get_info')
                    ):
                        try:
                            info = attr.get_info()
                            self._plugin_classes[info.id] = attr
                            logger.info(f"Discovered plugin: {info.id} ({info.name})")
                        except Exception as e:
                            logger.warning(f"Could not get info from {attr_name}: {e}")

        except Exception as e:
            logger.error(f"Failed to load plugin {path}: {e}")

    def _build_capability_index(self) -> None:
        """Index plugins by capability for fast lookup"""
        self._capability_index.clear()

        for plugin_id, plugin_class in self._plugin_classes.items():
            try:
                info = plugin_class.get_info()
                for capability in info.capabilities:
                    if capability not in self._capability_index:
                        self._capability_index[capability] = []
                    self._capability_index[capability].append(plugin_id)
            except Exception as e:
                logger.warning(f"Could not index plugin {plugin_id}: {e}")

    async def _initialize_plugins(self) -> None:
        """Initialize all enabled plugins"""
        for plugin_id, plugin_class in self._plugin_classes.items():
            config = self._configs.get(plugin_id, PluginConfig())

            if not config.enabled:
                logger.info(f"Plugin {plugin_id} is disabled, skipping")
                continue

            try:
                instance = plugin_class(config)
                await instance.initialize()
                self._instances[plugin_id] = instance
                logger.info(f"Initialized plugin: {plugin_id}")
            except Exception as e:
                logger.error(f"Failed to initialize plugin {plugin_id}: {e}")

    # ─────────────────────────────────────────────────────────────────
    # Public API
    # ─────────────────────────────────────────────────────────────────

    def get_plugin(self, plugin_id: str) -> Optional[BaseModelProvider]:
        """Get a specific plugin instance by ID"""
        return self._instances.get(plugin_id)

    def get_plugins_for_capability(
        self,
        capability: ModelCapability,
        only_enabled: bool = True
    ) -> list[BaseModelProvider]:
        """Get all plugins that support a capability"""
        plugin_ids = self._capability_index.get(capability, [])

        plugins = []
        for pid in plugin_ids:
            if only_enabled and pid not in self._instances:
                continue

            instance = self._instances.get(pid)
            if instance:
                plugins.append(instance)

        # Sort by priority (higher first)
        plugins.sort(
            key=lambda p: self._configs.get(
                p.get_info().id, PluginConfig()
            ).priority,
            reverse=True
        )

        return plugins

    def get_best_plugin(
        self,
        capability: ModelCapability,
        prefer_quality: bool = True
    ) -> Optional[BaseModelProvider]:
        """Get the best available plugin for a capability"""
        plugins = self.get_plugins_for_capability(capability)

        if not plugins:
            return None

        # Sort by quality or speed preference
        if prefer_quality:
            plugins.sort(key=lambda p: p.get_info().quality_score, reverse=True)
        else:
            plugins.sort(key=lambda p: p.get_info().speed_score, reverse=True)

        return plugins[0]

    def list_plugins(self) -> list[ModelInfo]:
        """List all discovered plugins"""
        return [
            cls.get_info()
            for cls in self._plugin_classes.values()
        ]

    def list_enabled_plugins(self) -> list[ModelInfo]:
        """List only enabled/active plugins"""
        return [
            instance.get_info()
            for instance in self._instances.values()
        ]

    async def enable_plugin(self, plugin_id: str) -> bool:
        """Enable a plugin at runtime"""
        if plugin_id in self._instances:
            return True  # Already enabled

        if plugin_id not in self._plugin_classes:
            return False  # Not found

        plugin_class = self._plugin_classes[plugin_id]
        config = self._configs.get(plugin_id, PluginConfig(enabled=True))
        config.enabled = True
        self._configs[plugin_id] = config

        try:
            instance = plugin_class(config)
            await instance.initialize()
            self._instances[plugin_id] = instance
            return True
        except Exception as e:
            logger.error(f"Failed to enable plugin {plugin_id}: {e}")
            return False

    async def disable_plugin(self, plugin_id: str) -> bool:
        """Disable a plugin at runtime"""
        if plugin_id not in self._instances:
            return True  # Already disabled

        instance = self._instances[plugin_id]
        try:
            await instance.cleanup()
        except Exception as e:
            logger.error(f"Error during plugin cleanup: {e}")

        del self._instances[plugin_id]

        if plugin_id in self._configs:
            self._configs[plugin_id].enabled = False

        return True

    async def reload_plugin(self, plugin_id: str) -> bool:
        """Hot reload a plugin"""
        await self.disable_plugin(plugin_id)

        # Re-discover the plugin file
        await self._discover_plugins()

        return await self.enable_plugin(plugin_id)

    async def shutdown(self) -> None:
        """Clean shutdown of all plugins"""
        for plugin_id, instance in list(self._instances.items()):
            try:
                await instance.cleanup()
                logger.info(f"Cleaned up plugin: {plugin_id}")
            except Exception as e:
                logger.error(f"Error during plugin cleanup for {plugin_id}: {e}")

        self._instances.clear()

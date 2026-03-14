"""Plugin manager for loading and executing plugins."""

import importlib
import logging
from typing import Any, Dict, List

import config as config_module
from plugins.base import BasePlugin

logger = logging.getLogger(__name__)

config = config_module.config


class PluginManager:
    """Singleton plugin manager for loading and executing plugins.

    Manages plugin lifecycle including loading, enabling/disabling,
    and executing hooks in order.
    """

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self) -> None:
        """Initialize the plugin manager."""
        if self._initialized:
            return

        self._plugins: List[BasePlugin] = []
        self._initialized = True

    def load_plugins(self) -> None:
        """Load all plugins from configuration.

        Plugins are specified as module paths in the config.plugins list.
        Example: ["proxy.plugins.my_plugin.MyPlugin"]
        """
        logger.info(f"Loading {len(config.plugins)} plugins")

        for plugin_path in config.plugins:
            try:
                # Parse module path and class name
                module_path, class_name = plugin_path.rsplit(".", 1)

                # Import module and get class
                module = importlib.import_module(module_path)
                plugin_class = getattr(module, class_name)

                # Instantiate plugin
                plugin = plugin_class()

                if not isinstance(plugin, BasePlugin):
                    logger.error(
                        f"Plugin {plugin_path} does not inherit from BasePlugin"
                    )
                    continue

                self._plugins.append(plugin)
                logger.info(f"Loaded plugin: {plugin.name}")

            except Exception as e:
                logger.error(f"Failed to load plugin {plugin_path}: {e}")

    async def on_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Execute all enabled plugin on_request hooks in order.

        Args:
            request: The incoming request dictionary

        Returns:
            Modified request dictionary after all plugins have processed it
        """
        for plugin in self._plugins:
            if not plugin.enabled:
                continue

            try:
                request = await plugin.on_request(request)
            except Exception as e:
                logger.error(f"Error in plugin {plugin.name} on_request: {e}")
                await plugin.on_error(e)

        return request

    async def on_response(self, response: Dict[str, Any]) -> Dict[str, Any]:
        """Execute all enabled plugin on_response hooks in order.

        Args:
            response: The response dictionary from provider

        Returns:
            Modified response dictionary after all plugins have processed it
        """
        for plugin in self._plugins:
            if not plugin.enabled:
                continue

            try:
                response = await plugin.on_response(response)
            except Exception as e:
                logger.error(f"Error in plugin {plugin.name} on_response: {e}")
                await plugin.on_error(e)

        return response

    async def on_error(self, error: Exception) -> None:
        """Execute all enabled plugin on_error hooks.

        Args:
            error: The exception that occurred
        """
        for plugin in self._plugins:
            if not plugin.enabled:
                continue

            try:
                await plugin.on_error(error)
            except Exception as e:
                logger.error(f"Error in plugin {plugin.name} on_error: {e}")

    def get_plugin(self, name: str) -> BasePlugin | None:
        """Get a plugin by name.

        Args:
            name: The plugin name

        Returns:
            The plugin instance or None if not found
        """
        for plugin in self._plugins:
            if plugin.name == name:
                return plugin
        return None

    @property
    def plugins(self) -> List[BasePlugin]:
        """Get all loaded plugins."""
        return self._plugins.copy()


# Global plugin manager instance
plugin_manager = PluginManager()


__all__ = ["plugin_manager", "PluginManager"]

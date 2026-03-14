"""Base plugin interface for the proxy server.

All plugins must inherit from BasePlugin and implement the hook methods.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict


class BasePlugin(ABC):
    """Abstract base class for all proxy plugins.

    Plugins can intercept and modify requests/responses at different stages
    of the request lifecycle.
    """

    def __init__(self) -> None:
        """Initialize the plugin."""
        self.enabled = True

    @property
    @abstractmethod
    def name(self) -> str:
        """Return the plugin name."""
        pass

    async def on_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Modify request before sending to provider.

        Args:
            request: The incoming request dictionary

        Returns:
            Modified request dictionary
        """
        return request

    async def on_response(self, response: Dict[str, Any]) -> Dict[str, Any]:
        """Modify response before returning to client.

        Args:
            response: The response dictionary from provider

        Returns:
            Modified response dictionary
        """
        return response

    async def on_error(self, error: Exception) -> None:
        """Handle errors during request processing.

        Args:
            error: The exception that occurred
        """
        pass


__all__ = ["BasePlugin"]

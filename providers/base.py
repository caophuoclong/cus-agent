"""Base provider interface for the proxy server.

All providers must inherit from BaseProvider and implement the required methods.
"""

from abc import ABC, abstractmethod
from typing import Any, AsyncGenerator, Dict


class BaseProvider(ABC):
    """Abstract base class for all LLM providers.

    Providers handle communication with specific LLM backends (local or remote).
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Return the provider name."""
        pass

    @abstractmethod
    async def chat(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Handle non-streaming chat completion request.

        Args:
            request: The chat completion request

        Returns:
            The chat completion response
        """
        pass

    @abstractmethod
    def stream(self, request: Dict[str, Any]) -> AsyncGenerator[Dict[str, Any], None]:
        """Handle streaming chat completion request.

        Args:
            request: The chat completion request

        Yields:
            Streaming response chunks
        """
        pass

    @abstractmethod
    async def models(self) -> Dict[str, Any]:
        """List available models.

        Returns:
            Dictionary containing available models
        """
        pass


__all__ = ["BaseProvider"]

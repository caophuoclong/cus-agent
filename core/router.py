"""Request router for selecting and managing providers."""

import logging
from typing import Any, AsyncGenerator, Dict

import config as config_module
from core.normalizer import Normalizer
from core.plugin_manager import plugin_manager
from providers.base import BaseProvider
from providers.mlx import MLXProvider

logger = logging.getLogger(__name__)

config = config_module.config


class Router:
    """Singleton router for managing provider selection and request routing.

    Routes requests to the appropriate provider and applies normalization
    and plugin hooks.
    """

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self) -> None:
        """Initialize the router."""
        if self._initialized:
            return

        self._providers: Dict[str, BaseProvider] = {}
        self._default_provider: str = config.default_provider
        self._normalizer = Normalizer()
        self._initialized = True

    def register_provider(self, provider: BaseProvider) -> None:
        """Register a provider.

        Args:
            provider: The provider instance to register
        """
        self._providers[provider.name] = provider
        logger.info(f"Registered provider: {provider.name}")

    def get_provider(self, name: str | None = None) -> BaseProvider:
        """Get a provider by name.

        Args:
            name: The provider name, or None to use default

        Returns:
            The provider instance

        Raises:
            ValueError: If provider not found
        """
        provider_name = name or self._default_provider

        if provider_name not in self._providers:
            raise ValueError(f"Provider not found: {provider_name}")

        return self._providers[provider_name]

    async def chat(
        self, request: Dict[str, Any], provider_name: str | None = None
    ) -> Dict[str, Any]:
        """Route a non-streaming chat completion request.

        Args:
            request: The chat completion request
            provider_name: Optional provider name override

        Returns:
            The chat completion response
        """
        try:
            # Normalize request
            request = self._normalizer.normalize_request(request)

            # Apply plugin hooks
            request = await plugin_manager.on_request(request)

            # Get provider and execute request
            provider = self.get_provider(provider_name)
            logger.info(f"Routing chat request to provider: {provider.name}")

            response = await provider.chat(request)

            # Normalize response
            response = self._normalizer.normalize_response(response, request)

            # Apply plugin hooks
            response = await plugin_manager.on_response(response)

            return response

        except Exception as e:
            logger.error(f"Error in chat request: {e}")
            await plugin_manager.on_error(e)
            raise

    async def stream(
        self, request: Dict[str, Any], provider_name: str | None = None
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Route a streaming chat completion request.

        Args:
            request: The chat completion request
            provider_name: Optional provider name override

        Yields:
            Streaming response chunks
        """
        try:
            # Normalize request
            request = self._normalizer.normalize_request(request)

            # Apply plugin hooks
            request = await plugin_manager.on_request(request)

            # Get provider and execute request
            provider = self.get_provider(provider_name)
            logger.info(f"Routing stream request to provider: {provider.name}")

            async for chunk in provider.stream(request):
                # Normalize chunk
                chunk = self._normalizer.normalize_stream_chunk(chunk)

                # Apply plugin hooks
                chunk = await plugin_manager.on_response(chunk)

                yield chunk

        except Exception as e:
            logger.error(f"Error in stream request: {e}")
            await plugin_manager.on_error(e)
            raise

    async def models(self, provider_name: str | None = None) -> Dict[str, Any]:
        """Get available models from a provider.

        Args:
            provider_name: Optional provider name override

        Returns:
            Dictionary containing available models
        """
        try:
            provider = self.get_provider(provider_name)
            logger.info(f"Getting models from provider: {provider.name}")

            return await provider.models()

        except Exception as e:
            logger.error(f"Error getting models: {e}")
            await plugin_manager.on_error(e)
            raise

    def initialize(self) -> None:
        """Initialize router with default providers."""
        # Register MLX provider
        self.register_provider(MLXProvider())


# Global router instance
router = Router()


__all__ = ["router", "Router"]

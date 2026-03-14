"""Configuration management using environment variables and .env file."""

import os
from typing import List

from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class Config:
    """Application configuration singleton.

    All configuration values are loaded from environment variables.
    """

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self) -> None:
        """Initialize configuration from environment variables."""
        if self._initialized:
            return

        # MLX provider configuration
        self.mlx_model_path: str = os.getenv(
            "MLX_MODEL_PATH",
            "Jackrong/MLX-Qwen3.5-9B-Claude-4.6-Opus-Reasoning-Distilled-6bit",
        )

        # Proxy server configuration
        self.proxy_port: int = int(os.getenv("PROXY_PORT", "9090"))

        # Provider configuration
        self.default_provider: str = os.getenv("DEFAULT_PROVIDER", "mlx")

        # Plugin configuration (comma-separated list of module paths)
        plugins_str = os.getenv("PLUGINS", "")
        self.plugins: List[str] = [
            p.strip() for p in plugins_str.split(",") if p.strip()
        ]

        # Logging configuration
        self.log_level: str = os.getenv("LOG_LEVEL", "INFO")

        # Request timeout in seconds
        self.request_timeout: int = int(os.getenv("REQUEST_TIMEOUT", "300"))

        # Tool system prompt injection
        self.tool_system_prompt: str = os.getenv(
            "TOOL_SYSTEM_PROMPT",
            "You are a helpful assistant with access to tools. Use the provided tools when appropriate.",
        )

        # Tool temperature override
        self.tool_temperature: float = float(os.getenv("TOOL_TEMPERATURE", "0.3"))

        self._initialized = True


# Global config instance
config = Config()


__all__ = ["config", "Config"]

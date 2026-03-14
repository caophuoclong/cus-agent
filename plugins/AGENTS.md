# Plugin Development Guide

This guide explains how to create custom plugins for the AI Proxy Server.

## Overview

Plugins allow you to extend the proxy server's functionality by intercepting and modifying requests and responses. Plugins are executed in the order they are registered in the configuration.

## Plugin Interface

All plugins must inherit from `BasePlugin` and implement the required methods:

```python
from plugins import BasePlugin
from typing import Any, Dict


class MyPlugin(BasePlugin):
    """My custom plugin."""

    @property
    def name(self) -> str:
        """Return the plugin name."""
        return "my-plugin"

    async def on_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Modify request before sending to provider."""
        # Your custom logic here
        return request

    async def on_response(self, response: Dict[str, Any]) -> Dict[str, Any]:
        """Modify response before returning to client."""
        # Your custom logic here
        return response

    async def on_error(self, error: Exception) -> None:
        """Handle errors during request processing."""
        # Your custom error handling here
        pass
```

## Plugin Lifecycle

1. **Initialization**: Plugins are loaded at server startup
2. **on_request**: Called before forwarding request to provider
3. **on_response**: Called before returning response to client
4. **on_error**: Called when an error occurs

## Hook Methods

### `on_request(request: Dict[str, Any]) -> Dict[str, Any]`

Intercept and modify the request before it's sent to the provider.

**Example: Add custom headers**
```python
async def on_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
    # Add a custom metadata field
    if "metadata" not in request:
        request["metadata"] = {}
    request["metadata"]["processed_by"] = self.name
    return request
```

### `on_response(response: Dict[str, Any]) -> Dict[str, Any]`

Intercept and modify the response before it's returned to the client.

**Example: Log token usage**
```python
async def on_response(self, response: Dict[str, Any]) -> Dict[str, Any]:
    usage = response.get("usage", {})
    print(f"Token usage - Total: {usage.get('total_tokens', 0)}")
    return response
```

### `on_error(error: Exception) -> None`

Handle errors that occur during request processing.

**Example: Log errors**
```python
async def on_error(self, error: Exception) -> None:
    print(f"Plugin {self.name} encountered error: {error}")
```

## Creating a New Plugin

### Step 1: Create Plugin File

Create a new Python file in the `proxy/plugins/` directory:

```bash
# Example: proxy/plugins/logging_plugin.py
```

### Step 2: Implement Plugin Class

```python
# proxy/plugins/logging_plugin.py
import logging
from typing import Any, Dict
from plugins import BasePlugin

logger = logging.getLogger(__name__)


class LoggingPlugin(BasePlugin):
    """Plugin that logs all requests and responses."""

    @property
    def name(self) -> str:
        return "logging-plugin"

    async def on_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        logger.info(f"Request: {request.get('model')} - {len(request.get('messages', []))} messages")
        return request

    async def on_response(self, response: Dict[str, Any]) -> Dict[str, Any]:
        usage = response.get("usage", {})
        logger.info(f"Response: {usage.get('total_tokens', 0)} tokens used")
        return response

    async def on_error(self, error: Exception) -> None:
        logger.error(f"Error in request: {error}")
```

### Step 3: Register Plugin

Add your plugin to the `.env` file:

```bash
PLUGINS=proxy.plugins.logging_plugin.LoggingPlugin
```

For multiple plugins (executed in order):

```bash
PLUGINS=proxy.plugins.logging_plugin.LoggingPlugin,proxy.plugins.another_plugin.AnotherPlugin
```

### Step 4: Restart Server

Restart the proxy server to load your plugin:

```bash
uvicorn proxy.main:app --port 9090 --reload
```

## Example Plugins

### Rate Limiting Plugin

```python
from typing import Any, Dict
from plugins import BasePlugin
import time


class RateLimitPlugin(BasePlugin):
    """Simple rate limiting plugin."""

    def __init__(self):
        super().__init__()
        self._request_times = []
        self._max_requests = 10
        self._time_window = 60  # seconds

    @property
    def name(self) -> str:
        return "rate-limit"

    async def on_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        now = time.time()

        # Remove old requests outside time window
        self._request_times = [t for t in self._request_times if now - t < self._time_window]

        # Check rate limit
        if len(self._request_times) >= self._max_requests:
            raise Exception(f"Rate limit exceeded: {self._max_requests} requests per {self._time_window}s")

        self._request_times.append(now)
        return request
```

### Content Filter Plugin

```python
from typing import Any, Dict
from plugins import BasePlugin


class ContentFilterPlugin(BasePlugin):
    """Filter sensitive content from requests."""

    def __init__(self):
        super().__init__()
        self._blocked_words = ["secret", "password", "apikey"]

    @property
    def name(self) -> str:
        return "content-filter"

    async def on_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        messages = request.get("messages", [])

        for message in messages:
            content = message.get("content", "")
            if isinstance(content, str):
                for word in self._blocked_words:
                    if word.lower() in content.lower():
                        raise Exception(f"Blocked word detected: {word}")

        return request
```

## Best Practices

1. **Keep plugins focused**: Each plugin should have a single, clear responsibility
2. **Handle errors gracefully**: Use try-except blocks to prevent plugin errors from breaking requests
3. **Log operations**: Use Python's logging module for debugging
4. **Validate data**: Check that required fields exist before accessing them
5. **Maintain immutability**: Create copies of data structures if you need to modify them extensively
6. **Document behavior**: Add docstrings explaining what your plugin does
7. **Test thoroughly**: Test with both streaming and non-streaming requests

## Debugging Plugins

Enable debug logging in `.env`:

```bash
LOG_LEVEL=DEBUG
```

This will show detailed information about plugin execution.

## Plugin Configuration

Plugins can access the global configuration:

```python
from config import config


class MyPlugin(BasePlugin):
    def __init__(self):
        super().__init__()
        self._timeout = config.request_timeout
```

## Disabling Plugins

To disable a plugin without removing it from configuration, set `enabled = False`:

```python
class MyPlugin(BasePlugin):
    def __init__(self):
        super().__init__()
        self.enabled = False  # Plugin will be skipped
```

Or remove it from the `PLUGINS` environment variable.

## Advanced: Provider-Specific Plugins

You can create plugins that behave differently based on the provider:

```python
class ProviderSpecificPlugin(BasePlugin):
    @property
    def name(self) -> str:
        return "provider-specific"
    
    async def on_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        provider = request.get("metadata", {}).get("provider", "unknown")
        
        if provider == "mlx":
            # MLX-specific modifications
            request["temperature"] = 0.7
        
        return request
```

## Need Help?

- Check the base plugin interface: `proxy/plugins/base.py`
- Review existing normalizer logic: `proxy/core/normalizer.py`
- See plugin manager implementation: `proxy/core/plugin_manager.py`

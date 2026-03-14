# AI Proxy Server

A plugin-based proxy server for LLM providers with request/response normalization and extensible architecture.

## Features

- **MLX-LM Direct Integration**: Uses mlx-lm library directly for local inference
- **Model Caching**: Automatically caches loaded models to avoid reloading
- **Plugin System**: Extend functionality with custom plugins
- **Request Normalization**: Auto-inject tool prompts, fix temperature, normalize responses
- **Provider Abstraction**: Easy to add new LLM providers
- **Streaming Support**: Full support for streaming responses with mlx-lm
- **Type-Safe**: Type hints everywhere with Pydantic schemas
- **Clean Architecture**: Singleton patterns, clear separation of concerns

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt --break-system-packages
```

This will install:
- `fastapi` - Web framework
- `uvicorn` - ASGI server
- `pydantic` - Data validation
- `python-dotenv` - Environment variables
- `mlx-lm` - MLX language model inference

### 2. Configure Environment

```bash
cp .env.example .env
```

Edit `.env` to configure:
- `MLX_MODEL_PATH`: Model path or HuggingFace repo (default: Jackrong/MLX-Qwen3.5-9B-Claude-4.6-Opus-Reasoning-Distilled-6bit)
- `PROXY_PORT`: Proxy server port (default: 9090)
- `DEFAULT_PROVIDER`: Provider to use (default: mlx)
- `PLUGINS`: Comma-separated list of plugin module paths

### 3. Start Server

```bash
uvicorn main:app --port 9090 --reload
```

Or from project root:

```bash
cd /Users/phuoclong/Code/AI/modular
uvicorn main:app --port 9090 --reload
```

The first request will load the model (may take 10-30 seconds depending on model size). Subsequent requests will use the cached model.

### 4. Test Endpoints

**Health Check**
```bash
curl http://localhost:9090/health
```

**List Models**
```bash
curl http://localhost:9090/v1/models
```

**Chat Completion (Non-streaming)**
```bash
curl -X POST http://localhost:9090/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "Jackrong/MLX-Qwen3.5-9B-Claude-4.6-Opus-Reasoning-Distilled-6bit",
    "messages": [{"role": "user", "content": "Hello!"}],
    "max_tokens": 50
  }'
```

**Chat Completion (Streaming)**
```bash
curl -X POST http://localhost:9090/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "Jackrong/MLX-Qwen3.5-9B-Claude-4.6-Opus-Reasoning-Distilled-6bit",
    "messages": [{"role": "user", "content": "Hello!"}],
    "stream": true,
    "max_tokens": 50
  }'
```

**With Tools (Auto-injects system prompt and lowers temperature)**
```bash
curl -X POST http://localhost:9090/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "Jackrong/MLX-Qwen3.5-9B-Claude-4.6-Opus-Reasoning-Distilled-6bit",
    "messages": [{"role": "user", "content": "What is the weather?"}],
    "tools": [{
      "type": "function",
      "function": {
        "name": "get_weather",
        "description": "Get current weather",
        "parameters": {
          "type": "object",
          "properties": {
            "location": {"type": "string"}
          }
        }
      }
    }],
    "max_tokens": 100
  }'
```

## Architecture

### Core Components

1. **Router** (`core/router.py`): Routes requests to providers, applies normalization and plugins
2. **Normalizer** (`core/normalizer.py`): Normalizes requests (tool injection) and responses (fix negative usage, reasoning field)
3. **Plugin Manager** (`core/plugin_manager.py`): Manages plugin lifecycle and execution
4. **MLX Provider** (`providers/mlx.py`): Direct mlx-lm integration with model caching

### MLX Provider Features

- **Model Loading**: Uses `mlx_lm.load()` to load models from HuggingFace or local paths
- **Model Caching**: Singleton pattern caches loaded model to avoid reloading
- **Chat Template**: Uses `tokenizer.apply_chat_template()` for proper message formatting
- **Streaming**: Full streaming support with `mlx_lm.stream_generate()`
- **Async Execution**: Runs inference in thread pool to avoid blocking event loop

### Request Flow

```
Client Request
    ↓
FastAPI Router (routers/chat.py)
    ↓
Core Router (core/router.py)
    ↓
Normalizer.normalize_request() ← Tool injection, temperature override
    ↓
PluginManager.on_request() ← Plugin hooks
    ↓
MLXProvider.chat() or MLXProvider.stream()
    ↓
    └─> Load model (cached if already loaded)
    └─> Apply chat template
    └─> mlx_lm.generate() or mlx_lm.stream_generate()
    ↓
Normalizer.normalize_response() ← Fix usage, reasoning field
    ↓
PluginManager.on_response() ← Plugin hooks
    ↓
Client Response
```

## Plugin Development

See [plugins/README.md](plugins/AGENTS.md) for detailed plugin development guide.

**Quick Example:**

```python
# proxy/plugins/logging_plugin.py
from plugins import BasePlugin
import logging

logger = logging.getLogger(__name__)


class LoggingPlugin(BasePlugin):
    @property
    def name(self) -> str:
        return "logging-plugin"

    async def on_request(self, request):
        logger.info(f"Request: {request.get('model')}")
        return request

    async def on_response(self, response):
        usage = response.get("usage", {})
        logger.info(f"Tokens: {usage.get('total_tokens', 0)}")
        return response
```

Register in `.env`:
```bash
PLUGINS=plugins.logging_plugin.LoggingPlugin
```

## Adding New Providers

1. Create provider class in `providers/`:

```python
# proxy/providers/openai.py
from providers import BaseProvider


class OpenAIProvider(BaseProvider):
    @property
    def name(self) -> str:
        return "openai"

    async def chat(self, request): ...

    def stream(self, request): ...

    async def models(self): ...
```

2. Register in `core/router.py`:

```python
def initialize(self):
    self.register_provider(MLXProvider())
    self.register_provider(OpenAIProvider())  # Add here
```

3. Set as default in `.env`:

```bash
DEFAULT_PROVIDER=openai
```

## Configuration Reference

| Variable | Default | Description |
|----------|---------|-------------|
| `MLX_MODEL_PATH` | `Jackrong/MLX-Qwen3.5-9B-Claude-4.6-Opus-Reasoning-Distilled-6bit` | Model path (HuggingFace repo or local path) |
| `PROXY_PORT` | `9090` | Proxy server port |
| `DEFAULT_PROVIDER` | `mlx` | Provider to use |
| `PLUGINS` | `` | Comma-separated plugin paths |
| `LOG_LEVEL` | `INFO` | Logging level |
| `REQUEST_TIMEOUT` | `300` | Request timeout (seconds) |
| `TOOL_SYSTEM_PROMPT` | See `.env.example` | System prompt for tool use |
| `TOOL_TEMPERATURE` | `0.3` | Temperature override for tools |

## Project Structure

See top of this README for complete directory structure.

### Key Design Decisions

1. **Singleton Patterns**: Router, PluginManager, Config, MLXProvider use singletons for single initialization and model caching
2. **Explicit Interfaces**: `__all__` defines public APIs in every module
3. **Type Safety**: Type hints everywhere, Pydantic for validation
4. **Flat Structure**: Minimal nesting for easy navigation
5. **Provider Abstraction**: BaseProvider interface allows easy provider additions
6. **Plugin Hooks**: on_request, on_response, on_error for extensibility
7. **Direct MLX Integration**: Uses mlx-lm library directly instead of HTTP forwarding

## Normalization Features

### Request Normalization

- **Tool System Prompt Injection**: Adds system message when tools present
- **Temperature Override**: Lowers to 0.3 for tool use (configurable)

### Response Normalization

- **Fix Negative Usage**: Converts negative token counts to 0
- **Reasoning Field Handling**: Moves `reasoning` to `content` if content empty
- **Streaming Support**: Applies normalization to stream chunks

## License

MIT

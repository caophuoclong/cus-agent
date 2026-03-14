"""MLX-LM provider implementation using mlx-lm library directly."""

import asyncio
import logging
import time
from typing import Any, AsyncGenerator, Dict, List, Optional, Tuple

from mlx_lm import generate, load, stream_generate
from mlx_lm.sample_utils import make_sampler

import config as config_module
from providers.base import BaseProvider

logger = logging.getLogger(__name__)

config = config_module.config


class MLXProvider(BaseProvider):
    """Provider for MLX-LM using the mlx-lm library directly.

    Loads models locally and performs inference using MLX.
    Implements model caching to avoid reloading on each request.
    """

    _instance = None
    _model = None
    _tokenizer = None
    _current_model_path: Optional[str] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self) -> None:
        """Initialize the MLX provider."""
        self._default_model = config.mlx_model_path

    @property
    def name(self) -> str:
        """Return the provider name."""
        return "mlx"

    def _load_model(self, model_path: str) -> Tuple[Any, Any]:
        """Load model and tokenizer, using cache if same model.

        Args:
            model_path: Path or name of the model to load

        Returns:
            Tuple of (model, tokenizer)
        """
        # Check if we need to reload
        if self._current_model_path == model_path and self._model is not None:
            logger.debug(f"Using cached model: {model_path}")
            return self._model, self._tokenizer

        # Load new model
        logger.info(f"Loading model: {model_path}")
        start_time = time.time()

        model, tokenizer = load(model_path)

        # Cache the model
        self._model = model
        self._tokenizer = tokenizer
        self._current_model_path = model_path

        load_time = time.time() - start_time
        logger.info(f"Model loaded in {load_time:.2f}s")

        return model, tokenizer

    def _prepare_prompt(self, messages: List[Dict[str, Any]], tokenizer: Any) -> str:
        """Prepare prompt from messages using tokenizer's chat template.

        Args:
            messages: List of message dictionaries
            tokenizer: The tokenizer instance

        Returns:
            Formatted prompt string
        """
        # Extract content from messages
        if tokenizer.chat_template is not None:
            # Use tokenizer's chat template
            prompt = tokenizer.apply_chat_template(
                messages,
                add_generation_prompt=True,
                tokenize=False,
            )
        else:
            # Fallback: concatenate messages
            prompt_parts = []
            for msg in messages:
                role = msg.get("role", "")
                content = msg.get("content", "")
                prompt_parts.append(f"{role}: {content}")
            prompt = "\n".join(prompt_parts)

        return prompt

    async def chat(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Handle non-streaming chat completion request.

        Args:
            request: The chat completion request

        Returns:
            The chat completion response
        """
        logger.debug(f"MLX chat request: {request}")

        # Extract request parameters
        model_path = request.get("model", self._default_model)
        messages = request.get("messages", [])
        max_tokens = max(1, request.get("max_tokens", 100) or 100)
        temperature = request.get("temperature", 0.7)
        top_p = request.get("top_p", 1.0)

        # Run in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,
            self._generate_sync,
            model_path,
            messages,
            max_tokens,
            temperature,
            top_p,
        )

        return result

    def _generate_sync(
        self,
        model_path: str,
        messages: List[Dict[str, Any]],
        max_tokens: int,
        temperature: float,
        top_p: float,
    ) -> Dict[str, Any]:
        """Synchronous generation for thread pool execution.

        Args:
            model_path: Model to use
            messages: Chat messages
            max_tokens: Maximum tokens to generate
            temperature: Sampling temperature
            top_p: Nucleus sampling parameter

        Returns:
            Chat completion response
        """
        # Load model
        model, tokenizer = self._load_model(model_path)

        # Prepare prompt
        prompt = self._prepare_prompt(messages, tokenizer)

        logger.debug(f"Prompt: {prompt[:100]}...")

        # Build sampler for temperature-controlled generation
        sampler = make_sampler(temp=temperature, top_p=top_p)

        # Generate response
        response_text = generate(
            model,
            tokenizer,
            prompt=prompt,
            max_tokens=max_tokens,
            sampler=sampler,
            verbose=False,
        )

        logger.debug(f"Response: {response_text[:100]}...")

        # Count tokens (approximate)
        prompt_tokens = len(tokenizer.encode(prompt))
        completion_tokens = len(tokenizer.encode(response_text))

        # Format response in OpenAI format
        return {
            "id": f"chatcmpl-{int(time.time())}",
            "object": "chat.completion",
            "created": int(time.time()),
            "model": model_path,
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": response_text,
                    },
                    "finish_reason": "stop",
                }
            ],
            "usage": {
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": prompt_tokens + completion_tokens,
            },
        }

    async def stream(
        self, request: Dict[str, Any]
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Handle streaming chat completion request.

        Args:
            request: The chat completion request

        Yields:
            Streaming response chunks
        """
        logger.debug(f"MLX stream request: {request}")

        # Extract request parameters
        model_path = request.get("model", self._default_model)
        messages = request.get("messages", [])
        max_tokens = max(1, request.get("max_tokens", 100) or 100)
        temperature = request.get("temperature", 0.7)
        top_p = request.get("top_p", 1.0)

        # Load model (sync, but should be fast if cached)
        loop = asyncio.get_event_loop()
        model, tokenizer = await loop.run_in_executor(
            None,
            self._load_model,
            model_path,
        )

        # Prepare prompt
        prompt = self._prepare_prompt(messages, tokenizer)

        logger.debug(f"Streaming prompt: {prompt[:100]}...")

        # Stream generation
        chunk_id = f"chatcmpl-{int(time.time())}"
        created = int(time.time())

        # Run streaming in thread pool
        async for token in self._stream_generate_async(
            model,
            tokenizer,
            prompt,
            max_tokens,
            temperature,
            top_p,
        ):
            chunk = {
                "id": chunk_id,
                "object": "chat.completion.chunk",
                "created": created,
                "model": model_path,
                "choices": [
                    {
                        "index": 0,
                        "delta": {"content": token},
                        "finish_reason": None,
                    }
                ],
            }
            yield chunk

        # Send final chunk with finish_reason
        final_chunk = {
            "id": chunk_id,
            "object": "chat.completion.chunk",
            "created": created,
            "model": model_path,
            "choices": [
                {
                    "index": 0,
                    "delta": {},
                    "finish_reason": "stop",
                }
            ],
        }
        yield final_chunk

    async def _stream_generate_async(
        self,
        model: Any,
        tokenizer: Any,
        prompt: str,
        max_tokens: int,
        temperature: float,
        top_p: float,
    ) -> AsyncGenerator[str, None]:
        """Async wrapper for streaming generation.

        Args:
            model: The model instance
            tokenizer: The tokenizer instance
            prompt: The prompt string
            max_tokens: Maximum tokens to generate
            temperature: Sampling temperature
            top_p: Nucleus sampling parameter

        Yields:
            Generated tokens
        """
        # Build sampler from temperature/top_p (mlx_lm >= 0.18 API)
        sampler = make_sampler(temp=temperature, top_p=top_p)

        # Create an async generator from the sync stream
        for token_data in stream_generate(
            model,
            tokenizer,
            prompt=prompt,
            max_tokens=max_tokens,
            sampler=sampler,
        ):
            # token_data is a GenerationResponse object with a .text attribute
            token_str = token_data.text

            # Yield control to event loop
            await asyncio.sleep(0)
            yield token_str

    async def models(self) -> Dict[str, Any]:
        """List available models.

        Returns:
            Dictionary containing available models
        """
        logger.debug("MLX models request")

        # Return currently loaded model
        models_list = []

        if self._current_model_path:
            models_list.append(
                {
                    "id": self._current_model_path,
                    "object": "model",
                    "created": int(time.time()),
                    "owned_by": "mlx",
                }
            )

        # Add default model if different
        if self._default_model and self._default_model != self._current_model_path:
            models_list.append(
                {
                    "id": self._default_model,
                    "object": "model",
                    "created": int(time.time()),
                    "owned_by": "mlx",
                }
            )

        return {
            "object": "list",
            "data": models_list,
        }


__all__ = ["MLXProvider"]

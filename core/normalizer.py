"""Request and response normalization logic."""

import json
import logging
import re
from typing import Any, Dict, Optional

import config as config_module

logger = logging.getLogger(__name__)

config = config_module.config

_JSON_SYSTEM_PROMPT = (
    "You must respond with valid JSON only. "
    "Do not include any explanation, markdown, or text outside the JSON object."
)

_JSON_SCHEMA_SYSTEM_PROMPT = (
    "You must respond with valid JSON that strictly conforms to the following JSON Schema.\n"
    "Do not include any explanation, markdown code fences, or text outside the JSON.\n\n"
    "JSON Schema:\n{schema}"
)


def _extract_json(text: str) -> str:
    """Extract a JSON object or array from raw model output.

    Strips markdown code fences and returns the first valid JSON value found.
    Raises ValueError if no valid JSON can be found.
    """
    # Strip markdown code fences (```json ... ``` or ``` ... ```)
    stripped = re.sub(r"```(?:json)?\s*", "", text).replace("```", "").strip()

    # Try the whole stripped text first
    try:
        parsed = json.loads(stripped)
        return json.dumps(parsed)
    except json.JSONDecodeError:
        pass

    # Find the first {...} or [...] block
    for pattern in (r"\{.*\}", r"\[.*\]"):
        match = re.search(pattern, stripped, re.DOTALL)
        if match:
            try:
                parsed = json.loads(match.group())
                return json.dumps(parsed)
            except json.JSONDecodeError:
                continue

    raise ValueError(f"Could not extract valid JSON from model output: {text[:200]!r}")


def _validate_schema(data: Any, schema: Dict[str, Any]) -> None:
    """Validate data against a JSON schema using jsonschema if available."""
    try:
        import jsonschema

        jsonschema.validate(instance=data, schema=schema)
    except ImportError:
        logger.warning("jsonschema not installed; skipping schema validation")
    except Exception as exc:
        raise ValueError(f"Response does not conform to the requested JSON schema: {exc}") from exc


class Normalizer:
    """Normalizes requests and responses across different providers.

    Handles:
    - Tool injection (system prompt and temperature override)
    - Structured output (response_format: json_object / json_schema)
    - Response fixing (negative usage values, reasoning field handling)
    """

    @staticmethod
    def normalize_request(request: Dict[str, Any]) -> Dict[str, Any]:
        """Normalize incoming request before sending to provider.

        Args:
            request: The incoming request dictionary

        Returns:
            Normalized request dictionary
        """
        # --- Structured output: inject system prompt ---
        response_format = request.get("response_format")
        if response_format:
            fmt_type = (
                response_format.get("type")
                if isinstance(response_format, dict)
                else getattr(response_format, "type", None)
            )

            if fmt_type in ("json_object", "json_schema"):
                messages = request.get("messages", [])

                if fmt_type == "json_schema":
                    json_schema_def = (
                        response_format.get("json_schema")
                        if isinstance(response_format, dict)
                        else getattr(response_format, "json_schema", None)
                    )
                    schema = (
                        json_schema_def.get("schema")
                        if isinstance(json_schema_def, dict)
                        else getattr(json_schema_def, "schema", None)
                    ) if json_schema_def else None

                    system_content = _JSON_SCHEMA_SYSTEM_PROMPT.format(
                        schema=json.dumps(schema, indent=2) if schema else "{}"
                    )
                else:
                    system_content = _JSON_SYSTEM_PROMPT

                # Prepend or replace the system message
                has_system = any(
                    (msg.get("role") if isinstance(msg, dict) else getattr(msg, "role", None)) == "system"
                    for msg in messages
                )
                if has_system:
                    for msg in messages:
                        role = msg.get("role") if isinstance(msg, dict) else getattr(msg, "role", None)
                        if role == "system":
                            existing = msg.get("content") if isinstance(msg, dict) else getattr(msg, "content", "")
                            new_content = f"{existing}\n\n{system_content}" if existing else system_content
                            if isinstance(msg, dict):
                                msg["content"] = new_content
                            else:
                                msg.content = new_content
                            break
                else:
                    messages = [{"role": "system", "content": system_content}] + list(messages)
                    request["messages"] = messages

                logger.debug(f"Structured output mode: {fmt_type}")

        # --- Tools: inject system prompt and lower temperature ---
        tools = request.get("tools")
        has_tools = tools is not None and len(tools) > 0

        if has_tools:
            logger.debug("Request contains tools, applying tool-specific modifications")

            messages = request.get("messages", [])
            has_system = any(
                (msg.get("role") if isinstance(msg, dict) else getattr(msg, "role", None)) == "system"
                for msg in messages
            )

            if not has_system:
                logger.debug("Injecting tool system prompt")
                messages.insert(
                    0, {"role": "system", "content": config.tool_system_prompt}
                )
                request["messages"] = messages

            if "temperature" not in request or request["temperature"] is None:
                logger.debug(
                    f"Setting temperature to {config.tool_temperature} for tool use"
                )
                request["temperature"] = config.tool_temperature
            elif request["temperature"] > config.tool_temperature:
                logger.debug(
                    f"Lowering temperature from {request['temperature']} to {config.tool_temperature} for tool use"
                )
                request["temperature"] = config.tool_temperature

        return request

    @staticmethod
    def normalize_response(
        response: Dict[str, Any],
        request: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Normalize provider response before returning to client.

        Args:
            response: The response dictionary from provider
            request: The original request dictionary (used for response_format)

        Returns:
            Normalized response dictionary
        """
        # Fix negative usage values
        usage = response.get("usage")
        if usage:
            if usage.get("prompt_tokens", 0) < 0:
                logger.debug(f"Fixing negative prompt_tokens: {usage['prompt_tokens']}")
                usage["prompt_tokens"] = 0

            if usage.get("completion_tokens", 0) < 0:
                logger.debug(
                    f"Fixing negative completion_tokens: {usage['completion_tokens']}"
                )
                usage["completion_tokens"] = 0

            if usage.get("total_tokens", 0) < 0:
                logger.debug(f"Fixing negative total_tokens: {usage['total_tokens']}")
                usage["total_tokens"] = usage.get("prompt_tokens", 0) + usage.get(
                    "completion_tokens", 0
                )

        # Handle reasoning field - move to content if content is empty
        choices = response.get("choices", [])
        for choice in choices:
            message = choice.get("message")
            if message:
                Normalizer._normalize_message(message)

        # --- Structured output: extract and validate JSON ---
        if request:
            response_format = request.get("response_format")
            if response_format:
                fmt_type = (
                    response_format.get("type")
                    if isinstance(response_format, dict)
                    else getattr(response_format, "type", None)
                )

                if fmt_type in ("json_object", "json_schema"):
                    schema = None
                    if fmt_type == "json_schema":
                        json_schema_def = (
                            response_format.get("json_schema")
                            if isinstance(response_format, dict)
                            else getattr(response_format, "json_schema", None)
                        )
                        schema = (
                            json_schema_def.get("schema")
                            if isinstance(json_schema_def, dict)
                            else getattr(json_schema_def, "schema", None)
                        ) if json_schema_def else None

                    for choice in choices:
                        message = choice.get("message", {})
                        raw_content = message.get("content", "") or ""
                        try:
                            json_str = _extract_json(raw_content)
                            if schema:
                                _validate_schema(json.loads(json_str), schema)
                            message["content"] = json_str
                            logger.debug("Structured output: extracted and validated JSON response")
                        except ValueError as exc:
                            logger.warning(f"Structured output extraction failed: {exc}")
                            # Leave content as-is; don't break the response

        return response

    @staticmethod
    def normalize_stream_chunk(chunk: Dict[str, Any]) -> Dict[str, Any]:
        """Normalize streaming response chunk.

        Args:
            chunk: The streaming response chunk

        Returns:
            Normalized chunk dictionary
        """
        # Handle reasoning field in delta
        choices = chunk.get("choices", [])
        for choice in choices:
            delta = choice.get("delta")
            if delta:
                Normalizer._normalize_message(delta)

        return chunk

    @staticmethod
    def _normalize_message(message: Dict[str, Any]) -> None:
        """Normalize message object in-place.

        Moves reasoning field to content if content is empty.

        Args:
            message: The message dictionary to normalize
        """
        content = message.get("content")
        reasoning = message.get("reasoning")

        if reasoning and (content is None or content == ""):
            logger.debug("Moving reasoning field to content")
            message["content"] = reasoning
            del message["reasoning"]


__all__ = ["Normalizer"]

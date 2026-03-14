"""Pydantic schemas for request and response validation."""

from typing import Any, Dict, List, Literal, Optional, Union

from pydantic import BaseModel, Field


class Message(BaseModel):
    """Chat message."""

    role: str
    content: Optional[str] = None
    name: Optional[str] = None
    tool_calls: Optional[List[Dict[str, Any]]] = None
    tool_call_id: Optional[str] = None


class Tool(BaseModel):
    """Function tool definition."""

    type: Literal["function"] = "function"
    function: Dict[str, Any]


class JsonSchemaFormat(BaseModel):
    """JSON schema definition for structured output."""

    name: str
    schema: Dict[str, Any]
    strict: Optional[bool] = None
    description: Optional[str] = None


class ResponseFormat(BaseModel):
    """Response format specification (OpenAI-compatible)."""

    type: Literal["text", "json_object", "json_schema"] = "text"
    json_schema: Optional[JsonSchemaFormat] = None


class ChatRequest(BaseModel):
    """Chat completion request."""

    model: str
    messages: List[Message]
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    stream: Optional[bool] = False
    tools: Optional[List[Tool]] = None
    tool_choice: Optional[Union[str, Dict[str, Any]]] = None
    top_p: Optional[float] = None
    frequency_penalty: Optional[float] = None
    presence_penalty: Optional[float] = None
    stop: Optional[Union[str, List[str]]] = None
    response_format: Optional[ResponseFormat] = None

    class Config:
        extra = "allow"  # Allow additional fields for provider-specific options


class Usage(BaseModel):
    """Token usage information."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class Choice(BaseModel):
    """Chat completion choice."""

    index: int
    message: Message
    finish_reason: Optional[str] = None


class ChatResponse(BaseModel):
    """Chat completion response."""

    id: str
    object: str = "chat.completion"
    created: int
    model: str
    choices: List[Choice]
    usage: Optional[Usage] = None


class StreamChoice(BaseModel):
    """Streaming chat completion choice."""

    index: int
    delta: Dict[str, Any]
    finish_reason: Optional[str] = None


class StreamResponse(BaseModel):
    """Streaming chat completion response chunk."""

    id: str
    object: str = "chat.completion.chunk"
    created: int
    model: str
    choices: List[StreamChoice]


class Model(BaseModel):
    """Model information."""

    id: str
    object: str = "model"
    created: Optional[int] = None
    owned_by: Optional[str] = None


class ModelsResponse(BaseModel):
    """List models response."""

    object: str = "list"
    data: List[Model]


__all__ = [
    "Message",
    "Tool",
    "ChatRequest",
    "ChatResponse",
    "StreamResponse",
    "ModelsResponse",
    "Usage",
    "Choice",
    "StreamChoice",
    "Model",
]

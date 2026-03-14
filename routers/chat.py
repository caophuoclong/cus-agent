"""Chat completion endpoints."""

import json
import logging
from typing import Any, Dict, Union

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response, StreamingResponse

from core.router import router as proxy_router
from models.schemas import ChatRequest

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1", tags=["chat"])


@router.post("/chat/completions", response_model=None)
async def chat_completions(request: ChatRequest):
    """Handle chat completion requests (streaming and non-streaming).

    Args:
        request: The chat completion request

    Returns:
        Chat completion response or streaming response
    """
    try:
        request_dict = request.model_dump(exclude_none=True)

        # Check if streaming is requested
        if request.stream:
            return StreamingResponse(
                stream_generator(request_dict), media_type="text/event-stream"
            )

        # Non-streaming response
        response = await proxy_router.chat(request_dict)
        return response

    except Exception as e:
        logger.error(f"Error in chat completion: {e}")
        raise HTTPException(status_code=500, detail=str(e))


async def stream_generator(request: Dict[str, Any]):
    """Generate streaming response chunks.

    Args:
        request: The chat completion request

    Yields:
        Server-sent event formatted chunks
    """
    try:
        async for chunk in proxy_router.stream(request):
            # Format as SSE
            chunk_json = json.dumps(chunk)
            yield f"data: {chunk_json}\n\n"

        # Send final [DONE] message
        yield "data: [DONE]\n\n"

    except Exception as e:
        logger.error(f"Error in stream generation: {e}")
        error_data = {"error": {"message": str(e), "type": "stream_error"}}
        yield f"data: {json.dumps(error_data)}\n\n"


__all__ = ["router"]

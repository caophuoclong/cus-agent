"""Models listing endpoints."""

import logging
from typing import Any, Dict

from fastapi import APIRouter, HTTPException

from core.router import router as proxy_router

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1", tags=["models"])


@router.get("/models")
async def list_models() -> Dict[str, Any]:
    """List available models from the current provider.

    Returns:
        List of available models
    """
    try:
        response = await proxy_router.models()
        return response

    except Exception as e:
        logger.error(f"Error listing models: {e}")
        raise HTTPException(status_code=500, detail=str(e))


__all__ = ["router"]

"""Main FastAPI application entrypoint."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from config import config
from core.plugin_manager import plugin_manager
from core.router import router as proxy_router
from routers import models, chat

# Configure logging
logging.basicConfig(
    level=getattr(logging, config.log_level),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan event handler for startup and shutdown."""
    # Startup
    logger.info("Starting AI Proxy Server")

    # Initialize router with providers
    proxy_router.initialize()
    logger.info("Router initialized")

    # Load plugins
    plugin_manager.load_plugins()
    logger.info(f"Loaded {len(plugin_manager.plugins)} plugins")

    # Log available routes
    logger.info("=" * 80)
    logger.info("Available Routes:")
    logger.info("=" * 80)

    for route in app.routes:
        if hasattr(route, "methods") and hasattr(route, "path"):
            methods = ", ".join(sorted(route.methods))
            path = route.path

            # Get route description from docstring or name
            description = "No description"
            if hasattr(route, "endpoint") and route.endpoint:
                if route.endpoint.__doc__:
                    # Get first line of docstring
                    description = route.endpoint.__doc__.strip().split("\n")[0]
                else:
                    description = route.endpoint.__name__.replace("_", " ").title()

            logger.info(f"  [{methods:20}] {path:40} - {description}")

    logger.info("=" * 80)
    logger.info(f"Server ready on port {config.proxy_port}")
    logger.info("=" * 80)

    yield  # Server is running

    # Shutdown
    logger.info("Shutting down AI Proxy Server")


# Create FastAPI app with lifespan handler
app = FastAPI(
    title="AI Proxy Server",
    description="Plugin-based proxy server for LLM providers",
    version="1.0.0",
    lifespan=lifespan,
)

# Include routers
app.include_router(chat.router)
app.include_router(models.router)


@app.get("/")
async def root():
    """Root endpoint."""
    return {"name": "AI Proxy Server", "version": "1.0.0", "status": "running"}


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "healthy"}


__all__ = ["app"]

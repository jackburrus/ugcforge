"""
UGCForge FastAPI Application

Main entry point for the UGCForge backend API.
"""

import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncGenerator

# Load environment variables BEFORE importing settings
from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .core.config import settings

# Configure logging
logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Plugin registry (initialized on startup)
plugin_registry = None


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan handler for startup/shutdown"""
    global plugin_registry

    logger.info("Starting UGCForge API...")

    # Initialize plugin registry
    import sys
    backend_dir = Path(__file__).parent.parent
    if str(backend_dir) not in sys.path:
        sys.path.insert(0, str(backend_dir))

    from plugins.registry import PluginRegistry

    plugins_dir = backend_dir / "plugins"
    config_path = settings.plugins_config_path

    plugin_registry = PluginRegistry(
        plugins_dir=plugins_dir,
        config_path=config_path,
    )

    try:
        await plugin_registry.initialize()
        logger.info(f"Loaded {len(plugin_registry.list_enabled_plugins())} plugins")
    except Exception as e:
        logger.error(f"Failed to initialize plugin registry: {e}")

    yield

    # Shutdown
    logger.info("Shutting down UGCForge API...")
    if plugin_registry:
        await plugin_registry.shutdown()


# Create FastAPI app
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="AI-powered UGC video generation platform",
    lifespan=lifespan,
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Health check endpoint
@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "app": settings.app_name,
        "version": settings.app_version,
    }


# Plugin info endpoint
@app.get("/plugins")
async def list_plugins():
    """List all available plugins"""
    if plugin_registry is None:
        return {"plugins": [], "error": "Plugin registry not initialized"}

    plugins = plugin_registry.list_enabled_plugins()
    return {
        "plugins": [
            {
                "id": p.id,
                "name": p.name,
                "version": p.version,
                "capabilities": [c.value for c in p.capabilities],
                "description": p.description,
                "source": p.source,
                "quality_score": p.quality_score,
                "speed_score": p.speed_score,
            }
            for p in plugins
        ]
    }


# Import and include API routers
from .api.v1 import router as api_v1_router

app.include_router(api_v1_router, prefix=settings.api_v1_prefix)


def get_plugin_registry():
    """Get the global plugin registry"""
    return plugin_registry

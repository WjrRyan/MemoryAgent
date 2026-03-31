"""Main FastAPI application for MemoryAgent."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from memoryagent.api.routes import health_routes, memory_routes, profile_routes, analysis_routes
from memoryagent.api.dependencies import get_settings, get_memory_manager, get_profile_pipeline
from memoryagent.config.settings import Settings

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifespan."""
    settings: Settings = get_settings()

    # Startup
    logger.info(f"Starting {settings.app_name} v{settings.app_version}")

    # Initialize services
    memory_manager = get_memory_manager()
    profile_pipeline = get_profile_pipeline()

    await memory_manager.initialize()
    await profile_pipeline.initialize()

    logger.info("Services initialized successfully")

    yield

    # Shutdown
    logger.info("Shutting down services...")
    await memory_manager.close()
    await profile_pipeline.close()
    logger.info("Shutdown complete")


def create_app() -> FastAPI:
    """Create and configure FastAPI application."""
    settings: Settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # Configure CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.api.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Include routers
    app.include_router(health_routes.router)
    app.include_router(memory_routes.router)
    app.include_router(profile_routes.router)
    app.include_router(analysis_routes.router)

    # Health check endpoint at root
    @app.get("/")
    async def root():
        return {
            "name": settings.app_name,
            "version": settings.app_version,
            "status": "running",
        }

    return app


# Create app instance
app = create_app()


def main():
    """Run the application using uvicorn."""
    import uvicorn

    settings: Settings = get_settings()

    uvicorn.run(
        "memoryagent.main:app",
        host=settings.api.host,
        port=settings.api.port,
        reload=settings.api.reload,
        workers=settings.api.workers,
        log_level=settings.api.log_level.lower(),
    )


if __name__ == "__main__":
    main()

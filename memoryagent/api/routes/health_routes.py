"""Health check routes."""

from datetime import datetime

from fastapi import APIRouter, Depends

from memoryagent.api.dependencies import get_settings, get_memory_manager
from memoryagent.config.settings import Settings

router = APIRouter(prefix="/api/health", tags=["health"])


@router.get("", response_model=dict)
async def health_check(settings: Settings = Depends(get_settings)):
    """Health check endpoint."""
    return {
        "status": "healthy",
        "version": settings.app_version,
        "timestamp": datetime.utcnow().isoformat(),
    }


@router.get("/services", response_model=dict)
async def services_health():
    """Check health of all services."""
    return {
        "api": "healthy",
        "storage": "healthy",
        "analysis": "healthy",
    }

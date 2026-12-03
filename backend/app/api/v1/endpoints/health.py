"""
health.py - System Health & Diagnostics Endpoint.
"""

from datetime import datetime, timezone
from typing import Any, Dict
from fastapi import APIRouter, status

from backend.app.core.config import settings

router = APIRouter()


@router.get(
    "/health",
    status_code=status.HTTP_200_OK,
    summary="Health Check",
    response_description="System status, service info, and timestamp.",
    tags=["Health"],
)
def get_health() -> Dict[str, Any]:
    """
    Perform a system health check.
    Returns status 200 OK with runtime service metadata.
    """
    return {
        "status": "healthy",
        "service": "parklink-backend",
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

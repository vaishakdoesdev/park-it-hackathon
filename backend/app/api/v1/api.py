"""
api.py - Aggregator router for API version 1.
"""

from fastapi import APIRouter
from backend.app.api.v1.endpoints import (
    admin,
    auth,
    availability,
    database,
    health,
    locations,
    parking,
    payments,
    users,
    vision,
)

api_router = APIRouter()

# Include health endpoint (accessible at /api/v1/health)
api_router.include_router(health.router, tags=["Health"])

# Include database health & history endpoints (accessible at /api/v1/database and /api/v1/parking-lots/{lot_id}/history)
api_router.include_router(database.router)

# Include parking lots & slots endpoints (accessible at /api/v1/parking-lots)
api_router.include_router(parking.router)

# Include camera & vision endpoints (accessible at /api/v1/camera and /api/v1/vision)
api_router.include_router(vision.router)

# Include real-time availability endpoints (accessible at /api/v1/parking-lots/{lot_id}/availability)
api_router.include_router(availability.router)

# Include payment endpoints (accessible at /api/v1/payments)
api_router.include_router(payments.router)

# Include location and telemetry endpoints (accessible at /api/v1/locations, etc.)
api_router.include_router(locations.router)

# Include authentication endpoints (accessible at /api/v1/auth)
api_router.include_router(auth.router)

# Include user endpoints (accessible at /api/v1/users)
api_router.include_router(users.router)

# Include protected admin endpoints (accessible at /api/v1/admin)
api_router.include_router(admin.router)

"""
availability.py - Parking Lot Availability API Endpoints (Step 4).

Implements:
  - GET /api/parking-lots/{lot_id}/availability
  - GET /api/parking-lots/{lot_id}/availability/summary
"""

from fastapi import APIRouter, HTTPException, Path, status

from backend.app.schemas.availability import (
    LotAvailabilityResponse,
    LotAvailabilitySummaryResponse,
)
from backend.app.services.availability_service import availability_service

router = APIRouter()


@router.get(
    "/parking-lots/{lot_id}/availability",
    response_model=LotAvailabilityResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Real-Time Parking Lot Availability",
    description="Retrieve live parking availability, occupancy percentages, and individual slot availability for a specific facility.",
    tags=["Availability"],
)
def get_parking_lot_availability(
    lot_id: str = Path(..., description="Unique parking lot identifier (e.g. LOT_001)"),
) -> LotAvailabilityResponse:
    """Retrieve full real-time availability breakdown for a parking facility."""
    try:
        return availability_service.calculate_availability(lot_id=lot_id, include_slots=True)  # type: ignore[return-value]
    except KeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Parking lot '{lot_id}' was not found.",
        )
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Parking configuration file unavailable: {exc}",
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid parking configuration: {exc}",
        )


@router.get(
    "/parking-lots/{lot_id}/availability/summary",
    response_model=LotAvailabilitySummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Parking Lot Availability Summary",
    description="Retrieve high-level availability statistics (counts and percentages) without detailed per-slot geometries.",
    tags=["Availability"],
)
def get_parking_lot_availability_summary(
    lot_id: str = Path(..., description="Unique parking lot identifier (e.g. LOT_001)"),
) -> LotAvailabilitySummaryResponse:
    """Retrieve summary availability statistics for a parking facility."""
    try:
        return availability_service.get_availability_summary(lot_id=lot_id)
    except KeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Parking lot '{lot_id}' was not found.",
        )
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Parking configuration file unavailable: {exc}",
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid parking configuration: {exc}",
        )

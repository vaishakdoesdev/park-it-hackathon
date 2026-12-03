"""
parking.py - Parking Lot and Slot Management API Endpoints.

Implements:
  - GET /api/parking-lots
  - GET /api/parking-lots/{lot_id}
  - GET /api/parking-lots/{lot_id}/slots
  - GET /api/parking-lots/{lot_id}/slots/{slot_id}
"""

from typing import List
from fastapi import APIRouter, HTTPException, Path, status

from backend.app.schemas.parking import (
    ParkingLotBase,
    ParkingLotDetailResponse,
    ParkingSlotResponse,
)
from backend.app.services.parking_service import parking_service

router = APIRouter()


@router.get(
    "/parking-lots",
    response_model=List[ParkingLotBase],
    status_code=status.HTTP_200_OK,
    summary="List All Parking Lots",
    description="Retrieve a list of all configured parking lots and their summary metadata.",
    tags=["Parking Lots"],
)
def get_parking_lots() -> List[ParkingLotBase]:
    """Retrieve all configured parking lots."""
    return parking_service.get_all_lots()


@router.get(
    "/parking-lots/{lot_id}",
    response_model=ParkingLotDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Parking Lot Details",
    description="Retrieve full configuration and all calibrated parking slots for a specific lot.",
    tags=["Parking Lots"],
)
def get_parking_lot_by_id(
    lot_id: str = Path(..., description="Unique parking lot identifier (e.g. LOT_001)"),
) -> ParkingLotDetailResponse:
    """Retrieve details and calibrated slots of a specific parking lot."""
    try:
        return parking_service.get_lot(lot_id)
    except KeyError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Parking lot '{lot_id}' was not found.",
        )
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Configuration file unavailable for parking lot '{lot_id}': {exc}",
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid parking lot calibration data: {exc}",
        )


@router.get(
    "/parking-lots/{lot_id}/slots",
    response_model=List[ParkingSlotResponse],
    status_code=status.HTTP_200_OK,
    summary="Get Parking Slots for Lot",
    description="Retrieve all calibrated parking slots belonging to the specified parking lot.",
    tags=["Parking Slots"],
)
def get_slots_for_lot(
    lot_id: str = Path(..., description="Unique parking lot identifier (e.g. LOT_001)"),
) -> List[ParkingSlotResponse]:
    """Retrieve all parking slots for a given parking lot."""
    try:
        return parking_service.get_slots(lot_id)
    except KeyError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Parking lot '{lot_id}' was not found.",
        )
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Configuration file unavailable for parking lot '{lot_id}': {exc}",
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid parking slot data: {exc}",
        )


@router.get(
    "/parking-lots/{lot_id}/slots/{slot_id}",
    response_model=ParkingSlotResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Specific Parking Slot",
    description="Retrieve geometry and details for an individual calibrated parking slot.",
    tags=["Parking Slots"],
)
def get_slot_by_id(
    lot_id: str = Path(..., description="Unique parking lot identifier (e.g. LOT_001)"),
    slot_id: str = Path(..., description="Unique parking slot identifier (e.g. P1)"),
) -> ParkingSlotResponse:
    """Retrieve a specific parking slot by ID."""
    try:
        return parking_service.get_slot(lot_id, slot_id)
    except KeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc).strip("'"),
        )
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Configuration file unavailable: {exc}",
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid parking slot data: {exc}",
        )

"""
parking.py - Pydantic Schemas for Parking Lot and Slot Management.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator, model_validator


class Point(BaseModel):
    """2D coordinate point [x, y]."""
    x: float = Field(..., ge=0.0, description="X coordinate")
    y: float = Field(..., ge=0.0, description="Y coordinate")


class NormalizedPoint(BaseModel):
    """Normalized 2D coordinate point in range [0.0, 1.0]."""
    x: float = Field(..., ge=0.0, le=1.0, description="Normalized X coordinate in range [0, 1]")
    y: float = Field(..., ge=0.0, le=1.0, description="Normalized Y coordinate in range [0, 1]")


class ParkingSlotResponse(BaseModel):
    """Individual parking slot response model."""
    slot_id: str = Field(..., description="Unique parking slot identifier (e.g. P1, P2)")
    lot_id: str = Field(..., description="Identifier of the parking facility this slot belongs to")
    points: List[List[float]] = Field(..., min_length=4, max_length=4, description="Raw pixel coordinate polygon [4 corner points]")
    normalized_points: List[List[float]] = Field(..., min_length=4, max_length=4, description="Normalized polygon coordinates in range [0, 1]")
    corner_count: int = Field(default=4, description="Number of polygon corners (always 4)")

    @property
    def id(self) -> str:
        """Convenience property for slot_id."""
        return self.slot_id

    @field_validator("points", "normalized_points")
    @classmethod
    def validate_corners(cls, v: List[List[float]]) -> List[List[float]]:
        if len(v) != 4:
            raise ValueError(f"Every parking slot must have exactly 4 corner points, got {len(v)}")
        for i, pt in enumerate(v):
            if len(pt) != 2:
                raise ValueError(f"Corner point {i+1} must be an [x, y] coordinate pair")
        return v

    @field_validator("normalized_points")
    @classmethod
    def validate_normalized_bounds(cls, v: List[List[float]]) -> List[List[float]]:
        for i, pt in enumerate(v):
            x, y = pt[0], pt[1]
            if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0):
                raise ValueError(f"Normalized coordinate point {i+1} ({x}, {y}) is outside valid range [0.0, 1.0]")
        return v


class ParkingLotBase(BaseModel):
    """Summary representation of a parking lot facility."""
    id: str = Field(..., description="Unique parking lot identifier")
    name: str = Field(..., description="Human-readable name of the parking lot")
    address: Optional[str] = Field(None, description="Physical street address")
    latitude: Optional[float] = Field(None, ge=-90.0, le=90.0, description="Geographic latitude coordinate")
    longitude: Optional[float] = Field(None, ge=-180.0, le=180.0, description="Geographic longitude coordinate")
    total_slots: int = Field(..., ge=0, description="Total calibrated parking slots")
    camera_id: Optional[str] = Field("CAM_01", description="Associated monitoring camera identifier")
    frame_resolution: Optional[List[int]] = Field(None, description="Camera capture resolution [width, height]")
    updated_at: Optional[str] = Field(None, description="ISO timestamp of last calibration update")
    available_slots: Optional[int] = Field(None, description="Count of currently available bays")
    occupied_slots: Optional[int] = Field(None, description="Count of currently occupied bays")
    uncertain_slots: Optional[int] = Field(None, description="Count of bays with uncertain status")
    occupancy_percentage: Optional[float] = Field(None, description="Real-time occupancy percentage")
    availability_status: Optional[str] = Field(None, description="Reliability status: LIVE or UNKNOWN")


class ParkingLotDetailResponse(ParkingLotBase):
    """Detailed parking lot model including complete slot definitions."""
    slots: List[ParkingSlotResponse] = Field(default_factory=list, description="Calibrated parking slots")

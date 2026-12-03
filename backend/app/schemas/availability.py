"""
availability.py - Pydantic Schemas for Parking Availability Engine (Step 4).

Defines models for real-time parking lot availability, occupancy statistics,
and individual slot availability state.
"""

from typing import Any, List, Literal, Optional
from pydantic import BaseModel, Field, model_validator


class SlotAvailabilityDetail(BaseModel):
    """Real-time availability status for an individual parking bay."""
    slot_id: str = Field(..., description="Unique parking slot identifier (e.g. P1)")
    status: Literal["EMPTY", "OCCUPIED", "UNCERTAIN"] = Field(..., description="Occupancy detection status")
    available: bool = Field(..., description="Whether the bay is currently available to park (true ONLY for EMPTY)")
    change_score: Optional[float] = Field(None, ge=0.0, le=1.0, description="Visual change score from reference image")
    confidence: Optional[float] = Field(None, ge=0.0, le=1.0, description="Confidence indicator for classification")
    last_updated: Optional[str] = Field(None, description="ISO-8601 timestamp of last evaluation")


class LotAvailabilitySummaryResponse(BaseModel):
    """Summary statistics for parking lot availability without individual slot details."""
    lot_id: str = Field(..., description="Unique parking facility identifier")
    parking_lot_id: Optional[str] = Field(None, description="Parking lot identifier alias")
    lot_name: Optional[str] = Field(None, description="Human-readable facility name")
    address: Optional[str] = Field(None, description="Physical street address")
    latitude: Optional[float] = Field(None, description="Geographic latitude coordinate")
    longitude: Optional[float] = Field(None, description="Geographic longitude coordinate")
    availability_status: Literal["LIVE", "UNKNOWN"] = Field(
        ...,
        description="Data reliability status: 'LIVE' when fresh camera frames are active, 'UNKNOWN' if disconnected or stale",
    )
    total_slots: int = Field(..., ge=0, description="Total configured parking slots in the facility")
    available_slots: int = Field(..., ge=0, description="Count of bays currently available (status == EMPTY)")
    occupied_slots: int = Field(..., ge=0, description="Count of bays currently occupied (status == OCCUPIED)")
    uncertain_slots: int = Field(..., ge=0, description="Count of bays with uncertain occupancy")
    availability_percentage: float = Field(..., ge=0.0, le=100.0, description="Percentage of available slots")
    occupancy_percentage: float = Field(..., ge=0.0, le=100.0, description="Percentage of occupied slots")
    last_updated: Optional[str] = Field(None, description="ISO-8601 timestamp of latest vision detection evaluation")
    camera_connected: bool = Field(False, description="Whether camera stream was connected during calculation")
    worker_running: bool = Field(False, description="Whether background vision worker is running")

    @model_validator(mode="before")
    @classmethod
    def sync_lot_ids(cls, data: Any) -> Any:
        if isinstance(data, dict):
            p_lot_id = data.get("parking_lot_id")
            lot_id = data.get("lot_id")
            if p_lot_id and not lot_id:
                data["lot_id"] = p_lot_id
            elif lot_id and not p_lot_id:
                data["parking_lot_id"] = lot_id
            if "parking_lot_id" not in data and "lot_id" in data:
                data["parking_lot_id"] = data["lot_id"]
        return data


class LotAvailabilityResponse(LotAvailabilitySummaryResponse):
    """Full parking lot availability response including per-slot breakdown."""
    slots: List[SlotAvailabilityDetail] = Field(
        default_factory=list,
        description="Per-slot availability status and metrics",
    )

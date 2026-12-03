"""
locations.py - Pydantic Schemas for Frontend Location and Telemetry Compatibility.

Provides camelCase serialization matching the PARKit driver and owner frontend expectations
while using genuine database models and live computer vision availability data.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, model_validator


class LocationSlotResponse(BaseModel):
    """Slot representation expected by frontend components."""
    id: str = Field(..., description="Unique slot ID (e.g. P1, P2)")
    number: str = Field(..., description="Display label (e.g. P-01, P-02)")
    slotNumber: Optional[str] = Field(None, description="Alias for number")
    status: str = Field(..., description="Occupancy state (EMPTY, OCCUPIED, UNCERTAIN)")
    isOccupied: bool = Field(default=False, description="True if occupied")
    type: str = Field(default="standard", description="Slot type: standard, ev, accessible")
    floor: str = Field(default="Surface", description="Floor tier: Surface, Ground, B1")

    @model_validator(mode="after")
    def populate_aliases(self) -> "LocationSlotResponse":
        if not self.slotNumber:
            self.slotNumber = self.number
        if self.status == "OCCUPIED":
            self.isOccupied = True
        return self


class CameraTelemetryResponse(BaseModel):
    """Camera health and telemetry metadata expected by frontend."""
    id: str = Field(..., description="Camera identifier")
    status: str = Field(..., description="Camera state: CONNECTED, OFFLINE, UNKNOWN")
    lastDetection: Optional[str] = Field(None, description="ISO timestamp of last frame analysis")
    confidenceScore: float = Field(0.0, description="Heuristic or model confidence score (0.0 to 1.0)")
    resolution: str = Field("1280x720", description="Frame resolution string")


class LocationCoordinates(BaseModel):
    """Geographic latitude and longitude."""
    lat: float = Field(..., ge=-90.0, le=90.0)
    lng: float = Field(..., ge=-180.0, le=180.0)


class LocationResponse(BaseModel):
    """Full location model returned by /api/locations and /api/locations/{location_id}."""
    id: str = Field(..., description="Unique location / lot identifier")
    name: str = Field(..., description="Facility display name")
    locality: Optional[str] = Field(None, description="Local city zone / area")
    district: str = Field(default="Mysore (Mysuru)", description="Administrative district")
    state: str = Field(default="Karnataka", description="State name")
    address: Optional[str] = Field(None, description="Physical street address")
    distanceMeters: Optional[float] = Field(None, description="Distance from origin in meters")
    hourlyRate: float = Field(default=30.0, description="Rate per hour in INR (₹)")
    ratePerHour: float = Field(default=30.0, description="Synonym for hourlyRate")
    camera: Optional[CameraTelemetryResponse] = Field(None, description="Camera sensor telemetry")
    slots: List[LocationSlotResponse] = Field(default_factory=list, description="Associated bays")
    coordinates: LocationCoordinates = Field(..., description="Latitude and longitude coordinates")
    totalSlots: int = Field(default=0, description="Total calibrated parking bays")
    availableSlots: int = Field(default=0, description="Currently vacant bays")
    occupiedSlots: int = Field(default=0, description="Currently filled bays")
    uncertainSlots: int = Field(default=0, description="Bays requiring visual confirmation")
    availabilityStatus: str = Field(default="UNKNOWN", description="Stream reliability: LIVE or UNKNOWN")
    status: str = Field(default="AVAILABLE", description="General location operational status")


class LocationStatusResponse(BaseModel):
    """Real-time availability and camera diagnostics returned by /api/locations/{location_id}/status."""
    locationId: str = Field(..., description="Location identifier")
    totalSlots: int = Field(default=0, description="Total calibrated bays")
    emptySlots: int = Field(default=0, description="Available bays (EMPTY)")
    occupiedSlots: int = Field(default=0, description="Occupied bays (OCCUPIED)")
    uncertainSlots: int = Field(default=0, description="Ambiguous bays (UNCERTAIN)")
    total: int = Field(default=0, description="Alias for totalSlots")
    empty: int = Field(default=0, description="Alias for emptySlots")
    occupied: int = Field(default=0, description="Alias for occupiedSlots")
    availabilityStatus: str = Field(default="UNKNOWN", description="LIVE or UNKNOWN")
    status: str = Field(default="LIVE", description="Alias for availabilityStatus")
    lastDetection: Optional[str] = Field(None, description="Timestamp of latest vision inference")
    camera: CameraTelemetryResponse = Field(..., description="Camera status object")

    @model_validator(mode="after")
    def populate_aliases(self) -> "LocationStatusResponse":
        self.total = self.totalSlots
        self.empty = self.emptySlots
        self.occupied = self.occupiedSlots
        self.status = self.availabilityStatus
        return self


class SystemHealthResponse(BaseModel):
    """System-wide operational diagnostics returned by /api/system/health."""
    status: str = Field(default="HEALTHY", description="System health status (HEALTHY / operational)")
    database: str = Field(default="HEALTHY", description="Database health status")
    cameraService: str = Field(default="HEALTHY", description="Camera service status")
    availabilityEngine: str = Field(default="HEALTHY", description="Availability engine status")
    visionInferenceAvgMs: int = Field(default=45, description="Average vision processing time in ms")
    activeCameras: int = Field(default=0, description="Count of streaming cameras")
    offlineCameras: int = Field(default=0, description="Count of disconnected cameras")
    apiLatencyMs: int = Field(default=5, description="Nominal API response latency in ms")
    uptimeSeconds: int = Field(default=0, description="Seconds since server startup")
    timestamp: Optional[str] = Field(None, description="ISO timestamp")
    camera: Dict[str, Any] = Field(default_factory=dict, description="Camera details")

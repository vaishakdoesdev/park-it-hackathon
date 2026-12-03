"""
vision.py - Pydantic Schemas for Live Camera and Vision Processing.
"""

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, model_validator


class CameraStatusResponse(BaseModel):
    """Camera hardware and stream status."""
    connected: bool = Field(..., description="Whether camera stream is currently active and delivering frames")
    camera_id: str = Field(..., description="Camera identifier")
    actual_resolution: Optional[List[int]] = Field(None, description="Live frame resolution [width, height] in pixels")
    last_frame_timestamp: Optional[str] = Field(None, description="ISO-8601 timestamp of last successfully processed frame")
    error_message: Optional[str] = Field(None, description="Diagnostic error message if disconnected or degraded")
    worker_running: bool = Field(False, description="Whether background vision worker is running")


class SlotDetectionResult(BaseModel):
    """Detection result for an individual parking bay."""
    slot_id: str = Field(..., description="Unique slot identifier (e.g. P1)")
    status: Literal["EMPTY", "OCCUPIED", "UNCERTAIN"] = Field(..., description="Occupancy state")
    change_score: float = Field(..., ge=0.0, le=1.0, description="Visual difference score (0.0 to 1.0)")
    confidence: Optional[float] = Field(None, ge=0.0, le=1.0, description="Heuristic reliability indicator")
    reason: Optional[str] = Field(None, description="Diagnostic reason for classification")
    last_updated: Optional[str] = Field(None, description="ISO-8601 timestamp of last evaluation")


class VisionDetectionsResponse(BaseModel):
    """Collection of latest detections for all calibrated slots."""
    lot_id: str = Field(default="LOT_001", description="Parking lot identifier")
    parking_lot_id: Optional[str] = Field(None, description="Parking lot identifier alias")
    camera_id: Optional[str] = Field(None, description="Camera identifier")
    frame_resolution: Optional[List[int]] = Field(None, description="Frame resolution [width, height] in pixels")
    timestamp: Optional[str] = Field(None, description="ISO-8601 timestamp of evaluation")
    camera_connected: bool = Field(False, description="Whether camera was connected during evaluation")
    total_slots: int = Field(0, ge=0, description="Total calibrated parking slots")
    empty_slots: int = Field(0, ge=0, description="Count of empty slots")
    occupied_slots: int = Field(0, ge=0, description="Count of occupied slots")
    uncertain_slots: int = Field(0, ge=0, description="Count of uncertain slots")
    available_percentage: float = Field(0.0, ge=0.0, le=100.0, description="Percentage of empty slots")
    slots: List[SlotDetectionResult] = Field(default_factory=list, description="Detailed per-slot detections")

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


class VisionControlResponse(BaseModel):
    """Response returned when starting or stopping the vision worker."""
    status: str = Field("success", description="Status string ('success' or 'error')")
    success: bool = Field(True, description="Whether the control action succeeded")
    message: str = Field(..., description="Status description")
    worker_running: bool = Field(..., description="Worker active state after action")
    camera_connected: bool = Field(False, description="Camera connection state after action")

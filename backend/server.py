"""
server.py - FastAPI Backend Service for PARKLINK.

Implements detection ingestion, parking lot live status, slot status,
and health endpoints according to Section 8 of the PARKLINK Project Requirements.
"""

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional, Union

from fastapi import FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator, model_validator

# Configure logging
logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(asctime)s - %(name)s - %(message)s")
logger = logging.getLogger("parklink.backend")

app = FastAPI(
    title="PARKLINK Smart Parking Backend",
    version="1.0.0",
    description="Real-time computer vision detection ingestion and parking lot management API.",
)

# Enable CORS for web dashboards and local testing
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Data Models ---

class SlotStatus(BaseModel):
    slot_id: str = Field(..., description="Unique parking slot identifier (e.g. P1, P2)")
    status: Literal["EMPTY", "OCCUPIED", "UNCERTAIN"] = Field(..., description="Occupancy state")
    change_score: float = Field(..., ge=0.0, le=1.0, description="Heuristic visual difference score")
    confidence: Optional[float] = Field(None, ge=0.0, le=1.0, description="Optional heuristic confidence score")


class DetectionIngestPayload(BaseModel):
    parking_lot_id: str = Field(..., description="Unique parking facility/lot identifier")
    camera_id: Optional[str] = Field("CAM_01", description="Camera stream identifier")
    timestamp: Union[datetime, str] = Field(..., description="ISO-8601 detection timestamp")
    total_slots: int = Field(..., ge=0, description="Total calibrated parking slots")
    empty_slots: int = Field(..., ge=0, description="Number of empty slots")
    occupied_slots: int = Field(..., ge=0, description="Number of occupied slots")
    uncertain_slots: int = Field(..., ge=0, description="Number of uncertain slots")
    available_percentage: float = Field(..., ge=0.0, le=100.0, description="Percentage of empty slots")
    slots: List[SlotStatus] = Field(..., description="Per-slot occupancy records")

    @model_validator(mode="before")
    @classmethod
    def handle_location_id_alias(cls, values: Any) -> Any:
        if isinstance(values, dict):
            # Support both 'parking_lot_id' and 'location_id' interchangeably
            if "parking_lot_id" not in values and "location_id" in values:
                values["parking_lot_id"] = values["location_id"]
        return values

    @model_validator(mode="after")
    def validate_counts_and_slots(self) -> "DetectionIngestPayload":
        # 1. Verify slot list length matches total_slots
        if len(self.slots) != self.total_slots:
            raise ValueError(f"total_slots ({self.total_slots}) does not match slots count ({len(self.slots)})")

        # 2. Verify sum of categories equals total_slots
        sum_slots = self.empty_slots + self.occupied_slots + self.uncertain_slots
        if sum_slots != self.total_slots:
            raise ValueError(
                f"Sum of slot counts ({sum_slots}) does not equal total_slots ({self.total_slots})"
            )

        # 3. Verify counts match the actual status values in slots
        actual_empty = sum(1 for s in self.slots if s.status == "EMPTY")
        actual_occupied = sum(1 for s in self.slots if s.status == "OCCUPIED")
        actual_uncertain = sum(1 for s in self.slots if s.status == "UNCERTAIN")

        if (actual_empty, actual_occupied, actual_uncertain) != (self.empty_slots, self.occupied_slots, self.uncertain_slots):
            raise ValueError(
                f"Declared counts ({self.empty_slots}E, {self.occupied_slots}O, {self.uncertain_slots}U) "
                f"do not match slot objects ({actual_empty}E, {actual_occupied}O, {actual_uncertain}U)"
            )

        # 4. Verify unique slot IDs
        slot_ids = [s.slot_id for s in self.slots]
        if len(slot_ids) != len(set(slot_ids)):
            raise ValueError(f"Duplicate slot IDs found in payload: {slot_ids}")

        # 5. Verify available percentage
        expected_pct = round((self.empty_slots / self.total_slots) * 100.0, 2) if self.total_slots > 0 else 0.0
        if abs(self.available_percentage - expected_pct) > 0.5:
            raise ValueError(
                f"Available percentage {self.available_percentage}% deviates from calculated {expected_pct}%"
            )

        return self


# --- In-Memory State Store ---
class StateStore:
    def __init__(self):
        # Current status per lot_id
        self.latest_status: Dict[str, Dict[str, Any]] = {}
        # History log per lot_id: list of payloads
        self.history: Dict[str, List[Dict[str, Any]]] = {}
        self.max_history_entries: int = 500

    def update_lot(self, payload: DetectionIngestPayload) -> None:
        lot_id = payload.parking_lot_id
        # Convert timestamp to ISO string if datetime
        ts_str = payload.timestamp.isoformat() if isinstance(payload.timestamp, datetime) else str(payload.timestamp)

        record = {
            "parking_lot_id": lot_id,
            "camera_id": payload.camera_id,
            "timestamp": ts_str,
            "received_at": datetime.now(timezone.utc).isoformat(),
            "total_slots": payload.total_slots,
            "empty_slots": payload.empty_slots,
            "occupied_slots": payload.occupied_slots,
            "uncertain_slots": payload.uncertain_slots,
            "available_percentage": payload.available_percentage,
            "slots": [s.model_dump() for s in payload.slots],
        }

        self.latest_status[lot_id] = record

        if lot_id not in self.history:
            self.history[lot_id] = []
        self.history[lot_id].append(record)
        if len(self.history[lot_id]) > self.max_history_entries:
            self.history[lot_id].pop(0)


store = StateStore()


# --- Endpoints ---

@app.get("/", tags=["Info"])
def root_info():
    """Service metadata and registered API endpoints."""
    return {
        "service": "PARKLINK Smart Parking Backend",
        "status": "online",
        "version": "1.0.0",
        "endpoints": {
            "health": "/api/system/health",
            "detection_ingestion": "/api/detections",
            "lot_status": "/api/locations/{location_id}/status",
            "lot_history": "/api/locations/{location_id}/history",
            "slot_status": "/api/slots/{slot_id}",
        },
    }


@app.get("/api/health", tags=["System"])
@app.get("/api/system/health", tags=["System"])
def system_health():
    """Health check endpoint for vision client and monitoring probes."""
    return {
        "status": "healthy",
        "service": "parklink-backend",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "active_lots": len(store.latest_status),
    }


@app.post("/api/detections", status_code=status.HTTP_201_CREATED, tags=["Vision Detection"])
def ingest_detection(payload: DetectionIngestPayload):
    """
    Ingest real-time parking detection results from the computer vision client.
    Validates slot counts, scores, and timestamp integrity.
    """
    store.update_lot(payload)
    logger.info(
        "Ingested detection for lot '%s': %d total slots (%d EMPTY, %d OCCUPIED, %d UNCERTAIN)",
        payload.parking_lot_id,
        payload.total_slots,
        payload.empty_slots,
        payload.occupied_slots,
        payload.uncertain_slots,
    )
    return {
        "status": "success",
        "message": f"Detection ingested for lot {payload.parking_lot_id}",
        "parking_lot_id": payload.parking_lot_id,
        "total_slots": payload.total_slots,
        "available_percentage": payload.available_percentage,
        "received_at": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/api/locations/{location_id}/status", tags=["Locations"])
def get_location_status(location_id: str):
    """Retrieve the latest live occupancy status for a given parking location."""
    lot_data = store.latest_status.get(location_id)
    if not lot_data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No occupancy data available for location '{location_id}'.",
        )
    return lot_data


@app.get("/api/locations/{location_id}/history", tags=["Locations"])
def get_location_history(location_id: str, limit: int = Query(50, ge=1, le=500)):
    """Retrieve historical occupancy records for a given parking location."""
    if location_id not in store.history:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No history found for location '{location_id}'.",
        )
    return store.history[location_id][-limit:]


@app.get("/api/slots/{slot_id}", tags=["Slots"])
def get_slot_status(slot_id: str, location_id: Optional[str] = None):
    """Retrieve current occupancy details for a specific slot ID."""
    matched_slots = []
    lots_to_search = [location_id] if location_id and location_id in store.latest_status else list(store.latest_status.keys())

    for lot in lots_to_search:
        lot_data = store.latest_status.get(lot, {})
        for s in lot_data.get("slots", []):
            if s.get("slot_id") == slot_id:
                matched_slots.append({"parking_lot_id": lot, **s})

    if not matched_slots:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Slot '{slot_id}' not found in active parking lots.",
        )

    return matched_slots[0] if len(matched_slots) == 1 else matched_slots


if __name__ == "__main__":
    import uvicorn
    print("\nStarting PARKLINK FastAPI Backend Server on http://127.0.0.1:8000 ...")
    uvicorn.run("backend.server:app", host="127.0.0.1", port=8000, reload=False)

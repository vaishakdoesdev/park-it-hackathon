"""
schemas.py - Data schemas and payload validation for PARKLINK Step 7.

Generates and validates structured JSON payloads containing real-time
parking occupancy information for transmission to the FastAPI backend.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional, Tuple, Union

from pydantic import BaseModel, Field, field_validator, model_validator


class SlotRecord(BaseModel):
    """Individual parking slot status record."""
    slot_id: str = Field(..., description="Unique parking slot identifier (e.g. P1, P2)")
    status: Literal["EMPTY", "OCCUPIED", "UNCERTAIN"] = Field(..., description="Occupancy classification")
    change_score: float = Field(..., ge=0.0, le=1.0, description="Visual change score (0.0 to 1.0)")
    confidence: Optional[float] = Field(None, ge=0.0, le=1.0, description="Heuristic confidence indicator")


class DetectionPayload(BaseModel):
    """Structured parking lot occupancy payload for backend ingestion."""
    parking_lot_id: str = Field(..., min_length=1, description="Identifier of the parking facility/lot")
    camera_id: str = Field(default="CAM_01", description="Identifier of the monitoring camera")
    timestamp: str = Field(..., description="ISO-8601 timestamp with timezone info")
    total_slots: int = Field(..., ge=0, description="Total number of calibrated parking slots")
    empty_slots: int = Field(..., ge=0, description="Count of empty slots")
    occupied_slots: int = Field(..., ge=0, description="Count of occupied slots")
    uncertain_slots: int = Field(..., ge=0, description="Count of uncertain slots")
    available_percentage: float = Field(..., ge=0.0, le=100.0, description="Percentage of empty slots")
    slots: List[SlotRecord] = Field(..., description="Detailed records for all calibrated slots")

    @field_validator("timestamp")
    @classmethod
    def validate_iso_timestamp(cls, val: str) -> str:
        """Verify the timestamp is a valid ISO-8601 string with timezone awareness."""
        try:
            dt = datetime.fromisoformat(val)
            if dt.tzinfo is None:
                raise ValueError("Timestamp must include timezone information (e.g. +05:30 or Z).")
        except Exception as exc:
            raise ValueError(f"Invalid ISO-8601 timestamp '{val}': {exc}")
        return val

    @model_validator(mode="after")
    def validate_consistency(self) -> "DetectionPayload":
        """Validate mathematical and logical consistency across all payload fields."""
        # 1. Slot count check
        if len(self.slots) != self.total_slots:
            raise ValueError(
                f"total_slots ({self.total_slots}) does not match the number of slot records ({len(self.slots)})."
            )

        # 2. Unique slot IDs check
        slot_ids = [s.slot_id for s in self.slots]
        if len(slot_ids) != len(set(slot_ids)):
            raise ValueError(f"Duplicate slot IDs detected: {slot_ids}")

        # 3. Sum of category counts
        category_sum = self.empty_slots + self.occupied_slots + self.uncertain_slots
        if category_sum != self.total_slots:
            raise ValueError(
                f"Sum of categories ({category_sum}) does not match total_slots ({self.total_slots})."
            )

        # 4. Status counts match individual records
        actual_empty = sum(1 for s in self.slots if s.status == "EMPTY")
        actual_occupied = sum(1 for s in self.slots if s.status == "OCCUPIED")
        actual_uncertain = sum(1 for s in self.slots if s.status == "UNCERTAIN")

        if (actual_empty, actual_occupied, actual_uncertain) != (self.empty_slots, self.occupied_slots, self.uncertain_slots):
            raise ValueError(
                f"Declared counts ({self.empty_slots}E, {self.occupied_slots}O, {self.uncertain_slots}U) "
                f"do not match actual slot statuses ({actual_empty}E, {actual_occupied}O, {actual_uncertain}U)."
            )

        # 5. Availability percentage calculation
        expected_pct = round((self.empty_slots / self.total_slots) * 100.0, 2) if self.total_slots > 0 else 0.0
        if abs(self.available_percentage - expected_pct) > 0.1:
            raise ValueError(
                f"available_percentage ({self.available_percentage}%) does not match calculated {expected_pct}%."
            )

        return self


def build_detection_payload(
    slot_results: Dict[str, Any],
    parking_lot_id: str = "LOT_001",
    camera_id: str = "CAM_01",
    timestamp: Optional[Union[datetime, str]] = None,
) -> DetectionPayload:
    """
    Construct a validated DetectionPayload from raw slot detection results.

    Args:
        slot_results: Dictionary mapping slot_id to SlotDetectionResult or dict containing
                      status, change_score, and optional confidence.
        parking_lot_id: Facility/lot identifier.
        camera_id: Monitoring camera identifier.
        timestamp: Optional explicit datetime or ISO string. Defaults to current local time with tz.

    Returns:
        DetectionPayload: Validated payload model ready for JSON serialization.
    """
    if timestamp is None:
        # Generate current local ISO-8601 timestamp with timezone offset
        ts_str = datetime.now(timezone.utc).astimezone().isoformat()
    elif isinstance(timestamp, datetime):
        if timestamp.tzinfo is None:
            ts_str = timestamp.replace(tzinfo=timezone.utc).astimezone().isoformat()
        else:
            ts_str = timestamp.isoformat()
    else:
        ts_str = str(timestamp)

    slot_records: List[SlotRecord] = []
    # Sort slot IDs naturally (e.g. P1, P2, P10)
    sorted_ids = sorted(slot_results.keys())

    empty_count = 0
    occupied_count = 0
    uncertain_count = 0

    for sid in sorted_ids:
        res = slot_results[sid]
        # Support either SlotDetectionResult object or dictionary
        if hasattr(res, "status"):
            st = str(res.status).upper()
            score = float(getattr(res, "change_score", 0.0))
            conf = getattr(res, "confidence", None)
            conf_val = float(conf) if conf is not None else None
        elif hasattr(res, "state"):
            st = str(res.state).upper()
            score = float(getattr(res, "change_score", 0.0))
            conf = getattr(res, "confidence", None)
            conf_val = float(conf) if conf is not None else None
        elif isinstance(res, dict):
            st = str(res.get("status") or res.get("state") or "UNCERTAIN").upper()
            score = float(res.get("change_score", 0.0))
            conf = res.get("confidence")
            conf_val = float(conf) if conf is not None else None
        else:
            st = "UNCERTAIN"
            score = 0.0
            conf_val = None

        if st not in ("EMPTY", "OCCUPIED", "UNCERTAIN"):
            st = "UNCERTAIN"

        if st == "EMPTY":
            empty_count += 1
        elif st == "OCCUPIED":
            occupied_count += 1
        else:
            uncertain_count += 1

        slot_records.append(
            SlotRecord(
                slot_id=sid,
                status=st,  # type: ignore
                change_score=round(max(0.0, min(1.0, score)), 4),
                confidence=round(max(0.0, min(1.0, conf_val)), 4) if conf_val is not None else None,
            )
        )

    total = len(slot_records)
    avail_pct = round((empty_count / total) * 100.0, 2) if total > 0 else 0.0

    return DetectionPayload(
        parking_lot_id=parking_lot_id,
        camera_id=camera_id,
        timestamp=ts_str,
        total_slots=total,
        empty_slots=empty_count,
        occupied_slots=occupied_count,
        uncertain_slots=uncertain_count,
        available_percentage=avail_pct,
        slots=slot_records,
    )


def validate_payload_dict(data: Dict[str, Any]) -> Tuple[bool, Optional[DetectionPayload], Optional[str]]:
    """
    Validate a dictionary against the DetectionPayload schema.

    Returns:
        tuple (is_valid, payload_obj, error_message)
    """
    try:
        payload = DetectionPayload.model_validate(data)
        return True, payload, None
    except Exception as exc:
        return False, None, str(exc)

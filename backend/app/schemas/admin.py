"""
admin.py - Pydantic Request/Response Schemas for PARKIT Admin Backend.
"""

from typing import Optional
from pydantic import BaseModel, Field, field_validator


def _validate_google_maps_url(url: str) -> str:
    cleaned = url.strip()
    if not cleaned:
        raise ValueError("Google Maps URL is required.")
    lower = cleaned.lower()
    if not (lower.startswith("http://") or lower.startswith("https://")):
        raise ValueError("Google Maps URL must start with http:// or https://.")
    allowed_hosts = ("google.com/maps", "maps.google.", "goo.gl/maps", "maps.app.goo.gl")
    if not any(h in lower for h in allowed_hosts):
        raise ValueError("URL must be a valid Google Maps link (e.g., https://maps.google.com/... or https://maps.app.goo.gl/...).")
    return cleaned


class AdminLoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=100)
    password: str = Field(..., min_length=1, max_length=200)


class LocationRegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    address: str = Field(..., min_length=5, max_length=255)
    google_maps_url: str = Field(..., min_length=10, max_length=500)
    total_slots: int = Field(..., ge=1, le=500)

    @field_validator("google_maps_url")
    @classmethod
    def check_maps_url(cls, v: str) -> str:
        return _validate_google_maps_url(v)


class LocationUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=100)
    address: Optional[str] = Field(None, min_length=5, max_length=255)
    google_maps_url: Optional[str] = Field(None, min_length=10, max_length=500)
    total_slots: Optional[int] = Field(None, ge=1, le=500)

    @field_validator("google_maps_url")
    @classmethod
    def check_maps_url(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return _validate_google_maps_url(v)


class SlotConfirmRequest(BaseModel):
    decision: str = Field(..., description="EMPTY or OCCUPIED")


class SpaceControlRequest(BaseModel):
    action: str = Field(..., description="stop_bookings, resume_bookings, reserve, or release")


class NotificationActionRequest(BaseModel):
    action: str = Field(..., description="EMPTY, OCCUPIED, or CHECK_CAMERA_FEED")


class GrantAccessRequest(BaseModel):
    subject_name: str = Field(..., min_length=1, max_length=120)
    slot_id: Optional[str] = Field(None, max_length=20)
    subject_contact: Optional[str] = Field(None, max_length=120)
    vehicle_plate: Optional[str] = Field(None, max_length=40)
    notes: Optional[str] = Field(None, max_length=500)

"""
base.py - SQLAlchemy Base and Metadata Aggregator.
"""

from backend.app.db.models import (
    AvailabilityHistory,
    Base,
    CameraDevice,
    ParkingLot,
    ParkingSlot,
    Payment,
    ProcessedWebhookEvent,
)

__all__ = [
    "Base",
    "ParkingLot",
    "ParkingSlot",
    "AvailabilityHistory",
    "CameraDevice",
    "Payment",
    "ProcessedWebhookEvent",
]

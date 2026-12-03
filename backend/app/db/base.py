"""
base.py - SQLAlchemy Base and Metadata Aggregator.
"""

from backend.app.db.models import (
    AvailabilityHistory,
    Base,
    CameraDevice,
    LocationPhoto,
    ParkingAccessRecord,
    ParkingLot,
    ParkingSlot,
    Payment,
    ProcessedWebhookEvent,
    RecentActivity,
    TransactionRecord,
    UncertaintyNotification,
)

__all__ = [
    "Base",
    "ParkingLot",
    "ParkingSlot",
    "AvailabilityHistory",
    "CameraDevice",
    "Payment",
    "ProcessedWebhookEvent",
    "LocationPhoto",
    "UncertaintyNotification",
    "ParkingAccessRecord",
    "TransactionRecord",
    "RecentActivity",
]

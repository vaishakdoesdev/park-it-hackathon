"""
models.py - SQLAlchemy ORM Models for PARKLINK (Step 5).

Entities:
  - ParkingLot: Represents a managed parking facility.
  - ParkingSlot: Represents individual calibrated bays in a facility.
  - AvailabilityHistory: Chronological snapshots of bay occupancy over time.
  - CameraDevice: Metadata and association for video cameras monitoring facilities.
"""

from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


def utc_now() -> datetime:
    """Return current UTC timestamp without timezone offset issues."""
    return datetime.now(timezone.utc)


class ParkingLot(Base):
    """
    Parking facility model.
    Stores metadata for each parking lot configured in PARKLINK.
    """
    __tablename__ = "parking_lots"

    id = Column(String(50), primary_key=True, index=True, comment="Unique lot ID (e.g. LOT_001)")
    name = Column(String(100), nullable=False, comment="Display name of the facility")
    location = Column(String(255), nullable=True, comment="Physical address or zone location")
    address = Column(String(255), nullable=True, comment="Physical street address")
    latitude = Column(Float, nullable=True, comment="Geographic latitude coordinate (-90 to 90)")
    longitude = Column(Float, nullable=True, comment="Geographic longitude coordinate (-180 to 180)")
    google_maps_url = Column(String(500), nullable=True, comment="Google Maps pinned link")
    camera_id = Column(String(50), nullable=False, default="CAM_01", comment="Associated default camera ID")
    total_slots = Column(Integer, nullable=False, default=0, comment="Total configured slots")
    is_active = Column(Boolean, nullable=False, default=True, comment="Whether facility is actively monitored")
    created_at = Column(DateTime, nullable=False, default=utc_now, comment="Record creation UTC timestamp")
    updated_at = Column(DateTime, nullable=False, default=utc_now, onupdate=utc_now, comment="Record last update UTC timestamp")

    # Relationships
    slots = relationship(
        "ParkingSlot",
        back_populates="parking_lot",
        cascade="all, delete-orphan",
        order_by="ParkingSlot.slot_id",
    )
    history = relationship(
        "AvailabilityHistory",
        back_populates="parking_lot",
        cascade="all, delete-orphan",
        order_by="AvailabilityHistory.recorded_at.desc()",
    )
    cameras = relationship(
        "CameraDevice",
        back_populates="parking_lot",
    )

    def __repr__(self) -> str:
        return f"<ParkingLot(id='{self.id}', name='{self.name}', total_slots={self.total_slots})>"


class ParkingSlot(Base):
    """
    Parking slot entity.
    Stores metadata for individual bays within a parking lot.
    """
    __tablename__ = "parking_slots"

    id = Column(Integer, primary_key=True, autoincrement=True)
    parking_lot_id = Column(
        String(50),
        ForeignKey("parking_lots.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="Foreign key to parent parking lot",
    )
    slot_id = Column(String(20), nullable=False, index=True, comment="Slot identifier (e.g. P1, P2)")
    status = Column(String(20), nullable=False, default="UNKNOWN", comment="Latest occupancy status")
    created_at = Column(DateTime, nullable=False, default=utc_now, comment="Record creation UTC timestamp")
    updated_at = Column(DateTime, nullable=False, default=utc_now, onupdate=utc_now, comment="Record last update UTC timestamp")

    # Unique constraint: slot_id must be unique within a parking lot
    __table_args__ = (
        UniqueConstraint("parking_lot_id", "slot_id", name="uq_parking_lot_slot"),
    )

    # Relationships
    parking_lot = relationship("ParkingLot", back_populates="slots")

    def __repr__(self) -> str:
        return f"<ParkingSlot(id={self.id}, lot='{self.parking_lot_id}', slot='{self.slot_id}', status='{self.status}')>"


class AvailabilityHistory(Base):
    """
    Historical availability log.
    Chronological record of parking occupancy states over time.
    """
    __tablename__ = "availability_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    parking_lot_id = Column(
        String(50),
        ForeignKey("parking_lots.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="Associated parking lot",
    )
    slot_id = Column(String(20), nullable=False, index=True, comment="Associated slot ID (e.g. P1)")
    status = Column(String(20), nullable=False, comment="Observed status (EMPTY, OCCUPIED, UNCERTAIN)")
    confidence = Column(Float, nullable=True, comment="Observation confidence score (0.0 to 1.0)")
    change_score = Column(Float, nullable=True, comment="Visual change score from reference image")
    recorded_at = Column(DateTime, nullable=False, default=utc_now, index=True, comment="UTC timestamp of snapshot")

    # Composite indexes for fast time-series queries and aggregations
    __table_args__ = (
        Index("idx_history_lot_recorded", "parking_lot_id", "recorded_at"),
        Index("idx_history_lot_slot_recorded", "parking_lot_id", "slot_id", "recorded_at"),
    )

    # Relationship
    parking_lot = relationship("ParkingLot", back_populates="history")

    def __repr__(self) -> str:
        return f"<AvailabilityHistory(lot='{self.parking_lot_id}', slot='{self.slot_id}', status='{self.status}', time='{self.recorded_at}')>"


class CameraDevice(Base):
    """
    Camera device registry model.
    Stores operational metadata and status for camera sensors.
    """
    __tablename__ = "camera_devices"

    camera_id = Column(String(50), primary_key=True, index=True, comment="Unique camera ID (e.g. CAM_01)")
    parking_lot_id = Column(
        String(50),
        ForeignKey("parking_lots.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="Associated parking lot",
    )
    status = Column(String(20), nullable=False, default="UNKNOWN", comment="Camera status (ONLINE, OFFLINE, UNKNOWN)")
    actual_width = Column(Integer, nullable=True, comment="Active capture stream frame width")
    actual_height = Column(Integer, nullable=True, comment="Active capture stream frame height")
    created_at = Column(DateTime, nullable=False, default=utc_now, comment="Device registration timestamp")
    updated_at = Column(DateTime, nullable=False, default=utc_now, onupdate=utc_now, comment="Device update timestamp")

    # Relationship
    parking_lot = relationship("ParkingLot", back_populates="cameras")

    def __repr__(self) -> str:
        return f"<CameraDevice(id='{self.camera_id}', lot='{self.parking_lot_id}', status='{self.status}')>"


class Payment(Base):
    """
    Payment record model for Stripe Checkout integration (Step 8).
    Supports unique session tracking, status progression, amounts, and completion timestamps.
    """
    __tablename__ = "payments"

    id = Column(String(50), primary_key=True, index=True, comment="Unique internal payment ID (e.g. PAY_xxx)")
    stripe_session_id = Column(String(255), unique=True, nullable=False, index=True, comment="Stripe Checkout Session ID (cs_test_...)")
    stripe_payment_intent_id = Column(String(255), nullable=True, index=True, comment="Stripe PaymentIntent ID (pi_...)")
    amount = Column(Float, nullable=False, comment="Payment amount in decimal currency units (e.g. 5.00)")
    amount_cents = Column(Integer, nullable=False, comment="Payment amount in smallest currency units (e.g. 500)")
    currency = Column(String(10), nullable=False, default="usd", comment="Three-letter ISO currency code")
    status = Column(String(50), nullable=False, default="PENDING", index=True, comment="Status: PENDING, COMPLETED, FAILED, CANCELLED, EXPIRED")
    customer_email = Column(String(255), nullable=True, comment="Customer email address")
    lot_id = Column(String(50), nullable=True, index=True, comment="Associated parking facility (optional)")
    slot_id = Column(String(20), nullable=True, comment="Associated parking bay (optional)")
    reservation_id = Column(String(50), nullable=True, index=True, comment="Associated reservation reference (nullable until Step 9)")
    description = Column(String(255), nullable=True, comment="Payment description")
    created_at = Column(DateTime, nullable=False, default=utc_now, index=True, comment="Creation UTC timestamp")
    completed_at = Column(DateTime, nullable=True, comment="Completion / verification UTC timestamp")

    __table_args__ = (
        Index("idx_payments_status_created", "status", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<Payment(id='{self.id}', session='{self.stripe_session_id}', amount={self.amount} {self.currency}, status='{self.status}')>"


class ProcessedWebhookEvent(Base):
    """
    Log of processed Stripe webhook event IDs to guarantee idempotency.
    Stripe may deliver the same webhook multiple times; this prevents duplicate processing.
    """
    __tablename__ = "processed_webhook_events"

    id = Column(String(255), primary_key=True, index=True, comment="Stripe Event ID (evt_...)")
    event_type = Column(String(100), nullable=False, comment="Stripe event type (e.g. checkout.session.completed)")
    stripe_session_id = Column(String(255), nullable=True, index=True, comment="Associated Stripe session ID")
    processed_at = Column(DateTime, nullable=False, default=utc_now, comment="Timestamp when event was processed")

    def __repr__(self) -> str:
        return f"<ProcessedWebhookEvent(id='{self.id}', type='{self.event_type}', time='{self.processed_at}')>"


"""
init_db.py - Idempotent Database Initialization and Seeding (Step 5).

Safely provisions database schema tables and synchronizes existing calibration
and facility definitions from configuration and parking_slots.json into persistent storage.
"""

import json
from pathlib import Path
from typing import Optional

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.db.base import Base
from backend.app.db.models import CameraDevice, ParkingLot, ParkingSlot, Payment, ProcessedWebhookEvent
from backend.app.db.session import engine as default_engine


def init_db(db: Session, engine_instance: Optional[Engine] = None) -> None:
    """
    Idempotent database initialization routine.

    1. Provisions all database tables using SQLAlchemy Base metadata.
    2. Imports/updates default facility metadata (LOT_001).
    3. Synchronizes calibrated parking slot IDs (P1, P2) from parking_slots.json.
    4. Registers camera hardware entry (CAM_01).

    Ensures zero duplicate records when executed repeatedly.
    Preserves parking_slots.json strictly without modifying or overwriting it.
    """
    bind_engine = engine_instance or default_engine
    logger.info("Initializing database tables on engine: %s", bind_engine.url)

    # 0. Lightweight SQLite migration: ensure new columns exist in parking_lots
    try:
        from sqlalchemy import text
        with bind_engine.connect() as conn:
            result = conn.execute(text("PRAGMA table_info(parking_lots);"))
            columns = [row[1] for row in result.fetchall()]
            if columns:  # table exists
                if "latitude" not in columns:
                    conn.execute(text("ALTER TABLE parking_lots ADD COLUMN latitude FLOAT;"))
                if "longitude" not in columns:
                    conn.execute(text("ALTER TABLE parking_lots ADD COLUMN longitude FLOAT;"))
                if "address" not in columns:
                    conn.execute(text("ALTER TABLE parking_lots ADD COLUMN address VARCHAR(255);"))
                if "google_maps_url" not in columns:
                    conn.execute(text("ALTER TABLE parking_lots ADD COLUMN google_maps_url VARCHAR(500);"))
                if "is_registered" not in columns:
                    conn.execute(text("ALTER TABLE parking_lots ADD COLUMN is_registered BOOLEAN NOT NULL DEFAULT 0;"))

            slot_result = conn.execute(text("PRAGMA table_info(parking_slots);"))
            slot_columns = [row[1] for row in slot_result.fetchall()]
            if slot_columns:
                if "display_name" not in slot_columns:
                    conn.execute(text("ALTER TABLE parking_slots ADD COLUMN display_name VARCHAR(50);"))
                if "booking_state" not in slot_columns:
                    conn.execute(text("ALTER TABLE parking_slots ADD COLUMN booking_state VARCHAR(20) NOT NULL DEFAULT 'open';"))
                if "detection_source" not in slot_columns:
                    conn.execute(text("ALTER TABLE parking_slots ADD COLUMN detection_source VARCHAR(20) NOT NULL DEFAULT 'automatic';"))
                if "confidence" not in slot_columns:
                    conn.execute(text("ALTER TABLE parking_slots ADD COLUMN confidence FLOAT;"))
                if "manual_override_at" not in slot_columns:
                    conn.execute(text("ALTER TABLE parking_slots ADD COLUMN manual_override_at DATETIME;"))
            conn.commit()
    except Exception as exc:
        logger.debug("SQLite column check / migration note: %s", exc)

    # 1. Create tables if they do not already exist
    Base.metadata.create_all(bind=bind_engine)

    # 2. Synchronize default parking lot facility (LOT_001)
    lot = db.query(ParkingLot).filter(ParkingLot.id == settings.DEFAULT_LOT_ID).first()
    if not lot:
        logger.info("Seeding default parking lot facility: %s", settings.DEFAULT_LOT_ID)
        lot = ParkingLot(
            id=settings.DEFAULT_LOT_ID,
            name=settings.DEFAULT_LOT_NAME,
            address=settings.DEFAULT_LOT_ADDRESS,
            latitude=settings.DEFAULT_LOT_LATITUDE,
            longitude=settings.DEFAULT_LOT_LONGITUDE,
            camera_id=settings.DEFAULT_CAMERA_ID,
            total_slots=0,
            is_active=True,
        )
        db.add(lot)
        db.flush()
    else:
        # Synchronize Mysuru coordinates / address from active settings
        if settings.DEFAULT_LOT_LATITUDE is not None:
            lot.latitude = settings.DEFAULT_LOT_LATITUDE
        if settings.DEFAULT_LOT_LONGITUDE is not None:
            lot.longitude = settings.DEFAULT_LOT_LONGITUDE
        if settings.DEFAULT_LOT_ADDRESS is not None:
            lot.address = settings.DEFAULT_LOT_ADDRESS
        db.flush()

    # 3. Synchronize camera sensor record (CAM_01)
    cam = db.query(CameraDevice).filter(CameraDevice.camera_id == settings.DEFAULT_CAMERA_ID).first()
    if not cam:
        logger.info("Seeding default camera sensor record: %s", settings.DEFAULT_CAMERA_ID)
        cam = CameraDevice(
            camera_id=settings.DEFAULT_CAMERA_ID,
            parking_lot_id=lot.id,
            status="UNKNOWN",
        )
        db.add(cam)
        db.flush()

    # 4. Read actual slot IDs from parking_slots.json (read-only, never overwrites)
    slots_file = settings.PARKING_SLOTS_FILE
    actual_slots = []
    if slots_file.is_file():
        try:
            with open(slots_file, "r", encoding="utf-8") as f:
                slots_data = json.load(f)
                raw_slots = slots_data.get("slots", [])
                for s in raw_slots:
                    sid = s.get("id") or s.get("slot_id")
                    if sid and isinstance(sid, str):
                        actual_slots.append(sid.strip().upper())
        except Exception as exc:
            logger.warning("Could not read parking slots file during init_db: %s", exc)

    # 5. Idempotently insert missing slots
    for sid in actual_slots:
        existing_slot = (
            db.query(ParkingSlot)
            .filter(
                ParkingSlot.parking_lot_id == lot.id,
                ParkingSlot.slot_id == sid,
            )
            .first()
        )
        if not existing_slot:
            logger.info("Importing parking slot '%s' into lot '%s'", sid, lot.id)
            new_slot = ParkingSlot(
                parking_lot_id=lot.id,
                slot_id=sid,
                status="UNKNOWN",
            )
            db.add(new_slot)

    db.flush()

    # 6. Update total_slots count on ParkingLot record
    total_count = db.query(ParkingSlot).filter(ParkingSlot.parking_lot_id == lot.id).count()
    lot.total_slots = total_count

    # 7. Commit changes safely
    db.commit()
    logger.info(
        "Database initialization complete. Lot '%s' registered with %d slot(s).",
        lot.id,
        lot.total_slots,
    )

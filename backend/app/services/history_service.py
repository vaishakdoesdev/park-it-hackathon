"""
history_service.py - Historical Availability and Snapshot Management Service (Step 5).

Handles recording of state changes, periodic snapshots, and historical time-series
analysis without placing database load inside computer vision frame capture loops.
"""

import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import and_, func
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.db.models import AvailabilityHistory, ParkingLot, ParkingSlot
from backend.app.schemas.history import HistoricalSummaryResponse
from backend.app.schemas.vision import SlotDetectionResult


class HistoryService:
    """
    Dedicated service for managing availability audit history and time-series summaries.
    """

    def __init__(self):
        # In-memory tracking of the last recorded state to optimize DB writes (record-on-change)
        self._last_status: Dict[Tuple[str, str], str] = {}
        # In-memory tracking of the last periodic snapshot epoch timestamp per parking lot
        self._last_snapshot_epoch: Dict[str, float] = {}

    def record_detections(
        self,
        db: Session,
        lot_id: str,
        detections: List[SlotDetectionResult],
        force_snapshot: bool = False,
    ) -> int:
        """
        Record occupancy observations according to the configured history strategy:
        1. On status change (if settings.HISTORY_RECORD_ON_CHANGE is True).
        2. On periodic snapshot timeout (if elapsed time >= settings.HISTORY_SNAPSHOT_INTERVAL_SECONDS).
        3. When force_snapshot is True.

        Also updates the latest known status on the ParkingSlot database entities.

        Returns:
            Number of AvailabilityHistory records inserted.
        """
        if not detections:
            return 0

        now_epoch = time.time()
        now_dt = datetime.now(timezone.utc)
        last_snap = self._last_snapshot_epoch.get(lot_id, 0.0)
        snapshot_due = force_snapshot or (
            now_epoch - last_snap >= settings.HISTORY_SNAPSHOT_INTERVAL_SECONDS
        )

        records_to_insert: List[AvailabilityHistory] = []
        updated_slots = False

        for det in detections:
            sid = det.slot_id.strip().upper()
            status = det.status.upper()
            key = (lot_id, sid)
            last_recorded = self._last_status.get(key)

            status_changed = settings.HISTORY_RECORD_ON_CHANGE and (last_recorded != status)

            # Insert history entry if status changed or periodic snapshot is due
            if status_changed or snapshot_due:
                records_to_insert.append(
                    AvailabilityHistory(
                        parking_lot_id=lot_id,
                        slot_id=sid,
                        status=status,
                        confidence=det.confidence,
                        change_score=det.change_score,
                        recorded_at=now_dt,
                    )
                )
                self._last_status[key] = status

            # Update latest status in ParkingSlot table
            slot_row = (
                db.query(ParkingSlot)
                .filter(
                    ParkingSlot.parking_lot_id == lot_id,
                    ParkingSlot.slot_id == sid,
                )
                .first()
            )
            if slot_row and slot_row.status != status:
                slot_row.status = status
                slot_row.updated_at = now_dt
                updated_slots = True

        if snapshot_due:
            self._last_snapshot_epoch[lot_id] = now_epoch

        if records_to_insert:
            db.bulk_save_objects(records_to_insert)

        if records_to_insert or updated_slots:
            try:
                db.commit()
                if records_to_insert:
                    logger.debug(
                        "Recorded %d history snapshot(s) for lot '%s'.",
                        len(records_to_insert),
                        lot_id,
                    )
            except Exception as exc:
                db.rollback()
                logger.error("Failed to persist availability history: %s", exc)
                raise

        return len(records_to_insert)

    def get_history(
        self,
        db: Session,
        lot_id: str,
        slot_id: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> Tuple[List[AvailabilityHistory], int]:
        """
        Query paginated historical observations with optional date range and slot filters.

        Returns:
            Tuple of (list_of_records, total_matching_count).
        """
        # Validate that the lot exists
        lot = db.query(ParkingLot).filter(ParkingLot.id == lot_id).first()
        if not lot:
            raise KeyError(f"Parking lot '{lot_id}' not found.")

        query = db.query(AvailabilityHistory).filter(AvailabilityHistory.parking_lot_id == lot_id)

        if slot_id:
            query = query.filter(AvailabilityHistory.slot_id == slot_id.strip().upper())
        if start_date:
            query = query.filter(AvailabilityHistory.recorded_at >= start_date)
        if end_date:
            query = query.filter(AvailabilityHistory.recorded_at <= end_date)

        total = query.count()
        items = (
            query.order_by(AvailabilityHistory.recorded_at.desc())
            .offset(max(0, skip))
            .limit(max(1, min(limit, 500)))
            .all()
        )
        return items, total

    def get_history_summary(
        self,
        db: Session,
        lot_id: str,
        slot_id: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> HistoricalSummaryResponse:
        """
        Calculate aggregated historical metrics (empty, occupied, uncertain, availability rate)
        across all records matching the optional filters.
        """
        # Validate lot exists
        lot = db.query(ParkingLot).filter(ParkingLot.id == lot_id).first()
        if not lot:
            raise KeyError(f"Parking lot '{lot_id}' not found.")

        query = db.query(AvailabilityHistory).filter(AvailabilityHistory.parking_lot_id == lot_id)
        if slot_id:
            query = query.filter(AvailabilityHistory.slot_id == slot_id.strip().upper())
        if start_date:
            query = query.filter(AvailabilityHistory.recorded_at >= start_date)
        if end_date:
            query = query.filter(AvailabilityHistory.recorded_at <= end_date)

        total = query.count()

        # Count by status using aggregation
        status_counts_raw = (
            query.with_entities(AvailabilityHistory.status, func.count(AvailabilityHistory.id))
            .group_by(AvailabilityHistory.status)
            .all()
        )
        counts = {status: count for status, count in status_counts_raw}

        empty_obs = counts.get("EMPTY", 0)
        occ_obs = counts.get("OCCUPIED", 0)
        unc_obs = counts.get("UNCERTAIN", 0)

        hist_avail_pct = round((empty_obs / total) * 100.0, 2) if total > 0 else 0.0

        return HistoricalSummaryResponse(
            lot_id=lot_id,
            slot_id=slot_id.strip().upper() if slot_id else None,
            total_snapshots=total,
            empty_observations=empty_obs,
            occupied_observations=occ_obs,
            uncertain_observations=unc_obs,
            historical_availability_percentage=hist_avail_pct,
            start_date=start_date,
            end_date=end_date,
        )

    def get_slots_from_db(self, db: Session, lot_id: str) -> List[ParkingSlot]:
        """Retrieve all registered slot records from the persistent database."""
        lot = db.query(ParkingLot).filter(ParkingLot.id == lot_id).first()
        if not lot:
            raise KeyError(f"Parking lot '{lot_id}' not found.")
        return (
            db.query(ParkingSlot)
            .filter(ParkingSlot.parking_lot_id == lot_id)
            .order_by(ParkingSlot.slot_id)
            .all()
        )


# Global singleton instance
history_service = HistoryService()

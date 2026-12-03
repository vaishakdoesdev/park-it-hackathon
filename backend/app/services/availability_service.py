"""
availability_service.py - Parking Availability Engine Service (Step 4).

Consumes real-time computer vision detections from VisionService and geometry from
ParkingService to calculate live parking availability, occupancy rates, and data reliability.
"""

import time
from typing import Any, Dict, List, Optional, Union

from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.db.session import SessionLocal
from backend.app.schemas.availability import (
    LotAvailabilityResponse,
    LotAvailabilitySummaryResponse,
    SlotAvailabilityDetail,
)
from backend.app.services.history_service import history_service
from backend.app.services.parking_service import ParkingService, parking_service as default_parking_service
from backend.app.services.vision_service import VisionService, vision_service as default_vision_service


class AvailabilityService:
    """
    Dedicated engine for real-time parking availability and occupancy calculations.
    """

    def __init__(
        self,
        parking_svc: Optional[ParkingService] = None,
        vision_svc: Optional[VisionService] = None,
        freshness_threshold: Optional[float] = None,
    ):
        self._parking_service = parking_svc or default_parking_service
        self._vision_service = vision_svc or default_vision_service
        self._freshness_threshold = freshness_threshold

    @property
    def freshness_threshold(self) -> float:
        """Configurable timeout (in seconds) beyond which detections are considered stale."""
        return (
            self._freshness_threshold
            if self._freshness_threshold is not None
            else settings.DETECTION_FRESHNESS_SECONDS
        )

    def calculate_availability(
        self,
        lot_id: str,
        include_slots: bool = True,
    ) -> Union[LotAvailabilityResponse, LotAvailabilitySummaryResponse]:
        """
        Calculate live availability and occupancy statistics for a specific parking lot.

        Args:
            lot_id: Target parking lot identifier (e.g. 'LOT_001').
            include_slots: Whether to return individual slot details or summary only.

        Returns:
            LotAvailabilityResponse or LotAvailabilitySummaryResponse.

        Raises:
            KeyError: If parking lot is not registered.
            FileNotFoundError: If lot configuration file is missing.
            ValueError: If lot configuration data is corrupted or invalid.
        """
        # 1. Fetch configured parking lot geometry and slots (Phase 1 & 5)
        lot = self._parking_service.get_lot(lot_id)
        configured_slots = lot.slots
        total_slots = len(configured_slots)

        # 2. Inspect camera hardware and worker health (Phase 3)
        cam_status = self._vision_service.get_camera_status()
        camera_connected = cam_status.connected
        worker_running = cam_status.worker_running
        last_frame_epoch = self._vision_service.last_frame_epoch
        cam_eval_ts = cam_status.last_frame_timestamp

        # 3. Retrieve latest detections from VisionService (Phase 1 & 2)
        detections_resp = self._vision_service.get_detections(lot_id)
        eval_timestamp = (
            detections_resp.timestamp
            or cam_eval_ts
            or getattr(self._vision_service, "last_evaluation_timestamp", None)
        )

        now = time.time()

        # 4. Data Reliability and Freshness Checks (Phase 3)
        # Check whether any detection results actually exist in memory
        has_detections = bool(
            last_frame_epoch is not None and getattr(self._vision_service, "_latest_detections", {})
        )

        # Check whether detection timestamp is within freshness threshold
        is_fresh = False
        if last_frame_epoch is not None:
            time_since_last_frame = now - last_frame_epoch
            if time_since_last_frame <= self.freshness_threshold:
                is_fresh = True

        # Reliability Rule: LIVE only when camera is connected, worker running, detections exist and are fresh
        is_live = bool(camera_connected and worker_running and has_detections and is_fresh and total_slots > 0)
        availability_status = "LIVE" if is_live else "UNKNOWN"

        # 5. Evaluate individual slot availability states (Phase 2)
        detections_map = {slot_det.slot_id: slot_det for slot_det in detections_resp.slots}
        slot_details: List[SlotAvailabilityDetail] = []

        available_count = 0
        occupied_count = 0
        uncertain_count = 0

        for slot in configured_slots:
            sid = slot.slot_id
            det = detections_map.get(sid)

            if det is not None and has_detections:
                status = det.status  # "EMPTY", "OCCUPIED", or "UNCERTAIN"
                change_score = det.change_score
                confidence = det.confidence
                last_updated = det.last_updated or eval_timestamp
            else:
                # Rule: Missing detection results must never be interpreted as EMPTY!
                status = "UNCERTAIN"
                change_score = None
                confidence = None
                last_updated = eval_timestamp

            # Status Rules:
            # - EMPTY = Available (true)
            # - OCCUPIED = Not available (false)
            # - UNCERTAIN = Availability unknown (false)
            is_available = bool(status == "EMPTY")

            if status == "EMPTY":
                available_count += 1
            elif status == "OCCUPIED":
                occupied_count += 1
            else:
                uncertain_count += 1

            if include_slots:
                slot_details.append(
                    SlotAvailabilityDetail(
                        slot_id=sid,
                        status=status,
                        available=is_available,
                        change_score=change_score,
                        confidence=confidence,
                        last_updated=last_updated,
                    )
                )

        # 6. Percentage calculations with division-by-zero safety
        if total_slots > 0:
            availability_pct = round((available_count / total_slots) * 100.0, 2)
            occupancy_pct = round((occupied_count / total_slots) * 100.0, 2)
        else:
            availability_pct = 0.0
            occupancy_pct = 0.0

        # 7. Persist historical availability records (Step 5)
        # Only recorded when data is live and observations are fresh
        if is_live and detections_resp and detections_resp.slots:
            try:
                db_session = SessionLocal()
                try:
                    history_service.record_detections(
                        db=db_session,
                        lot_id=lot_id,
                        detections=detections_resp.slots,
                    )
                finally:
                    db_session.close()
            except Exception as exc:
                logger.debug("Automatic availability history persistence skipped: %s", exc)

        # 8. Assemble response model
        raw_name = getattr(lot, "name", None)
        lot_name = raw_name if isinstance(raw_name, str) and raw_name else "Main Miniature Parking Facility"

        raw_address = getattr(lot, "address", None)
        address = raw_address if isinstance(raw_address, str) else None

        raw_lat = getattr(lot, "latitude", None)
        latitude = float(raw_lat) if isinstance(raw_lat, (int, float)) and not hasattr(raw_lat, "_mock_name") else None

        raw_lng = getattr(lot, "longitude", None)
        longitude = float(raw_lng) if isinstance(raw_lng, (int, float)) and not hasattr(raw_lng, "_mock_name") else None

        base_kwargs = {
            "lot_id": lot_id,
            "parking_lot_id": lot_id,
            "lot_name": lot_name,
            "address": address,
            "latitude": latitude,
            "longitude": longitude,
            "availability_status": availability_status,
            "total_slots": total_slots,
            "available_slots": available_count,
            "occupied_slots": occupied_count,
            "uncertain_slots": uncertain_count,
            "availability_percentage": availability_pct,
            "occupancy_percentage": occupancy_pct,
            "last_updated": eval_timestamp,
            "camera_connected": camera_connected,
            "worker_running": worker_running,
        }

        if include_slots:
            return LotAvailabilityResponse(**base_kwargs, slots=slot_details)
        return LotAvailabilitySummaryResponse(**base_kwargs)

    def get_availability_summary(self, lot_id: str) -> LotAvailabilitySummaryResponse:
        """Retrieve only summary statistics for a parking lot."""
        return self.calculate_availability(lot_id=lot_id, include_slots=False)  # type: ignore[return-value]


# Global singleton instance
availability_service = AvailabilityService()

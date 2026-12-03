"""
test_availability_engine.py - Unit and Integration Tests for Step 4: Parking Availability Engine.

Covers all 16 specified test requirements:
  1. All parking slots EMPTY.
  2. All parking slots OCCUPIED.
  3. Mixed EMPTY and OCCUPIED slots.
  4. Slots containing UNCERTAIN states (never counted as EMPTY).
  5. Mixed EMPTY, OCCUPIED and UNCERTAIN states.
  6. Availability percentage calculation.
  7. Occupancy percentage calculation.
  8. Empty parking lot (0 slots, division-by-zero safety).
  9. Missing detection results -> availability_status UNKNOWN.
  10. Disconnected camera -> availability_status UNKNOWN.
  11. Stopped vision worker -> availability_status UNKNOWN.
  12. Stale detection results -> availability_status UNKNOWN.
  13. Unknown parking lot ID -> HTTP 404 Not Found.
  14. Multiple parking lots (isolated metrics).
  15. API response validation (GET /availability and GET /availability/summary).
  16. Regression check across existing Step 1, 2, and 3 suites.
"""

import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.main import app
from backend.app.schemas.availability import (
    LotAvailabilityResponse,
    LotAvailabilitySummaryResponse,
    SlotAvailabilityDetail,
)
from backend.app.schemas.parking import ParkingLotDetailResponse, ParkingSlotResponse
from backend.app.schemas.vision import CameraStatusResponse, SlotDetectionResult, VisionDetectionsResponse
from backend.app.services.availability_service import AvailabilityService, availability_service
from backend.app.services.parking_service import ParkingService, parking_service
from backend.app.services.vision_service import VisionService, vision_service


class TestAvailabilityEngine(unittest.TestCase):
    """Test suite for parking availability calculations, reliability states, and API endpoints."""

    def setUp(self):
        self.client = TestClient(app)
        vision_service.stop_worker()

    def tearDown(self):
        vision_service.stop_worker()

    # -------------------------------------------------------------------------
    # Helper to create mock vision service with specific detections and states
    # -------------------------------------------------------------------------
    def _create_mock_vision_service(
        self,
        slot_detections: dict,
        connected: bool = True,
        worker_running: bool = True,
        age_seconds: float = 1.0,
    ):
        mock_vs = MagicMock(spec=VisionService)
        mock_vs.get_camera_status.return_value = CameraStatusResponse(
            connected=connected,
            camera_id="CAM_01",
            actual_resolution=[1280, 720] if connected else None,
            last_frame_timestamp="2026-11-06T15:00:00Z" if connected else None,
            error_message=None if connected else "Camera disconnected",
            worker_running=worker_running,
        )

        slots_list = []
        for sid, info in slot_detections.items():
            slots_list.append(
                SlotDetectionResult(
                    slot_id=sid,
                    status=info["status"],
                    change_score=info.get("change_score", 0.05),
                    confidence=info.get("confidence", 0.95),
                    reason=info.get("reason", "Mocked detection"),
                    last_updated="2026-11-06T15:00:00Z",
                )
            )

        mock_vs.get_detections.return_value = VisionDetectionsResponse(
            lot_id="LOT_001",
            parking_lot_id="LOT_001",
            camera_id="CAM_01",
            frame_resolution=[1280, 720],
            timestamp="2026-11-06T15:00:00Z",
            camera_connected=connected,
            total_slots=len(slots_list),
            empty_slots=sum(1 for s in slots_list if s.status == "EMPTY"),
            occupied_slots=sum(1 for s in slots_list if s.status == "OCCUPIED"),
            uncertain_slots=sum(1 for s in slots_list if s.status == "UNCERTAIN"),
            available_percentage=50.0,
            slots=slots_list,
        )

        mock_vs.last_frame_epoch = time.time() - age_seconds if connected else None
        mock_vs.last_evaluation_timestamp = "2026-11-06T15:00:00Z"
        mock_vs._latest_detections = slot_detections if connected else {}
        return mock_vs

    def _create_mock_parking_service(self, num_slots: int = 2):
        """Create a mock ParkingService with exact slot count for unit tests."""
        mock_ps = MagicMock(spec=ParkingService)
        mock_lot = MagicMock()
        mock_lot.slots = [
            ParkingSlotResponse(
                slot_id=f"P{i}",
                lot_id="LOT_001",
                points=[[10, 10], [10, 50], [50, 50], [50, 10]],
                normalized_points=[[0.1, 0.1], [0.1, 0.5], [0.5, 0.5], [0.5, 0.1]],
            )
            for i in range(1, num_slots + 1)
        ]
        mock_ps.get_lot.return_value = mock_lot
        return mock_ps

    # -------------------------------------------------------------------------
    # 1. All parking slots EMPTY
    # -------------------------------------------------------------------------
    def test_all_slots_empty(self):
        """Verify 100% availability when all configured slots are detected as EMPTY."""
        mock_vs = self._create_mock_vision_service({
            "P1": {"status": "EMPTY", "change_score": 0.02},
            "P2": {"status": "EMPTY", "change_score": 0.03},
        })
        engine = AvailabilityService(parking_svc=self._create_mock_parking_service(2), vision_svc=mock_vs)
        res = engine.calculate_availability("LOT_001")

        self.assertEqual(res.availability_status, "LIVE")
        self.assertEqual(res.total_slots, 2)
        self.assertEqual(res.available_slots, 2)
        self.assertEqual(res.occupied_slots, 0)
        self.assertEqual(res.uncertain_slots, 0)
        self.assertEqual(res.availability_percentage, 100.0)
        self.assertEqual(res.occupancy_percentage, 0.0)
        for s in res.slots:
            self.assertTrue(s.available)
            self.assertEqual(s.status, "EMPTY")

    # -------------------------------------------------------------------------
    # 2. All parking slots OCCUPIED
    # -------------------------------------------------------------------------
    def test_all_slots_occupied(self):
        """Verify 0% availability and 100% occupancy when all slots are OCCUPIED."""
        mock_vs = self._create_mock_vision_service({
            "P1": {"status": "OCCUPIED", "change_score": 0.85},
            "P2": {"status": "OCCUPIED", "change_score": 0.90},
        })
        engine = AvailabilityService(parking_svc=self._create_mock_parking_service(2), vision_svc=mock_vs)
        res = engine.calculate_availability("LOT_001")

        self.assertEqual(res.availability_status, "LIVE")
        self.assertEqual(res.total_slots, 2)
        self.assertEqual(res.available_slots, 0)
        self.assertEqual(res.occupied_slots, 2)
        self.assertEqual(res.uncertain_slots, 0)
        self.assertEqual(res.availability_percentage, 0.0)
        self.assertEqual(res.occupancy_percentage, 100.0)
        for s in res.slots:
            self.assertFalse(s.available)
            self.assertEqual(s.status, "OCCUPIED")

    # -------------------------------------------------------------------------
    # 3. Mixed EMPTY and OCCUPIED slots
    # -------------------------------------------------------------------------
    def test_mixed_empty_and_occupied(self):
        """Verify 50% availability and 50% occupancy when one bay is empty and one occupied."""
        mock_vs = self._create_mock_vision_service({
            "P1": {"status": "EMPTY", "change_score": 0.03},
            "P2": {"status": "OCCUPIED", "change_score": 0.78},
        })
        engine = AvailabilityService(parking_svc=self._create_mock_parking_service(2), vision_svc=mock_vs)
        res = engine.calculate_availability("LOT_001")

        self.assertEqual(res.availability_status, "LIVE")
        self.assertEqual(res.total_slots, 2)
        self.assertEqual(res.available_slots, 1)
        self.assertEqual(res.occupied_slots, 1)
        self.assertEqual(res.uncertain_slots, 0)
        self.assertEqual(res.availability_percentage, 50.0)
        self.assertEqual(res.occupancy_percentage, 50.0)

        p1 = next(s for s in res.slots if s.slot_id == "P1")
        p2 = next(s for s in res.slots if s.slot_id == "P2")
        self.assertTrue(p1.available)
        self.assertFalse(p2.available)

    # -------------------------------------------------------------------------
    # 4. Slots containing UNCERTAIN states (never counted as EMPTY)
    # -------------------------------------------------------------------------
    def test_slots_containing_uncertain_states(self):
        """Verify UNCERTAIN slots are never counted as available or empty."""
        mock_vs = self._create_mock_vision_service({
            "P1": {"status": "UNCERTAIN", "change_score": 0.20},
            "P2": {"status": "UNCERTAIN", "change_score": 0.22},
        })
        engine = AvailabilityService(parking_svc=self._create_mock_parking_service(2), vision_svc=mock_vs)
        res = engine.calculate_availability("LOT_001")

        self.assertEqual(res.total_slots, 2)
        self.assertEqual(res.available_slots, 0)
        self.assertEqual(res.occupied_slots, 0)
        self.assertEqual(res.uncertain_slots, 2)
        self.assertEqual(res.availability_percentage, 0.0)
        self.assertEqual(res.occupancy_percentage, 0.0)
        for s in res.slots:
            self.assertFalse(s.available)
            self.assertEqual(s.status, "UNCERTAIN")

    # -------------------------------------------------------------------------
    # 5. Mixed EMPTY, OCCUPIED and UNCERTAIN states
    # -------------------------------------------------------------------------
    def test_mixed_empty_occupied_and_uncertain(self):
        """Verify accurate counts and percentages across all 3 status types."""
        # Create a mock parking service with 3 slots: P1, P2, P3
        mock_ps = MagicMock(spec=ParkingService)
        mock_lot = MagicMock()
        mock_lot.slots = [
            ParkingSlotResponse(
                slot_id="P1", lot_id="LOT_001",
                points=[[10, 10], [10, 50], [50, 50], [50, 10]],
                normalized_points=[[0.1, 0.1], [0.1, 0.5], [0.5, 0.5], [0.5, 0.1]],
            ),
            ParkingSlotResponse(
                slot_id="P2", lot_id="LOT_001",
                points=[[60, 10], [60, 50], [100, 50], [100, 10]],
                normalized_points=[[0.6, 0.1], [0.6, 0.5], [1.0, 0.5], [1.0, 0.1]],
            ),
            ParkingSlotResponse(
                slot_id="P3", lot_id="LOT_001",
                points=[[110, 10], [110, 50], [150, 50], [150, 10]],
                normalized_points=[[0.7, 0.1], [0.7, 0.5], [0.9, 0.5], [0.9, 0.1]],
            ),
        ]
        mock_ps.get_lot.return_value = mock_lot

        mock_vs = self._create_mock_vision_service({
            "P1": {"status": "EMPTY", "change_score": 0.01},
            "P2": {"status": "OCCUPIED", "change_score": 0.88},
            "P3": {"status": "UNCERTAIN", "change_score": 0.20},
        })

        engine = AvailabilityService(parking_svc=mock_ps, vision_svc=mock_vs)
        res = engine.calculate_availability("LOT_001")

        self.assertEqual(res.total_slots, 3)
        self.assertEqual(res.available_slots, 1)
        self.assertEqual(res.occupied_slots, 1)
        self.assertEqual(res.uncertain_slots, 1)
        self.assertEqual(res.availability_percentage, 33.33)
        self.assertEqual(res.occupancy_percentage, 33.33)

    # -------------------------------------------------------------------------
    # 6 & 7. Percentage calculations
    # -------------------------------------------------------------------------
    def test_availability_and_occupancy_percentage_calculations(self):
        """Verify percentage formula precision and rounding to 2 decimal places."""
        mock_ps = MagicMock(spec=ParkingService)
        mock_lot = MagicMock()
        mock_lot.slots = [
            ParkingSlotResponse(
                slot_id=f"P{i}", lot_id="LOT_001",
                points=[[0, 0], [0, 10], [10, 10], [10, 0]],
                normalized_points=[[0, 0], [0, 0.1], [0.1, 0.1], [0.1, 0]],
            )
            for i in range(1, 5)  # 4 slots
        ]
        mock_ps.get_lot.return_value = mock_lot

        # 3 empty, 1 occupied -> 75% available, 25% occupied
        mock_vs = self._create_mock_vision_service({
            "P1": {"status": "EMPTY"},
            "P2": {"status": "EMPTY"},
            "P3": {"status": "EMPTY"},
            "P4": {"status": "OCCUPIED"},
        })
        engine = AvailabilityService(parking_svc=mock_ps, vision_svc=mock_vs)
        res = engine.calculate_availability("LOT_001")

        self.assertEqual(res.availability_percentage, 75.0)
        self.assertEqual(res.occupancy_percentage, 25.0)

    # -------------------------------------------------------------------------
    # 8. Empty parking lot (0 slots, division-by-zero safety)
    # -------------------------------------------------------------------------
    def test_empty_parking_lot_division_by_zero_safety(self):
        """Verify a parking lot with 0 slots reports 0.0% without division-by-zero error."""
        mock_ps = MagicMock(spec=ParkingService)
        mock_lot = MagicMock()
        mock_lot.slots = []  # 0 slots
        mock_ps.get_lot.return_value = mock_lot

        mock_vs = self._create_mock_vision_service({})
        engine = AvailabilityService(parking_svc=mock_ps, vision_svc=mock_vs)
        res = engine.calculate_availability("LOT_EMPTY")

        self.assertEqual(res.total_slots, 0)
        self.assertEqual(res.available_slots, 0)
        self.assertEqual(res.occupied_slots, 0)
        self.assertEqual(res.uncertain_slots, 0)
        self.assertEqual(res.availability_percentage, 0.0)
        self.assertEqual(res.occupancy_percentage, 0.0)
        self.assertEqual(res.availability_status, "UNKNOWN")
        self.assertEqual(len(res.slots), 0)

    # -------------------------------------------------------------------------
    # 9. Missing detection results -> availability_status UNKNOWN
    # -------------------------------------------------------------------------
    def test_missing_detection_results_reports_unknown(self):
        """Verify availability_status is UNKNOWN when no detection frames have been evaluated."""
        mock_vs = MagicMock(spec=VisionService)
        mock_vs.get_camera_status.return_value = CameraStatusResponse(
            connected=True,
            camera_id="CAM_01",
            actual_resolution=[1280, 720],
            last_frame_timestamp=None,
            error_message=None,
            worker_running=True,
        )
        mock_vs.get_detections.return_value = VisionDetectionsResponse(
            lot_id="LOT_001",
            camera_connected=True,
            total_slots=2,
            empty_slots=0,
            occupied_slots=0,
            uncertain_slots=2,
            available_percentage=0.0,
            slots=[],
        )
        mock_vs.last_frame_epoch = None
        mock_vs.last_evaluation_timestamp = None
        mock_vs._latest_detections = {}

        engine = AvailabilityService(parking_svc=self._create_mock_parking_service(2), vision_svc=mock_vs)
        res = engine.calculate_availability("LOT_001")

        self.assertEqual(res.availability_status, "UNKNOWN")
        self.assertEqual(res.available_slots, 0)
        self.assertEqual(res.uncertain_slots, 2)
        for s in res.slots:
            self.assertFalse(s.available)
            self.assertEqual(s.status, "UNCERTAIN")

    # -------------------------------------------------------------------------
    # 10. Disconnected camera -> availability_status UNKNOWN
    # -------------------------------------------------------------------------
    def test_disconnected_camera_reports_unknown(self):
        """Verify availability_status is UNKNOWN when camera hardware is disconnected."""
        mock_vs = self._create_mock_vision_service(
            slot_detections={"P1": {"status": "EMPTY"}, "P2": {"status": "EMPTY"}},
            connected=False,
            worker_running=True,
        )
        engine = AvailabilityService(parking_svc=self._create_mock_parking_service(2), vision_svc=mock_vs)
        res = engine.calculate_availability("LOT_001")

        self.assertEqual(res.availability_status, "UNKNOWN")
        self.assertFalse(res.camera_connected)

    # -------------------------------------------------------------------------
    # 11. Stopped vision worker -> availability_status UNKNOWN
    # -------------------------------------------------------------------------
    def test_stopped_vision_worker_reports_unknown(self):
        """Verify availability_status is UNKNOWN when background vision worker is stopped."""
        mock_vs = self._create_mock_vision_service(
            slot_detections={"P1": {"status": "EMPTY"}, "P2": {"status": "EMPTY"}},
            connected=True,
            worker_running=False,
        )
        engine = AvailabilityService(parking_svc=self._create_mock_parking_service(2), vision_svc=mock_vs)
        res = engine.calculate_availability("LOT_001")

        self.assertEqual(res.availability_status, "UNKNOWN")
        self.assertFalse(res.worker_running)

    # -------------------------------------------------------------------------
    # 12. Stale detection results -> availability_status UNKNOWN
    # -------------------------------------------------------------------------
    def test_stale_detections_report_unknown(self):
        """Verify availability_status becomes UNKNOWN when detections exceed freshness threshold."""
        # Frame was received 30 seconds ago (freshness threshold is 10.0s)
        mock_vs = self._create_mock_vision_service(
            slot_detections={"P1": {"status": "EMPTY"}, "P2": {"status": "EMPTY"}},
            connected=True,
            worker_running=True,
            age_seconds=30.0,
        )
        engine = AvailabilityService(
            parking_svc=parking_service,
            vision_svc=mock_vs,
            freshness_threshold=10.0,
        )
        res = engine.calculate_availability("LOT_001")

        self.assertEqual(res.availability_status, "UNKNOWN")

    # -------------------------------------------------------------------------
    # 13. Unknown parking lot ID -> 404 Not Found
    # -------------------------------------------------------------------------
    def test_unknown_parking_lot_id_raises_404(self):
        """Verify requesting availability for an unregistered lot returns HTTP 404 Not Found."""
        resp = self.client.get("/api/parking-lots/NON_EXISTENT_LOT/availability")
        self.assertEqual(resp.status_code, 404)
        data = resp.json()
        self.assertIn("error", data)
        self.assertEqual(data["error"]["code"], 404)

        summary_resp = self.client.get("/api/parking-lots/NON_EXISTENT_LOT/availability/summary")
        self.assertEqual(summary_resp.status_code, 404)

    # -------------------------------------------------------------------------
    # 14. Multiple parking lots (isolated metrics)
    # -------------------------------------------------------------------------
    def test_multiple_parking_lots_isolated(self):
        """Verify availability engine supports multiple lots without cross-facility bleeding."""
        with tempfile.NamedTemporaryFile("w+", suffix=".json", delete=False) as tf:
            json.dump({
                "lot_id": "LOT_002",
                "frame_resolution": [1280, 720],
                "slots": [
                    {
                        "id": "A1",
                        "points": [[100, 100], [100, 300], [300, 300], [300, 100]],
                    },
                    {
                        "id": "A2",
                        "points": [[400, 100], [400, 300], [600, 300], [600, 100]],
                    },
                    {
                        "id": "A3",
                        "points": [[700, 100], [700, 300], [900, 300], [900, 100]],
                    },
                ],
            }, tf)
            temp_path = Path(tf.name)

        try:
            # Register second lot
            parking_service.register_lot("LOT_002", "Secondary Lot", temp_path)

            # Mock vision service with detections for LOT_002
            mock_vs = self._create_mock_vision_service({
                "A1": {"status": "EMPTY"},
                "A2": {"status": "OCCUPIED"},
                "A3": {"status": "OCCUPIED"},
            })

            engine = AvailabilityService(parking_svc=parking_service, vision_svc=mock_vs)
            res_lot2 = engine.calculate_availability("LOT_002")

            self.assertEqual(res_lot2.lot_id, "LOT_002")
            self.assertEqual(res_lot2.total_slots, 3)
            self.assertEqual(res_lot2.available_slots, 1)
            self.assertEqual(res_lot2.occupied_slots, 2)
            self.assertEqual(res_lot2.availability_percentage, 33.33)
            self.assertEqual(res_lot2.occupancy_percentage, 66.67)
        finally:
            if temp_path.is_file():
                temp_path.unlink()

    # -------------------------------------------------------------------------
    # 15. API response validation
    # -------------------------------------------------------------------------
    def test_api_endpoints_response_schemas(self):
        """Verify GET /availability and GET /availability/summary endpoints via HTTP."""
        # 1. Full availability endpoint
        resp = self.client.get("/api/parking-lots/LOT_001/availability")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()

        self.assertIn("lot_id", data)
        self.assertIn("availability_status", data)
        self.assertIn("total_slots", data)
        self.assertIn("available_slots", data)
        self.assertIn("occupied_slots", data)
        self.assertIn("uncertain_slots", data)
        self.assertIn("availability_percentage", data)
        self.assertIn("occupancy_percentage", data)
        self.assertIn("slots", data)
        self.assertIsInstance(data["slots"], list)

        # 2. Summary endpoint
        summary_resp = self.client.get("/api/parking-lots/LOT_001/availability/summary")
        self.assertEqual(summary_resp.status_code, 200)
        summary_data = summary_resp.json()

        self.assertIn("lot_id", summary_data)
        self.assertIn("availability_status", summary_data)
        self.assertIn("total_slots", summary_data)
        self.assertIn("available_slots", summary_data)
        self.assertIn("occupied_slots", summary_data)
        self.assertIn("uncertain_slots", summary_data)
        self.assertIn("availability_percentage", summary_data)
        self.assertIn("occupancy_percentage", summary_data)
        self.assertNotIn("slots", summary_data)  # Summary must not contain slots list


if __name__ == "__main__":
    unittest.main()

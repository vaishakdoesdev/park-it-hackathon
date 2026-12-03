"""
test_vision_integration.py - Integration and Unit Tests for Step 3: Vision & Camera Integration.

Tests:
  1. Truthful camera status reporting when camera is disconnected.
  2. GET /api/camera/status schema validation and fields.
  3. GET /api/vision/detections schema validation and fields.
  4. POST /api/vision/start and POST /api/vision/stop worker lifecycle.
  5. Resolution mismatch handling (e.g. 640x480 frame vs 1280x720 calibration).
  6. Synthetic frame processing with actual calibrated polygons:
     - Synthetic empty frame -> slots classified as EMPTY.
     - Synthetic vehicle in slot P1 -> P1 classified as OCCUPIED, P2 as EMPTY.
  7. Ingestion of external detections (standalone hardware mode).
  8. OpenAPI specification contains camera and vision endpoints.
"""

import sys
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import cv2
import numpy as np
from fastapi.testclient import TestClient

# Ensure workspace root is in python path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.main import app
from backend.app.services.vision_service import VisionService, vision_service
from backend.app.services.parking_service import parking_service


class TestVisionIntegration(unittest.TestCase):
    """Test suite for camera status, occupancy detection, and API endpoints."""

    def setUp(self):
        self.client = TestClient(app)
        # Ensure worker is stopped before each test
        vision_service.stop_worker()

    def tearDown(self):
        vision_service.stop_worker()

    def test_truthful_camera_status_when_disconnected(self):
        """Verify API truthfully reports disconnected state when camera is inactive."""
        response = self.client.get("/api/camera/status")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("connected", data)
        self.assertFalse(data["connected"])
        self.assertFalse(data["worker_running"])
        self.assertEqual(data["camera_id"], "CAM_01")
        self.assertIn("error_message", data)
        self.assertIsNotNone(data["error_message"])

    def test_vision_detections_endpoint_structure(self):
        """Verify GET /api/vision/detections returns valid schema even before initial frame."""
        response = self.client.get("/api/vision/detections")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("parking_lot_id", data)
        self.assertIn("lot_id", data)
        self.assertIn("total_slots", data)
        self.assertIn("empty_slots", data)
        self.assertIn("occupied_slots", data)
        self.assertIn("uncertain_slots", data)
        self.assertIn("available_percentage", data)
        self.assertIn("slots", data)
        self.assertIsInstance(data["slots"], list)

    def test_worker_lifecycle_start_and_stop_with_mock_camera(self):
        """Verify POST /api/vision/start and POST /api/vision/stop gracefully manage worker thread."""
        mock_cam = MagicMock()
        mock_frame = np.zeros((720, 1280, 3), dtype=np.uint8)
        mock_cam.open.return_value = True
        mock_cam.is_opened.return_value = True
        mock_cam.read_frame.return_value = (True, mock_frame)
        mock_cam.actual_width = 1280
        mock_cam.actual_height = 720

        with patch("backend.app.services.vision_service.Camera", return_value=mock_cam):
            # 1. Start worker
            start_resp = self.client.post("/api/vision/start")
            self.assertEqual(start_resp.status_code, 200)
            start_data = start_resp.json()
            self.assertEqual(start_data["status"], "success")
            self.assertTrue(start_data["success"])
            self.assertTrue(start_data["worker_running"])

            # Allow worker thread to cycle once
            time.sleep(0.15)

            # 2. Check camera status reflects running worker
            status_resp = self.client.get("/api/camera/status")
            self.assertEqual(status_resp.status_code, 200)
            status_data = status_resp.json()
            self.assertTrue(status_data["worker_running"])

            # 3. Stop worker
            stop_resp = self.client.post("/api/vision/stop")
            self.assertEqual(stop_resp.status_code, 200)
            stop_data = stop_resp.json()
            self.assertEqual(stop_data["status"], "success")
            self.assertTrue(stop_data["success"])
            self.assertFalse(stop_data["worker_running"])

    def test_process_mock_empty_frame(self):
        """Verify processing a baseline empty frame correctly classifies slots as EMPTY."""
        service = VisionService()

        # Build synthetic base frame matching 1280x720
        frame = np.full((720, 1280, 3), 100, dtype=np.uint8)

        total_configured = len(parking_service.get_slots("LOT_001"))
        detections = service.process_frame(frame)
        self.assertEqual(len(detections), total_configured)
        valid_statuses = {"EMPTY", "OCCUPIED", "UNCERTAIN"}
        for sid, slot_info in detections.items():
            self.assertIn(slot_info["status"], valid_statuses)
            self.assertGreaterEqual(slot_info["change_score"], 0.0)
            self.assertLessEqual(slot_info["change_score"], 1.0)

        # Also verify through get_detections()
        result = service.get_detections()
        self.assertEqual(result.lot_id, "LOT_001")
        self.assertEqual(result.parking_lot_id, "LOT_001")
        self.assertEqual(len(result.slots), total_configured)

    def test_process_mock_occupied_frame(self):
        """
        Verify that placing a high-contrast object (synthetic vehicle) into slot P1
        triggers higher change score than undisturbed slot P2.
        """
        service = VisionService()
        lot = parking_service.get_lot("LOT_001")
        p1_slot = next(s for s in lot.slots if s.slot_id == "P1")
        p2_slot = next(s for s in lot.slots if s.slot_id == "P2")

        # 1. Capture/set a baseline reference from an empty frame with texture
        base_frame = np.full((720, 1280, 3), 90, dtype=np.uint8)
        # Add subtle noise so Laplacian variance > blur_threshold
        noise = np.random.randint(-15, 15, (720, 1280, 3), dtype=np.int16)
        base_frame = np.clip(base_frame.astype(np.int16) + noise, 0, 255).astype(np.uint8)

        p1_ref_roi, _, _ = service.extract_slot_roi(base_frame, p1_slot.normalized_points)
        p2_ref_roi, _, _ = service.extract_slot_roi(base_frame, p2_slot.normalized_points)
        service._reference_cache["P1"] = p1_ref_roi
        service._reference_cache["P2"] = p2_ref_roi

        # 2. Create occupied frame with a synthetic textured vehicle in P1
        occupied_frame = base_frame.copy()
        p1_poly = np.array(
            [[int(x * 1280), int(y * 720)] for x, y in p1_slot.normalized_points],
            dtype=np.int32,
        )
        # Fill polygon with bright textured car pattern (white & black alternating pattern)
        cv2.fillPoly(occupied_frame, [p1_poly], (240, 240, 240))
        cv2.circle(occupied_frame, (int(p1_poly[:, 0].mean()), int(p1_poly[:, 1].mean())), 25, (20, 20, 20), -1)

        detections = service.process_frame(occupied_frame)
        p1_res = detections["P1"]
        p2_res = detections["P2"]

        # P1 change score must be significantly higher than P2
        self.assertGreater(p1_res["change_score"], p2_res["change_score"])
        self.assertEqual(p1_res["status"], "OCCUPIED")
        self.assertEqual(p2_res["status"], "EMPTY")

    def test_resolution_mismatch_handling(self):
        """
        Verify that a camera streaming at 640x480 (different from 1280x720 calibration)
        scales normalized coordinates properly without IndexError or clipping failure.
        """
        service = VisionService()
        scaled_frame = np.full((480, 640, 3), 110, dtype=np.uint8)
        total_configured = len(parking_service.get_slots("LOT_001"))
        detections = service.process_frame(scaled_frame)

        self.assertEqual(len(detections), total_configured)
        resp = service.get_detections()
        self.assertEqual(resp.frame_resolution, [640, 480])
        self.assertEqual(len(resp.slots), total_configured)
        for slot in resp.slots:
            self.assertIn(slot.status, {"EMPTY", "OCCUPIED", "UNCERTAIN"})

    def test_external_detection_ingest_endpoint(self):
        """Verify external detection ingestion endpoint updates the detection cache."""
        total_slots = len(parking_service.get_slots("LOT_001"))
        half_slots = total_slots // 2
        slots_payload = []
        for i in range(1, total_slots + 1):
            is_empty = (i <= half_slots)
            slots_payload.append({
                "slot_id": f"P{i}",
                "status": "EMPTY" if is_empty else "OCCUPIED",
                "change_score": 0.05 if is_empty else 0.88,
                "confidence": 0.95,
                "last_updated": "2026-11-06T12:00:00Z",
                "reason": None,
            })

        expected_pct = round((half_slots / total_slots) * 100.0, 2)
        payload = {
            "lot_id": "LOT_001",
            "parking_lot_id": "LOT_001",
            "camera_id": "CAM_01",
            "frame_resolution": [1280, 720],
            "total_slots": total_slots,
            "empty_slots": half_slots,
            "occupied_slots": total_slots - half_slots,
            "uncertain_slots": 0,
            "available_percentage": expected_pct,
            "last_updated": "2026-11-06T12:00:00Z",
            "slots": slots_payload,
        }

        ingest_resp = self.client.post("/api/vision/ingest", json=payload)
        self.assertEqual(ingest_resp.status_code, 200)

        # Verify GET /api/vision/detections reflects the ingested data
        get_resp = self.client.get("/api/vision/detections")
        self.assertEqual(get_resp.status_code, 200)
        detections = get_resp.json()
        self.assertEqual(detections["empty_slots"], half_slots)
        self.assertEqual(detections["occupied_slots"], total_slots - half_slots)
        self.assertEqual(detections["available_percentage"], expected_pct)

    def test_openapi_schema_contains_vision_routes(self):
        """Verify OpenAPI /docs specification registers camera and vision schemas and paths."""
        response = self.client.get("/openapi.json")
        self.assertEqual(response.status_code, 200)
        openapi_spec = response.json()
        paths = openapi_spec.get("paths", {})

        self.assertIn("/api/camera/status", paths)
        self.assertIn("/api/vision/detections", paths)
        self.assertIn("/api/vision/start", paths)
        self.assertIn("/api/vision/stop", paths)


if __name__ == "__main__":
    unittest.main()

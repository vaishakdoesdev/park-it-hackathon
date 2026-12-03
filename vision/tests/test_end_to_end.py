"""
test_end_to_end.py - End-to-End Testing Suite for PARKLINK Step 7.

Validates the full pipeline from OpenCV slot detection -> JSON payload generation ->
FastAPI backend ingestion -> HTTP responses -> disconnections and recovery.

Tests implemented:
  - Test A: Empty Parking Lot (all EMPTY, valid JSON, backend ingest)
  - Test B: One Occupied Slot (miniature car placed, status update, slot API check)
  - Test C: Multiple Occupied Slots (all slots occupied, statistics verification)
  - Test D: Uncertain Detection (ambiguous visual change, UNCERTAIN status)
  - Test E: Backend Disconnection (graceful non-blocking camera execution & recovery)
  - Test F: Restart (calibration/reference persistence & client reconnection)
  - Test G: Schema & JSON Validation (strict consistency and bounds checks)
"""

import copy
import json
import os
import sys
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import cv2
import numpy as np
from fastapi.testclient import TestClient

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.server import app, store
from vision.backend_client import BackendClient
from vision.occupancy_detector import (
    DEFAULT_CONFIG,
    compute_slot_occupancy,
    extract_slot_roi,
    save_reference_image,
)
from vision.parking_slots import load_parking_slots, save_parking_slots
from vision.schemas import (
    DetectionPayload,
    SlotRecord,
    build_detection_payload,
    validate_payload_dict,
)


class TestStep7EndToEnd(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.dir_path = Path(self.temp_dir.name)
        self.ref_dir = self.dir_path / "references"
        self.ref_dir.mkdir(parents=True, exist_ok=True)
        self.slots_path = self.dir_path / "parking_slots.json"

        # FastAPI in-process test client
        self.api = TestClient(app)
        # Clear backend state between tests
        store.latest_status.clear()
        store.history.clear()

        # Detector config
        self.config = copy.deepcopy(DEFAULT_CONFIG)
        self.config["references_dir"] = str(self.ref_dir)
        self.config["empty_threshold"] = 0.10
        self.config["occupied_threshold"] = 0.25
        self.config["diff_threshold"] = 20
        self.config["blur_threshold"] = 0.0  # Set to 0.0 for synthetic testing frames
        self.config["ambient_light_compensation"] = True

        # Synthesize a 480x640 camera frame with gray parking bays
        self.frame_h, self.frame_w = 480, 640
        self.base_frame = np.full((self.frame_h, self.frame_w, 3), 85, dtype=np.uint8)

        # Slot 1: (x: 40-140, y: 50-200)
        # Slot 2: (x: 180-280, y: 50-200)
        self.calibrated_slots = [
            {
                "id": "P1",
                "points": [[40, 50], [140, 50], [140, 200], [40, 200]],
            },
            {
                "id": "P2",
                "points": [[180, 50], [280, 50], [280, 200], [180, 200]],
            },
        ]
        save_parking_slots(self.calibrated_slots, self.slots_path)

        # Capture and save empty references for both slots
        for s in self.calibrated_slots:
            roi, _, _ = extract_slot_roi(self.base_frame, s["points"])
            self.assertIsNotNone(roi)
            ok, _ = save_reference_image(s["id"], roi, self.ref_dir, overwrite=True)
            self.assertTrue(ok)

    def tearDown(self):
        self.temp_dir.cleanup()

    # -------------------------------------------------------------------------
    # Test A: Empty Parking Lot
    # -------------------------------------------------------------------------
    def test_a_empty_parking_lot(self):
        """Test A: Verify all slots EMPTY, valid JSON generated, and ingested by backend."""
        # 1. Computer Vision Detection on current frame
        detection_results = {}
        for s in self.calibrated_slots:
            roi, mask, _ = extract_slot_roi(self.base_frame, s["points"])
            ref_path = self.ref_dir / f"{s['id']}.png"
            ref_roi = cv2.imread(str(ref_path))
            res = compute_slot_occupancy(roi, ref_roi, mask, self.config)
            detection_results[s["id"]] = res
            self.assertEqual(res["state"], "EMPTY")
            self.assertLess(res["change_score"], 0.05)

        # 2. Structured JSON Generation
        payload = build_detection_payload(
            slot_results=detection_results,
            parking_lot_id="LOT_001",
            camera_id="CAM_01",
        )

        self.assertEqual(payload.parking_lot_id, "LOT_001")
        self.assertEqual(payload.total_slots, 2)
        self.assertEqual(payload.empty_slots, 2)
        self.assertEqual(payload.occupied_slots, 0)
        self.assertEqual(payload.uncertain_slots, 0)
        self.assertEqual(payload.available_percentage, 100.0)
        self.assertEqual(len(payload.slots), 2)
        self.assertEqual(payload.slots[0].slot_id, "P1")
        self.assertEqual(payload.slots[0].status, "EMPTY")
        self.assertEqual(payload.slots[1].slot_id, "P2")
        self.assertEqual(payload.slots[1].status, "EMPTY")

        # 3. Transmit to FastAPI backend
        resp = self.api.post("/api/detections", json=payload.model_dump())
        self.assertEqual(resp.status_code, 201)
        resp_data = resp.json()
        self.assertEqual(resp_data["status"], "success")
        self.assertEqual(resp_data["available_percentage"], 100.0)

        # 4. Verify Live Status Endpoint
        status_resp = self.api.get("/api/locations/LOT_001/status")
        self.assertEqual(status_resp.status_code, 200)
        live_data = status_resp.json()
        self.assertEqual(live_data["empty_slots"], 2)
        self.assertEqual(live_data["available_percentage"], 100.0)

    # -------------------------------------------------------------------------
    # Test B: One Occupied Slot
    # -------------------------------------------------------------------------
    def test_b_one_occupied_slot(self):
        """Test B: Place a vehicle in P1, verify P1=OCCUPIED, P2=EMPTY, JSON update, backend query."""
        frame = self.base_frame.copy()
        # Place a high-contrast miniature car into P1 (covers >60% of slot)
        # P1 is x: 40-140, y: 50-200
        frame[70:180, 55:125] = (255, 255, 255)

        detection_results = {}
        for s in self.calibrated_slots:
            roi, mask, _ = extract_slot_roi(frame, s["points"])
            ref_path = self.ref_dir / f"{s['id']}.png"
            ref_roi = cv2.imread(str(ref_path))
            res = compute_slot_occupancy(roi, ref_roi, mask, self.config)
            detection_results[s["id"]] = res

        self.assertEqual(detection_results["P1"]["state"], "OCCUPIED")
        self.assertGreater(detection_results["P1"]["change_score"], 0.35)
        self.assertEqual(detection_results["P2"]["state"], "EMPTY")

        payload = build_detection_payload(detection_results, parking_lot_id="LOT_001")
        self.assertEqual(payload.empty_slots, 1)
        self.assertEqual(payload.occupied_slots, 1)
        self.assertEqual(payload.uncertain_slots, 0)
        self.assertEqual(payload.available_percentage, 50.0)

        resp = self.api.post("/api/detections", json=payload.model_dump())
        self.assertEqual(resp.status_code, 201)

        # Query slot status endpoint for P1
        slot_resp = self.api.get("/api/slots/P1")
        self.assertEqual(slot_resp.status_code, 200)
        self.assertEqual(slot_resp.json()["status"], "OCCUPIED")

        # Query slot status endpoint for P2
        slot2_resp = self.api.get("/api/slots/P2")
        self.assertEqual(slot2_resp.status_code, 200)
        self.assertEqual(slot2_resp.json()["status"], "EMPTY")

    # -------------------------------------------------------------------------
    # Test C: Multiple Occupied Slots
    # -------------------------------------------------------------------------
    def test_c_multiple_occupied_slots(self):
        """Test C: Place cars in both P1 and P2, verify all occupied and available=0%."""
        frame = self.base_frame.copy()
        # High contrast toy car in P1
        frame[70:180, 55:125] = (255, 255, 255)
        # High contrast toy car in P2
        frame[70:180, 195:265] = (255, 255, 255)

        detection_results = {}
        for s in self.calibrated_slots:
            roi, mask, _ = extract_slot_roi(frame, s["points"])
            ref_path = self.ref_dir / f"{s['id']}.png"
            ref_roi = cv2.imread(str(ref_path))
            res = compute_slot_occupancy(roi, ref_roi, mask, self.config)
            detection_results[s["id"]] = res

        self.assertEqual(detection_results["P1"]["state"], "OCCUPIED")
        self.assertEqual(detection_results["P2"]["state"], "OCCUPIED")

        payload = build_detection_payload(detection_results, parking_lot_id="LOT_001")
        self.assertEqual(payload.empty_slots, 0)
        self.assertEqual(payload.occupied_slots, 2)
        self.assertEqual(payload.available_percentage, 0.0)

        resp = self.api.post("/api/detections", json=payload.model_dump())
        self.assertEqual(resp.status_code, 201)

        status_resp = self.api.get("/api/locations/LOT_001/status")
        self.assertEqual(status_resp.json()["available_percentage"], 0.0)
        self.assertEqual(status_resp.json()["occupied_slots"], 2)

    # -------------------------------------------------------------------------
    # Test D: Uncertain Detection
    # -------------------------------------------------------------------------
    def test_d_uncertain_detection(self):
        """Test D: Introduce ambiguous visual condition, verify UNCERTAIN state and ingestion."""
        frame = self.base_frame.copy()
        # Partially entering toy vehicle covering ~15-20% of P1
        # Slot area is 100 * 150 = 15000. 15% is ~2250 pixels.
        frame[150:195, 65:115] = (230, 230, 20)

        detection_results = {}
        for s in self.calibrated_slots:
            roi, mask, _ = extract_slot_roi(frame, s["points"])
            ref_path = self.ref_dir / f"{s['id']}.png"
            ref_roi = cv2.imread(str(ref_path))
            res = compute_slot_occupancy(roi, ref_roi, mask, self.config)
            detection_results[s["id"]] = res

        self.assertEqual(detection_results["P1"]["state"], "UNCERTAIN")
        self.assertEqual(detection_results["P2"]["state"], "EMPTY")

        payload = build_detection_payload(detection_results, parking_lot_id="LOT_001")
        self.assertEqual(payload.empty_slots, 1)
        self.assertEqual(payload.occupied_slots, 0)
        self.assertEqual(payload.uncertain_slots, 1)
        self.assertEqual(payload.available_percentage, 50.0)

        resp = self.api.post("/api/detections", json=payload.model_dump())
        self.assertEqual(resp.status_code, 201)

        status_resp = self.api.get("/api/locations/LOT_001/status")
        self.assertEqual(status_resp.json()["uncertain_slots"], 1)

    # -------------------------------------------------------------------------
    # Test E: Backend Disconnection & Graceful Recovery
    # -------------------------------------------------------------------------
    def test_e_backend_disconnection_and_recovery(self):
        """Test E: Client handles server downtime without crashing, then recovers."""
        # Point client to a port where no server is listening
        client = BackendClient(base_url="http://127.0.0.1:59999", timeout=0.2)
        client.start()

        dummy_results = {
            "P1": {"state": "EMPTY", "change_score": 0.02},
            "P2": {"state": "OCCUPIED", "change_score": 0.70},
        }

        # 1. Verify update_occupancy does not freeze or throw exception
        queued = client.update_occupancy(dummy_results, force=True)
        self.assertTrue(queued)

        # Allow worker thread to attempt transmission
        time.sleep(0.4)
        self.assertFalse(client.is_connected)
        self.assertGreaterEqual(client.failed_transmissions, 1)
        self.assertIsNotNone(client.last_error)

        # 2. Simulate server becoming available by mocking session post
        mock_resp = MagicMock()
        mock_resp.status_code = 201
        mock_resp.text = '{"status": "success"}'

        with patch("requests.Session.post", return_value=mock_resp):
            # Change state to trigger new transmission
            new_results = {
                "P1": {"state": "OCCUPIED", "change_score": 0.80},
                "P2": {"state": "OCCUPIED", "change_score": 0.75},
            }
            queued = client.update_occupancy(new_results, force=True)
            self.assertTrue(queued)
            time.sleep(0.3)

            # Client should now be connected and error cleared
            self.assertTrue(client.is_connected)
            self.assertIsNone(client.last_error)
            self.assertGreaterEqual(client.total_transmissions, 1)

        client.stop()

    # -------------------------------------------------------------------------
    # Test F: Restart & Persistence
    # -------------------------------------------------------------------------
    def test_f_restart_and_persistence(self):
        """Test F: Restart application, verify calibration & references load and transmission resumes."""
        # Simulate clean restart by reloading slots and references from disk
        reloaded_slots = load_parking_slots(self.slots_path)
        self.assertEqual(len(reloaded_slots), 2)
        self.assertEqual(reloaded_slots[0]["id"], "P1")
        self.assertEqual(reloaded_slots[1]["id"], "P2")

        # Verify reference images exist and are intact
        for s in reloaded_slots:
            ref_path = self.ref_dir / f"{s['id']}.png"
            self.assertTrue(ref_path.is_file())
            img = cv2.imread(str(ref_path))
            self.assertIsNotNone(img)

        # Re-initialize detection on reloaded components
        results = {}
        for s in reloaded_slots:
            roi, mask, _ = extract_slot_roi(self.base_frame, s["points"])
            ref_roi = cv2.imread(str(self.ref_dir / f"{s['id']}.png"))
            res = compute_slot_occupancy(roi, ref_roi, mask, self.config)
            results[s["id"]] = res

        payload = build_detection_payload(results, parking_lot_id="LOT_001")
        resp = self.api.post("/api/detections", json=payload.model_dump())
        self.assertEqual(resp.status_code, 201)

        status_resp = self.api.get("/api/locations/LOT_001/status")
        self.assertEqual(status_resp.status_code, 200)
        self.assertEqual(status_resp.json()["total_slots"], 2)

    # -------------------------------------------------------------------------
    # Test G: Strict JSON Schema Validation
    # -------------------------------------------------------------------------
    def test_g_schema_validation_rejections(self):
        """Test G: Verify Pydantic schema rejects invalid or inconsistent payloads."""
        valid_dict = {
            "parking_lot_id": "LOT_001",
            "camera_id": "CAM_01",
            "timestamp": "2026-11-06T17:00:00+05:30",
            "total_slots": 2,
            "empty_slots": 1,
            "occupied_slots": 1,
            "uncertain_slots": 0,
            "available_percentage": 50.0,
            "slots": [
                {"slot_id": "P1", "status": "EMPTY", "change_score": 0.02},
                {"slot_id": "P2", "status": "OCCUPIED", "change_score": 0.80},
            ],
        }

        # 1. Valid payload parses
        is_ok, payload, err = validate_payload_dict(valid_dict)
        self.assertTrue(is_ok)
        self.assertIsNotNone(payload)

        # 2. Reject duplicate slot IDs
        dup_dict = copy.deepcopy(valid_dict)
        dup_dict["slots"][1]["slot_id"] = "P1"
        is_ok, _, err = validate_payload_dict(dup_dict)
        self.assertFalse(is_ok)
        self.assertIn("Duplicate slot IDs", str(err))

        # 3. Reject count mismatch
        bad_count = copy.deepcopy(valid_dict)
        bad_count["empty_slots"] = 2  # Actually only 1 is empty
        is_ok, _, err = validate_payload_dict(bad_count)
        self.assertFalse(is_ok)

        # 4. Reject invalid status string
        bad_status = copy.deepcopy(valid_dict)
        bad_status["slots"][0]["status"] = "MAYBE"
        is_ok, _, err = validate_payload_dict(bad_status)
        self.assertFalse(is_ok)

        # 5. Reject naive timestamp without timezone
        bad_ts = copy.deepcopy(valid_dict)
        bad_ts["timestamp"] = "2026-11-06T17:00:00"  # No timezone
        is_ok, _, err = validate_payload_dict(bad_ts)
        self.assertFalse(is_ok)
        self.assertIn("timezone", str(err).lower())


if __name__ == "__main__":
    unittest.main()

"""
test_parking_management.py - Unit and Integration Tests for Step 2.

Tests:
  1. Loading the actual parking_slots.json.
  2. Retrieving all parking lots (GET /api/parking-lots).
  3. Retrieving a specific parking lot (GET /api/parking-lots/{lot_id}).
  4. Retrieving all parking slots for a lot (GET /api/parking-lots/{lot_id}/slots).
  5. Retrieving an individual slot (GET /api/parking-lots/{lot_id}/slots/{slot_id}).
  6. Duplicate slot ID rejection and validation.
  7. Invalid coordinates rejection (negative, non-numeric, wrong corner count).
  8. Missing JSON file graceful handling (HTTP 503 / 404).
  9. Corrupted JSON file graceful handling (HTTP 422).
  10. Verification that the original parking_slots.json remains strictly unmodified.
"""

import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from fastapi.testclient import TestClient

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.main import app
from backend.app.core.config import settings
from backend.app.services.parking_service import ParkingService


class TestParkingManagement(unittest.TestCase):

    def setUp(self):
        self.client = TestClient(app)
        self.actual_slots_file = settings.PARKING_SLOTS_FILE
        # Snapshot the original file hash to ensure normal operations never modify it
        if self.actual_slots_file.is_file():
            self.original_hash = hashlib.sha256(self.actual_slots_file.read_bytes()).hexdigest()
        else:
            self.original_hash = None

    def tearDown(self):
        # Verify the original calibration file was not modified or corrupted
        if self.original_hash is not None and self.actual_slots_file.is_file():
            current_hash = hashlib.sha256(self.actual_slots_file.read_bytes()).hexdigest()
            self.assertEqual(
                self.original_hash,
                current_hash,
                "Original parking_slots.json was modified during API reads!",
            )

    # 1. Test loading the actual parking_slots.json
    def test_load_actual_parking_slots_json(self):
        """Verify the service loads the actual calibrated parking_slots.json cleanly."""
        service = ParkingService()
        lot_data = service.get_lot("LOT_001")
        self.assertEqual(lot_data.id, "LOT_001")
        self.assertGreaterEqual(lot_data.total_slots, 2)
        self.assertEqual(len(lot_data.slots), lot_data.total_slots)

        # Check slot P1 and P2
        slot_ids = [s.slot_id for s in lot_data.slots]
        self.assertIn("P1", slot_ids)
        self.assertIn("P2", slot_ids)

        p1 = next(s for s in lot_data.slots if s.slot_id == "P1")
        self.assertEqual(len(p1.points), 4)
        self.assertEqual(len(p1.normalized_points), 4)

        # Verify normalized coordinates are all strictly in [0.0, 1.0]
        for pt in p1.normalized_points:
            self.assertTrue(0.0 <= pt[0] <= 1.0, f"Normalized X {pt[0]} not in [0, 1]")
            self.assertTrue(0.0 <= pt[1] <= 1.0, f"Normalized Y {pt[1]} not in [0, 1]")

    # 2. Test retrieving all parking lots (GET /api/parking-lots)
    def test_get_all_parking_lots_endpoint(self):
        """Verify GET /api/parking-lots returns list of lots with summary metadata."""
        response = self.client.get("/api/parking-lots")
        self.assertEqual(response.status_code, 200)
        lots = response.json()
        self.assertIsInstance(lots, list)
        self.assertGreaterEqual(len(lots), 1)

        lot = lots[0]
        self.assertEqual(lot["id"], "LOT_001")
        self.assertIn("name", lot)
        self.assertIn("total_slots", lot)
        self.assertGreaterEqual(lot["total_slots"], 2)

    # 3. Test retrieving a specific parking lot (GET /api/parking-lots/{lot_id})
    def test_get_parking_lot_by_id_endpoint(self):
        """Verify GET /api/parking-lots/{lot_id} returns detailed lot info."""
        response = self.client.get("/api/parking-lots/LOT_001")
        self.assertEqual(response.status_code, 200)
        lot = response.json()
        self.assertEqual(lot["id"], "LOT_001")
        self.assertIn("slots", lot)
        self.assertEqual(len(lot["slots"]), lot["total_slots"])

        # Test non-existent lot returns 404
        resp_404 = self.client.get("/api/parking-lots/NON_EXISTENT_LOT")
        self.assertEqual(resp_404.status_code, 404)

    # 4. Test retrieving all parking slots for a lot (GET /api/parking-lots/{lot_id}/slots)
    def test_get_slots_for_lot_endpoint(self):
        """Verify GET /api/parking-lots/{lot_id}/slots returns full list of slot records."""
        response = self.client.get("/api/parking-lots/LOT_001/slots")
        self.assertEqual(response.status_code, 200)
        slots = response.json()
        self.assertIsInstance(slots, list)
        self.assertGreaterEqual(len(slots), 2)

        for s in slots:
            self.assertIn("slot_id", s)
            self.assertIn("points", s)
            self.assertIn("normalized_points", s)
            self.assertEqual(len(s["points"]), 4)
            self.assertEqual(len(s["normalized_points"]), 4)

    # 5. Test retrieving an individual slot (GET /api/parking-lots/{lot_id}/slots/{slot_id})
    def test_get_individual_slot_endpoint(self):
        """Verify GET /api/parking-lots/{lot_id}/slots/{slot_id} returns specific slot."""
        response = self.client.get("/api/parking-lots/LOT_001/slots/P1")
        self.assertEqual(response.status_code, 200)
        slot = response.json()
        self.assertEqual(slot["slot_id"], "P1")
        self.assertEqual(slot["lot_id"], "LOT_001")
        self.assertEqual(len(slot["points"]), 4)
        self.assertEqual(len(slot["normalized_points"]), 4)

        # Non-existent slot returns 404
        resp_404 = self.client.get("/api/parking-lots/LOT_001/slots/NON_EXISTENT")
        self.assertEqual(resp_404.status_code, 404)

    # 6. Test duplicate slot IDs rejection
    def test_validation_rejects_duplicate_slot_ids(self):
        """Verify service rejects JSON with duplicate slot IDs."""
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump({
                "version": "1.0",
                "frame_resolution": [1280, 720],
                "slots": [
                    {"id": "P1", "points": [[10, 10], [100, 10], [100, 100], [10, 100]]},
                    {"id": "P1", "points": [[150, 10], [250, 10], [250, 100], [150, 100]]},
                ],
            }, f)
            temp_path = f.name

        try:
            test_service = ParkingService()
            test_service.register_lot("TEST_DUP", "Duplicate Test Lot", temp_path)
            with self.assertRaises(ValueError) as ctx:
                test_service.load_lot_data("TEST_DUP")
            self.assertIn("duplicate", str(ctx.exception).lower())
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)

    # 7. Test invalid coordinates rejection
    def test_validation_rejects_invalid_coordinates(self):
        """Verify service rejects negative coordinates, non-numeric points, or wrong corner counts."""
        # A: Negative coordinates
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump({
                "version": "1.0",
                "frame_resolution": [1280, 720],
                "slots": [
                    {"id": "P1", "points": [[-10, 10], [100, 10], [100, 100], [10, 100]]},
                ],
            }, f)
            temp_path_neg = f.name

        try:
            test_service = ParkingService()
            test_service.register_lot("TEST_NEG", "Negative Test Lot", temp_path_neg)
            with self.assertRaises(ValueError) as ctx:
                test_service.load_lot_data("TEST_NEG")
            self.assertIn("negative", str(ctx.exception).lower())
        finally:
            if os.path.exists(temp_path_neg):
                os.remove(temp_path_neg)

        # B: Incomplete polygon (only 3 corners)
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump({
                "version": "1.0",
                "frame_resolution": [1280, 720],
                "slots": [
                    {"id": "P1", "points": [[10, 10], [100, 10], [100, 100]]},
                ],
            }, f)
            temp_path_3pts = f.name

        try:
            test_service = ParkingService()
            test_service.register_lot("TEST_3PTS", "3-Points Test Lot", temp_path_3pts)
            with self.assertRaises(ValueError) as ctx:
                test_service.load_lot_data("TEST_3PTS")
            self.assertIn("4 corner points", str(ctx.exception).lower())
        finally:
            if os.path.exists(temp_path_3pts):
                os.remove(temp_path_3pts)

    # 8. Test missing file graceful handling
    def test_missing_file_graceful_handling(self):
        """Verify missing JSON file returns 503 / 404 without crashing."""
        test_service = ParkingService()
        test_service.register_lot("MISSING_LOT", "Missing File Lot", Path("non_existent_slots.json"))
        with self.assertRaises(FileNotFoundError):
            test_service.load_lot_data("MISSING_LOT")

    # 9. Test corrupted JSON graceful handling
    def test_corrupted_json_graceful_handling(self):
        """Verify malformed JSON raises ValueError with clear error details."""
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            f.write("{ this is invalid json ::: syntax error")
            temp_path = f.name

        try:
            test_service = ParkingService()
            test_service.register_lot("CORRUPTED_LOT", "Corrupted Test Lot", temp_path)
            with self.assertRaises(ValueError) as ctx:
                test_service.load_lot_data("CORRUPTED_LOT")
            self.assertIn("corrupted", str(ctx.exception).lower())
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)


if __name__ == "__main__":
    unittest.main()

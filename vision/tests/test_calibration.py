"""
test_calibration.py - Unit and regression tests for parking slot calibration.

Tests all required workflows:
  1. Creating initial parking slots.
  2. Loading existing calibration from JSON.
  3. Adding new parking slots without losing existing ones (next ID assignment).
  4. Editing existing slots while preserving their original IDs.
  5. Full recalibration with explicit confirmation/reset.
  6. Persistence across file reload / application restart.
  7. Coordinate & polygon validation (reject incomplete, collapsed, or duplicate polygons).
  8. Atomic write and backup creation.
"""

import copy
import json
import os
import tempfile
import unittest
from pathlib import Path

# Import calibration logic
try:
    from calibration import (
        get_next_slot_id,
        load_parking_slots,
        save_parking_slots,
        validate_all_slots,
        validate_slot,
    )
except ImportError:
    from vision.calibration import (
        get_next_slot_id,
        load_parking_slots,
        save_parking_slots,
        validate_all_slots,
        validate_slot,
    )


class TestCalibrationManagement(unittest.TestCase):

    def setUp(self):
        # Create a temporary directory for isolated file testing
        self.test_dir = tempfile.TemporaryDirectory()
        self.slots_file = Path(self.test_dir.name) / "test_parking_slots.json"

        # Sample valid slots
        self.sample_slot_1 = {
            "id": "P1",
            "points": [[100, 100], [200, 100], [200, 300], [100, 300]],
        }
        self.sample_slot_2 = {
            "id": "P2",
            "points": [[220, 100], [320, 100], [320, 300], [220, 300]],
        }
        self.sample_slot_3 = {
            "id": "P3",
            "points": [[340, 100], [440, 100], [440, 300], [340, 300]],
        }

    def tearDown(self):
        self.test_dir.cleanup()

    # ------------------------------------------------------------------------
    # Workflow 1 & 2: Create initial parking slots, save, and reload
    # ------------------------------------------------------------------------
    def test_workflow_1_and_2_create_and_reload(self):
        initial_slots = [self.sample_slot_1, self.sample_slot_2]

        # 1. Save initial calibration
        success = save_parking_slots(initial_slots, filepath=self.slots_file)
        self.assertTrue(success, "Initial save should succeed")
        self.assertTrue(self.slots_file.is_file(), "JSON file should exist on disk")

        # 2. Simulate application restart: load from disk
        loaded_slots = load_parking_slots(self.slots_file)
        self.assertEqual(len(loaded_slots), 2, "Should load exactly 2 slots")
        self.assertEqual(loaded_slots[0]["id"], "P1")
        self.assertEqual(loaded_slots[0]["points"], [[100, 100], [200, 100], [200, 300], [100, 300]])
        self.assertEqual(loaded_slots[1]["id"], "P2")
        self.assertEqual(loaded_slots[1]["points"], [[220, 100], [320, 100], [320, 300], [220, 300]])

    # ------------------------------------------------------------------------
    # Workflow 3: Add new parking slot without losing existing ones
    # ------------------------------------------------------------------------
    def test_workflow_3_add_slot_non_destructive(self):
        initial_slots = [self.sample_slot_1, self.sample_slot_2]
        save_parking_slots(initial_slots, filepath=self.slots_file)

        # Load existing
        current_slots = load_parking_slots(self.slots_file)

        # Automatically determine next unique ID
        next_id = get_next_slot_id(current_slots)
        self.assertEqual(next_id, "P3", "Next ID after P1 and P2 should be P3")

        # Add slot P3
        new_slot = {"id": next_id, "points": [[350, 100], [450, 100], [450, 300], [350, 300]]}
        current_slots.append(new_slot)

        # Save updated calibration
        save_success = save_parking_slots(current_slots, filepath=self.slots_file)
        self.assertTrue(save_success)

        # Verify on re-load that existing slots were preserved and new slot was added
        reloaded = load_parking_slots(self.slots_file)
        self.assertEqual(len(reloaded), 3)
        self.assertEqual([s["id"] for s in reloaded], ["P1", "P2", "P3"])
        self.assertEqual(reloaded[0]["points"], self.sample_slot_1["points"])
        self.assertEqual(reloaded[1]["points"], self.sample_slot_2["points"])
        self.assertEqual(reloaded[2]["points"], new_slot["points"])

    # ------------------------------------------------------------------------
    # Workflow 4: Edit existing slot while preserving its ID
    # ------------------------------------------------------------------------
    def test_workflow_4_edit_existing_slot_preserves_id(self):
        initial_slots = [self.sample_slot_1, self.sample_slot_2, self.sample_slot_3]
        save_parking_slots(initial_slots, filepath=self.slots_file)

        current_slots = load_parking_slots(self.slots_file)

        # Target slot to edit: P2
        target_id = "P2"
        updated_points = [[230, 110], [330, 110], [330, 310], [230, 310]]

        # Replace only P2's coordinates
        found = False
        for slot in current_slots:
            if slot["id"] == target_id:
                slot["points"] = updated_points
                found = True
                break

        self.assertTrue(found, "Target slot P2 must be found")

        # Save changes
        save_parking_slots(current_slots, filepath=self.slots_file)

        # Reload and verify
        reloaded = load_parking_slots(self.slots_file)
        self.assertEqual(len(reloaded), 3)
        self.assertEqual([s["id"] for s in reloaded], ["P1", "P2", "P3"], "IDs must not change")

        slot_p2 = next(s for s in reloaded if s["id"] == "P2")
        self.assertEqual(slot_p2["points"], updated_points, "P2 coordinates must reflect the edit")

        # P1 and P3 should be untouched
        slot_p1 = next(s for s in reloaded if s["id"] == "P1")
        self.assertEqual(slot_p1["points"], self.sample_slot_1["points"])

    # ------------------------------------------------------------------------
    # Workflow 5: Full recalibration (clear and redefine all)
    # ------------------------------------------------------------------------
    def test_workflow_5_full_recalibration(self):
        # Save initial 3 slots
        initial_slots = [self.sample_slot_1, self.sample_slot_2, self.sample_slot_3]
        save_parking_slots(initial_slots, filepath=self.slots_file)

        # Full recalibration: Start with empty list, define new layout from P1
        brand_new_slots = [
            {"id": "P1", "points": [[50, 50], [150, 50], [150, 250], [50, 250]]},
            {"id": "P2", "points": [[160, 50], [260, 50], [260, 250], [160, 250]]},
        ]

        save_parking_slots(brand_new_slots, filepath=self.slots_file)

        # Verify old slots are replaced by new calibration
        reloaded = load_parking_slots(self.slots_file)
        self.assertEqual(len(reloaded), 2)
        self.assertEqual(reloaded[0]["id"], "P1")
        self.assertEqual(reloaded[0]["points"], [[50, 50], [150, 50], [150, 250], [50, 250]])
        self.assertEqual(reloaded[1]["id"], "P2")
        self.assertEqual(reloaded[1]["points"], [[160, 50], [260, 50], [260, 250], [160, 250]])

    # ------------------------------------------------------------------------
    # Workflow 6 & 7: Validation constraints
    # ------------------------------------------------------------------------
    def test_validation_rejects_incomplete_polygon(self):
        # Polygon with only 3 points (must be exactly 4)
        bad_slot_3_pts = {"id": "P1", "points": [[10, 10], [20, 10], [20, 20]]}
        valid, msg = validate_slot(bad_slot_3_pts)
        self.assertFalse(valid)
        self.assertIn("exactly 4", msg)

        # Polygon with 5 points
        bad_slot_5_pts = {"id": "P1", "points": [[10, 10], [20, 10], [20, 20], [10, 20], [15, 25]]}
        valid, msg = validate_slot(bad_slot_5_pts)
        self.assertFalse(valid)

    def test_validation_rejects_duplicate_ids(self):
        slots_with_dups = [
            {"id": "P1", "points": [[10, 10], [20, 10], [20, 20], [10, 20]]},
            {"id": "P1", "points": [[30, 30], [40, 30], [40, 40], [30, 40]]},
        ]
        valid, msg = validate_all_slots(slots_with_dups)
        self.assertFalse(valid)
        self.assertIn("Duplicate slot ID", msg)

    def test_validation_rejects_collapsed_degenerate_polygon(self):
        # All 4 points identical (zero area)
        collapsed_slot = {"id": "P1", "points": [[10, 10], [10, 10], [10, 10], [10, 10]]}
        valid, msg = validate_slot(collapsed_slot)
        self.assertFalse(valid)
        self.assertIn("area is too small", msg)

    def test_validation_rejects_negative_coordinates(self):
        neg_slot = {"id": "P1", "points": [[-10, 10], [20, 10], [20, 20], [10, 20]]}
        valid, msg = validate_slot(neg_slot)
        self.assertFalse(valid)
        self.assertIn("cannot be negative", msg)

    # ------------------------------------------------------------------------
    # Workflow 8: Automatic Backup & Safe Atomic Write
    # ------------------------------------------------------------------------
    def test_safe_writing_creates_backup(self):
        initial = [self.sample_slot_1]
        save_parking_slots(initial, filepath=self.slots_file)

        # Second save should create .bak of the first save
        updated = [self.sample_slot_1, self.sample_slot_2]
        save_parking_slots(updated, filepath=self.slots_file)

        bak_file = self.slots_file.with_suffix(".bak")
        self.assertTrue(bak_file.is_file(), "Backup file should be created")

        # Verify backup contains the previous version
        bak_data = load_parking_slots(bak_file)
        self.assertEqual(len(bak_data), 1)
        self.assertEqual(bak_data[0]["id"], "P1")


if __name__ == "__main__":
    unittest.main()

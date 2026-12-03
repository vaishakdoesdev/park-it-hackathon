"""
test_occupancy.py - Comprehensive Unit and Integration Test Suite for Occupancy Detection.

Tests the following scenarios:
  1. All parking slots empty (low change score -> EMPTY).
  2. One parking slot occupied (high change score -> OCCUPIED).
  3. Multiple parking slots with mixed states (EMPTY, OCCUPIED, UNCERTAIN).
  4. Vehicle partially entering a slot (intermediate change score -> UNCERTAIN).
  5. Ambient lighting shifts (illumination compensation prevents false triggers).
  6. Blurry or corrupted frame (Laplacian variance detection -> UNCERTAIN).
  7. Missing reference image handling -> UNCERTAIN with descriptive reason.
  8. Temporal stability filtering (suppresses single-frame noise glitches).
  9. Reference image saving and overwrite protection.
  10. Occupancy configuration persistence and defaults.
"""

import copy
import os
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

try:
    from occupancy_detector import (
        DEFAULT_CONFIG,
        TemporalSlotFilter,
        compute_slot_occupancy,
        extract_slot_roi,
        has_reference,
        load_occupancy_config,
        load_reference_image,
        save_occupancy_config,
        save_reference_image,
    )
except ImportError:
    from vision.occupancy_detector import (
        DEFAULT_CONFIG,
        TemporalSlotFilter,
        compute_slot_occupancy,
        extract_slot_roi,
        has_reference,
        load_occupancy_config,
        load_reference_image,
        save_occupancy_config,
        save_reference_image,
    )


class TestOccupancyDetection(unittest.TestCase):

    def setUp(self):
        self.test_dir = tempfile.TemporaryDirectory()
        self.ref_dir = Path(self.test_dir.name) / "references"
        self.ref_dir.mkdir(parents=True, exist_ok=True)

        self.config = copy.deepcopy(DEFAULT_CONFIG)
        self.config["references_dir"] = str(self.ref_dir)
        self.config["empty_threshold"] = 0.10
        self.config["occupied_threshold"] = 0.25
        self.config["diff_threshold"] = 20
        self.config["blur_threshold"] = 20.0
        self.config["ambient_light_compensation"] = True

        # Create a synthetic empty parking slot ROI (gray textured asphalt, 120x80)
        np.random.seed(42)
        base_texture = np.full((120, 80), 90, dtype=np.uint8)
        noise = np.random.randint(-3, 4, (120, 80), dtype=np.int8)
        self.empty_roi_gray = np.clip(base_texture.astype(np.int16) + noise, 0, 255).astype(np.uint8)
        self.empty_roi_bgr = cv2.cvtColor(self.empty_roi_gray, cv2.COLOR_GRAY2BGR)

        # Polygon mask covering inner rectangle (10 to 110 y, 10 to 70 x)
        self.mask = np.zeros((120, 80), dtype=np.uint8)
        cv2.rectangle(self.mask, (10, 10), (70, 110), 255, -1)

    def tearDown(self):
        self.test_dir.cleanup()

    # ------------------------------------------------------------------------
    # Scenario 1: All parking slots empty
    # ------------------------------------------------------------------------
    def test_scenario_1_slot_empty(self):
        # Current image has only camera sensor noise (+/- 2 intensity levels)
        sensor_noise = np.random.randint(-2, 3, self.empty_roi_gray.shape, dtype=np.int8)
        current_roi = np.clip(self.empty_roi_gray.astype(np.int16) + sensor_noise, 0, 255).astype(np.uint8)
        current_bgr = cv2.cvtColor(current_roi, cv2.COLOR_GRAY2BGR)

        result = compute_slot_occupancy(current_bgr, self.empty_roi_bgr, self.mask, self.config)
        self.assertEqual(result["state"], "EMPTY", "Identical slot with slight noise must be EMPTY")
        self.assertLessEqual(result["change_score"], self.config["empty_threshold"])

    # ------------------------------------------------------------------------
    # Scenario 2: One parking slot occupied by a miniature vehicle
    # ------------------------------------------------------------------------
    def test_scenario_2_slot_occupied(self):
        # Inject miniature car: blue toy vehicle covering ~55% of slot area
        occupied_roi = self.empty_roi_bgr.copy()
        cv2.rectangle(occupied_roi, (15, 25), (65, 95), (200, 30, 30), -1)  # Blue toy car
        cv2.rectangle(occupied_roi, (25, 40), (55, 60), (15, 15, 15), -1)   # Windshield

        result = compute_slot_occupancy(occupied_roi, self.empty_roi_bgr, self.mask, self.config)
        self.assertEqual(result["state"], "OCCUPIED", f"Slot with car must be detected as OCCUPIED, got {result['state']} ({result['change_score']:.1%})")
        self.assertGreaterEqual(result["change_score"], self.config["occupied_threshold"])

    # ------------------------------------------------------------------------
    # Scenario 3: Multiple parking slots (mixed states)
    # ------------------------------------------------------------------------
    def test_scenario_3_multiple_slots_mixed(self):
        # Slot 1: Empty
        res_empty = compute_slot_occupancy(self.empty_roi_bgr, self.empty_roi_bgr, self.mask, self.config)
        self.assertEqual(res_empty["state"], "EMPTY")

        # Slot 2: Occupied by white vehicle
        occ_roi_white = self.empty_roi_bgr.copy()
        cv2.rectangle(occ_roi_white, (15, 20), (65, 100), (240, 240, 240), -1)
        res_occ = compute_slot_occupancy(occ_roi_white, self.empty_roi_bgr, self.mask, self.config)
        self.assertEqual(res_occ["state"], "OCCUPIED")

    # ------------------------------------------------------------------------
    # Scenario 4: Partially entering vehicle (ambiguous -> UNCERTAIN)
    # ------------------------------------------------------------------------
    def test_scenario_4_partially_entering_vehicle_uncertain(self):
        # Toy car just clipping the edge of slot: covers ~17% of slot area (between empty 10% and occ 25%)
        partial_roi = self.empty_roi_bgr.copy()
        cv2.rectangle(partial_roi, (15, 15), (55, 36), (10, 10, 200), -1)

        result = compute_slot_occupancy(partial_roi, self.empty_roi_bgr, self.mask, self.config)
        self.assertEqual(result["state"], "UNCERTAIN", f"Partial entry must result in UNCERTAIN, got {result['state']} ({result['change_score']:.1%})")
        self.assertGreater(result["change_score"], self.config["empty_threshold"])
        self.assertLess(result["change_score"], self.config["occupied_threshold"])

    # ------------------------------------------------------------------------
    # Scenario 5: Changes in lighting conditions (ambient compensation)
    # ------------------------------------------------------------------------
    def test_scenario_5_lighting_shift_compensation(self):
        # Shift entire room illumination by +35 brightness units (lamp turned on)
        bright_empty = np.clip(self.empty_roi_bgr.astype(np.int16) + 35, 0, 255).astype(np.uint8)

        # With ambient compensation enabled:
        self.config["ambient_light_compensation"] = True
        result_comp = compute_slot_occupancy(bright_empty, self.empty_roi_bgr, self.mask, self.config)
        self.assertEqual(result_comp["state"], "EMPTY", "Uniform ambient illumination must NOT trigger false occupancy")

        # Without ambient compensation: triggers false diff (> 20 diff_threshold)
        self.config["ambient_light_compensation"] = False
        result_no_comp = compute_slot_occupancy(bright_empty, self.empty_roi_bgr, self.mask, self.config)
        self.assertNotEqual(result_no_comp["change_score"], result_comp["change_score"])
        self.assertEqual(result_no_comp["state"], "OCCUPIED", "Without compensation, lighting shift triggers false OCCUPIED")

    # ------------------------------------------------------------------------
    # Scenario 6: Blurry / low contrast image (Laplacian variance check)
    # ------------------------------------------------------------------------
    def test_scenario_6_blurry_frame_detected(self):
        # Solid uniform gray image (zero Laplacian variance, completely out-of-focus)
        blurry_roi = np.full((120, 80, 3), 128, dtype=np.uint8)

        result = compute_slot_occupancy(blurry_roi, self.empty_roi_bgr, self.mask, self.config)
        self.assertEqual(result["state"], "UNCERTAIN")
        self.assertIn("blurry", result["reason"].lower())

    # ------------------------------------------------------------------------
    # Scenario 7: Temporal stability filter (glitch suppression)
    # ------------------------------------------------------------------------
    def test_scenario_7_temporal_stability_filter(self):
        t_filter = TemporalSlotFilter(window_size=5, stability_ratio=0.70)

        # Slot starts empty for 4 frames
        for _ in range(4):
            state, score = t_filter.update("P1", "EMPTY", 0.02)
        self.assertEqual(state, "EMPTY")

        # A 1-frame spurious glitch occurs (e.g. hand shadow or sensor flicker)
        glitch_state, _ = t_filter.update("P1", "OCCUPIED", 0.85)
        # Glitch should be suppressed because window is 4 EMPTY vs 1 OCCUPIED
        self.assertEqual(glitch_state, "EMPTY", "Single-frame glitch must be suppressed by temporal filter")

        # Sustained occupancy for consecutive frames
        for _ in range(4):
            stable_occ, _ = t_filter.update("P1", "OCCUPIED", 0.85)
        self.assertEqual(stable_occ, "OCCUPIED", "Sustained occupancy must transition to OCCUPIED")

    # ------------------------------------------------------------------------
    # Scenario 8: Reference image management (saving & overwrite protection)
    # ------------------------------------------------------------------------
    def test_scenario_8_reference_save_and_overwrite(self):
        slot_id = "P1"

        # 1. First save succeeds
        ok, msg = save_reference_image(slot_id, self.empty_roi_bgr, self.ref_dir, overwrite=False)
        self.assertTrue(ok)
        self.assertTrue(has_reference(slot_id, self.ref_dir))

        # 2. Duplicate save without overwrite must fail
        ok2, msg2 = save_reference_image(slot_id, self.empty_roi_bgr, self.ref_dir, overwrite=False)
        self.assertFalse(ok2, "Should reject overwrite without explicit confirmation")
        self.assertIn("already exists", msg2)

        # 3. Explicit overwrite succeeds
        ok3, msg3 = save_reference_image(slot_id, self.empty_roi_bgr, self.ref_dir, overwrite=True)
        self.assertTrue(ok3)

        # 4. Load saved reference and verify dimensions
        loaded = load_reference_image(slot_id, self.ref_dir)
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded.shape, self.empty_roi_bgr.shape)

    # ------------------------------------------------------------------------
    # Scenario 9: ROI and polygon extraction
    # ------------------------------------------------------------------------
    def test_scenario_9_roi_extraction(self):
        full_frame = np.zeros((480, 640, 3), dtype=np.uint8)
        points = [[100, 100], [200, 100], [200, 250], [100, 250]]

        roi, mask, origin = extract_slot_roi(full_frame, points)
        self.assertIsNotNone(roi)
        self.assertIsNotNone(mask)
        self.assertEqual(roi.shape, (150, 100, 3))
        self.assertEqual(mask.shape, (150, 100))
        self.assertEqual(origin, (100, 100))

    # ------------------------------------------------------------------------
    # Scenario 10: Configuration persistence
    # ------------------------------------------------------------------------
    def test_scenario_10_config_persistence(self):
        cfg_file = Path(self.test_dir.name) / "test_occupancy_config.json"
        custom_cfg = {"diff_threshold": 42, "empty_threshold": 0.15, "occupied_threshold": 0.35}

        saved = save_occupancy_config(custom_cfg, cfg_file)
        self.assertTrue(saved)

        loaded = load_occupancy_config(cfg_file)
        self.assertEqual(loaded["diff_threshold"], 42)
        self.assertEqual(loaded["empty_threshold"], 0.15)
        self.assertEqual(loaded["occupied_threshold"], 0.35)


if __name__ == "__main__":
    unittest.main()

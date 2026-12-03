"""
test_aruco.py - Unit and integration tests for ArUco Marker-Based Perspective Correction.
"""

import sys
import unittest
from pathlib import Path

import cv2
import numpy as np

# Support running from repo root or vision directory
VISION_DIR = Path(__file__).resolve().parent.parent
if str(VISION_DIR) not in sys.path:
    sys.path.insert(0, str(VISION_DIR))

from aruco_calibrator import (
    DEFAULT_ARUCO_MARKERS_DIR,
    ArucoPerspectiveCorrector,
    _create_detector,
    _detect_markers,
    _get_aruco_dictionary,
)
from occupancy_detector import (
    DEFAULT_CONFIG,
    compute_slot_occupancy,
    extract_slot_roi,
)
from parking_slots import DEFAULT_SLOTS_PATH, load_parking_slots


def _build_synthetic_lot_with_markers(
    width: int = 1280,
    height: int = 720,
    margin: int = 40,
    marker_px: int = 120,
) -> np.ndarray:
    """Create a clean top-down 1280x720 parking lot canvas with 4 corner ArUco markers."""
    rng = np.random.default_rng(42)
    canvas = rng.integers(170, 215, size=(height, width, 3), dtype=np.uint8)
    aruco_dict = _get_aruco_dictionary("DICT_4X4_50")

    # Outer corner placements matching ArucoPerspectiveCorrector destination geometry
    placements = {
        0: (margin, margin),
        1: (width - margin - marker_px, margin),
        2: (margin, height - margin - marker_px),
        3: (width - margin - marker_px, height - margin - marker_px),
    }

    for mid, (x, y) in placements.items():
        if hasattr(cv2.aruco, "generateImageMarker"):
            m_img = cv2.aruco.generateImageMarker(aruco_dict, mid, marker_px)
        else:
            m_img = cv2.aruco.drawMarker(aruco_dict, mid, marker_px)
        m_bgr = cv2.cvtColor(m_img, cv2.COLOR_GRAY2BGR)
        canvas[y : y + marker_px, x : x + marker_px] = m_bgr

    return canvas


class TestArucoPerspectiveCorrection(unittest.TestCase):
    """Verify marker generation, detection, perspective warp, occlusion fallback, and slot compatibility."""

    def test_generated_marker_pngs_are_valid_and_detectable(self):
        aruco_dict = _get_aruco_dictionary("DICT_4X4_50")
        detector = _create_detector(aruco_dict)

        for mid in (0, 1, 2, 3):
            png_path = DEFAULT_ARUCO_MARKERS_DIR / f"marker_{mid}.png"
            self.assertTrue(png_path.is_file(), f"Missing generated marker file: {png_path}")

            img = cv2.imread(str(png_path), cv2.IMREAD_GRAYSCALE)
            self.assertIsNotNone(img, f"Failed to read {png_path}")
            self.assertGreaterEqual(img.shape[0], 400)
            self.assertGreaterEqual(img.shape[1], 400)

            corners, ids, _ = _detect_markers(img, aruco_dict, detector)
            self.assertIsNotNone(ids, f"No ArUco marker detected in {png_path}")
            self.assertEqual(ids.flatten().tolist(), [mid], f"Wrong marker ID in {png_path}")

    def test_generated_a4_pdf_exists_and_is_valid_pdf(self):
        pdf_path = DEFAULT_ARUCO_MARKERS_DIR / "aruco_markers_a4.pdf"
        self.assertTrue(pdf_path.is_file(), "Missing aruco_markers_a4.pdf")
        data = pdf_path.read_bytes()
        self.assertTrue(data.startswith(b"%PDF-1.4"))
        self.assertIn(b"%%EOF", data[-64:])

    def test_perspective_correction_on_tilted_camera_frame(self):
        top_down = _build_synthetic_lot_with_markers()

        # Simulate a moved/tilted camera perspective
        src = np.float32([[0, 0], [1280, 0], [0, 720], [1280, 720]])
        dst = np.float32([[140, 70], [1120, 110], [80, 650], [1180, 620]])
        M = cv2.getPerspectiveTransform(src, dst)
        tilted_frame = cv2.warpPerspective(top_down, M, (1280, 720), borderValue=(200, 200, 200))

        corrector = ArucoPerspectiveCorrector(
            config={
                "enabled": True,
                "dictionary": "DICT_4X4_50",
                "marker_ids": [0, 1, 2, 3],
                "output_width": 1280,
                "output_height": 720,
                "dest_margin_px": 40,
                "recompute_threshold_px": 2.5,
            }
        )

        warped, info = corrector.process_frame(tilted_frame)
        self.assertTrue(info["warped"])
        self.assertTrue(info["homography_ready"])
        self.assertEqual(info["detected_ids"], [0, 1, 2, 3])
        self.assertEqual(warped.shape, (720, 1280, 3))

    def test_reuses_last_homography_when_marker_occluded(self):
        top_down = _build_synthetic_lot_with_markers()
        corrector = ArucoPerspectiveCorrector()

        # Frame 1: all 4 markers visible -> locks homography
        warped_1, info_1 = corrector.process_frame(top_down)
        self.assertTrue(info_1["warped"])
        self.assertFalse(info_1["reused_cached"])

        # Frame 2: cover marker ID 1 (top-right) completely
        occluded = top_down.copy()
        occluded[20:200, 1080:1260] = 180

        warped_2, info_2 = corrector.process_frame(occluded)
        self.assertTrue(info_2["warped"])
        self.assertTrue(info_2["reused_cached"])
        self.assertEqual(info_2["missing_ids"], [1])
        self.assertEqual(warped_2.shape, (720, 1280, 3))

    def test_graceful_handling_of_missing_markers_and_invalid_frames(self):
        corrector = ArucoPerspectiveCorrector()

        # Startup without markers should not crash and should pass frame through
        blank = np.full((720, 1280, 3), 120, dtype=np.uint8)
        out_blank, info_blank = corrector.process_frame(blank)
        self.assertFalse(info_blank["warped"])
        self.assertFalse(info_blank["homography_ready"])
        self.assertEqual(out_blank.shape, blank.shape)

        # None and empty frames should not crash
        out_none, info_none = corrector.process_frame(None)
        self.assertIsNone(out_none)
        self.assertFalse(info_none["warped"])

        empty = np.array([], dtype=np.uint8)
        out_empty, info_empty = corrector.process_frame(empty)
        self.assertEqual(out_empty.size, 0)
        self.assertFalse(info_empty["warped"])

    def test_existing_six_slots_and_occupancy_detector_work_on_warped_frame(self):
        slots = load_parking_slots(DEFAULT_SLOTS_PATH)
        self.assertEqual(len(slots), 6)

        top_down = _build_synthetic_lot_with_markers()
        corrector = ArucoPerspectiveCorrector()
        warped, info = corrector.process_frame(top_down)
        self.assertTrue(info["warped"])

        # Capture empty references from warped frame, then test EMPTY and OCCUPIED
        for slot in slots:
            roi_empty, mask, _ = extract_slot_roi(warped, slot["points"])
            self.assertIsNotNone(roi_empty)
            self.assertIsNotNone(mask)

            res_empty = compute_slot_occupancy(roi_empty, roi_empty, mask, DEFAULT_CONFIG)
            self.assertEqual(res_empty["state"], "EMPTY")

            # Simulate a dark vehicle inside the slot
            occupied_frame = warped.copy()
            pts = np.array(slot["points"], dtype=np.int32)
            cv2.fillPoly(occupied_frame, [pts], (30, 30, 30))
            roi_occ, _, _ = extract_slot_roi(occupied_frame, slot["points"])
            res_occ = compute_slot_occupancy(roi_occ, roi_empty, mask, DEFAULT_CONFIG)
            self.assertEqual(res_occ["state"], "OCCUPIED")


if __name__ == "__main__":
    unittest.main()

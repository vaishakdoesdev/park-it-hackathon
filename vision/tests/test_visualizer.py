"""
test_visualizer.py - Unit and regression test suite for Step 6: Live Occupancy Visualizer.

Tests:
  1. Color scheme compliance:
     - GREEN for EMPTY
     - RED for OCCUPIED
     - YELLOW for UNCERTAIN
  2. Parking statistics calculations:
     - Total, Empty, Occupied, Uncertain counts
     - Available percentage = (Empty / Total) * 100
     - Zero slots edge case (0.0% availability)
  3. Heuristic confidence & reliability calculation:
     - EMPTY confidence scaling
     - OCCUPIED confidence scaling
     - UNCERTAIN low confidence tier
     - Distinction from statistical probability
  4. Overlay and HUD rendering:
     - render_statistics_panel
     - render_slot_overlays
     - render_live_monitoring_frame
     - Frame dimension preservation and non-crashing execution
"""

import unittest
import numpy as np

try:
    from visualizer import (
        BORDER_COLORS,
        STATE_COLORS,
        compute_heuristic_confidence,
        compute_parking_statistics,
        render_live_monitoring_frame,
        render_slot_overlays,
        render_statistics_panel,
    )
except ImportError:
    from vision.visualizer import (
        BORDER_COLORS,
        STATE_COLORS,
        compute_heuristic_confidence,
        compute_parking_statistics,
        render_live_monitoring_frame,
        render_slot_overlays,
        render_statistics_panel,
    )


class TestVisualizer(unittest.TestCase):

    def setUp(self):
        # Sample parking slots
        self.sample_slots = [
            {"id": "P1", "points": [[100, 100], [200, 100], [200, 250], [100, 250]]},
            {"id": "P2", "points": [[220, 100], [320, 100], [320, 250], [220, 250]]},
            {"id": "P3", "points": [[340, 100], [440, 100], [440, 250], [340, 250]]},
            {"id": "P4", "points": [[460, 100], [560, 100], [560, 250], [460, 250]]},
        ]

        # Sample frame (720p)
        self.frame = np.full((720, 1280, 3), 40, dtype=np.uint8)

    # ------------------------------------------------------------------------
    # 1. Color Scheme Compliance
    # ------------------------------------------------------------------------
    def test_color_scheme_constants(self):
        # GREEN: EMPTY (green component dominant)
        empty_col = STATE_COLORS["EMPTY"]
        self.assertGreater(empty_col[1], empty_col[0], "Green component should be greater than Blue")
        self.assertGreater(empty_col[1], empty_col[2], "Green component should be greater than Red")

        # RED: OCCUPIED (red component dominant)
        occ_col = STATE_COLORS["OCCUPIED"]
        self.assertGreater(occ_col[2], occ_col[0], "Red component should be greater than Blue")
        self.assertGreater(occ_col[2], occ_col[1], "Red component should be greater than Green")

        # YELLOW: UNCERTAIN (high red and high green, low blue in BGR)
        unc_col = STATE_COLORS["UNCERTAIN"]
        self.assertGreater(unc_col[1], 150, "Green component in yellow should be high")
        self.assertGreater(unc_col[2], 150, "Red component in yellow should be high")
        self.assertLess(unc_col[0], 50, "Blue component in yellow should be low")

    # ------------------------------------------------------------------------
    # 2. Live Parking Statistics Calculation
    # ------------------------------------------------------------------------
    def test_parking_statistics_calculation(self):
        results = {
            "P1": {"state": "EMPTY", "change_score": 0.02},
            "P2": {"state": "EMPTY", "change_score": 0.05},
            "P3": {"state": "OCCUPIED", "change_score": 0.65},
            "P4": {"state": "UNCERTAIN", "change_score": 0.18},
        }

        stats = compute_parking_statistics(self.sample_slots, results)

        self.assertEqual(stats["total"], 4)
        self.assertEqual(stats["empty"], 2)
        self.assertEqual(stats["occupied"], 1)
        self.assertEqual(stats["uncertain"], 1)

        # Available percentage = (2 / 4) * 100 = 50.0%
        self.assertEqual(stats["available_percentage"], 50.0)

    def test_parking_statistics_zero_slots_edge_case(self):
        stats = compute_parking_statistics([], {})
        self.assertEqual(stats["total"], 0)
        self.assertEqual(stats["empty"], 0)
        self.assertEqual(stats["occupied"], 0)
        self.assertEqual(stats["uncertain"], 0)
        self.assertEqual(stats["available_percentage"], 0.0)

    def test_parking_statistics_all_empty(self):
        results = {
            "P1": {"state": "EMPTY", "change_score": 0.01},
            "P2": {"state": "EMPTY", "change_score": 0.02},
            "P3": {"state": "EMPTY", "change_score": 0.01},
            "P4": {"state": "EMPTY", "change_score": 0.03},
        }
        stats = compute_parking_statistics(self.sample_slots, results)
        self.assertEqual(stats["available_percentage"], 100.0)

    def test_parking_statistics_all_occupied(self):
        results = {
            "P1": {"state": "OCCUPIED", "change_score": 0.70},
            "P2": {"state": "OCCUPIED", "change_score": 0.80},
            "P3": {"state": "OCCUPIED", "change_score": 0.75},
            "P4": {"state": "OCCUPIED", "change_score": 0.60},
        }
        stats = compute_parking_statistics(self.sample_slots, results)
        self.assertEqual(stats["available_percentage"], 0.0)

    # ------------------------------------------------------------------------
    # 3. Heuristic Confidence Calculation
    # ------------------------------------------------------------------------
    def test_heuristic_confidence_empty(self):
        # Score 0.01 is far below empty threshold (0.10) -> High confidence
        conf, tier = compute_heuristic_confidence("EMPTY", 0.01, 0.10, 0.25)
        self.assertGreaterEqual(conf, 0.85)
        self.assertEqual(tier, "HIGH")

        # Score 0.09 is close to threshold -> Lower confidence
        conf_border, tier_border = compute_heuristic_confidence("EMPTY", 0.09, 0.10, 0.25)
        self.assertLess(conf_border, conf)

    def test_heuristic_confidence_occupied(self):
        # Score 0.85 is far above occupied threshold (0.25) -> High confidence
        conf, tier = compute_heuristic_confidence("OCCUPIED", 0.85, 0.10, 0.25)
        self.assertGreaterEqual(conf, 0.85)
        self.assertEqual(tier, "HIGH")

        # Score 0.26 is barely above threshold -> Moderate confidence
        conf_border, tier_border = compute_heuristic_confidence("OCCUPIED", 0.26, 0.10, 0.25)
        self.assertLess(conf_border, conf)

    def test_heuristic_confidence_uncertain(self):
        conf, tier = compute_heuristic_confidence("UNCERTAIN", 0.18, 0.10, 0.25)
        self.assertEqual(tier, "LOW")
        self.assertLessEqual(conf, 0.50)

    # ------------------------------------------------------------------------
    # 4. Rendering Functions (Overlay & Panels)
    # ------------------------------------------------------------------------
    def test_render_slot_overlays(self):
        results = {
            "P1": {"state": "EMPTY", "change_score": 0.02},
            "P2": {"state": "OCCUPIED", "change_score": 0.60},
            "P3": {"state": "UNCERTAIN", "change_score": 0.18},
            "P4": {"state": "EMPTY", "change_score": 0.04},
        }

        output = render_slot_overlays(
            frame=self.frame,
            slots=self.sample_slots,
            slot_results=results,
            selected_slot_id="P2",
            empty_threshold=0.10,
            occupied_threshold=0.25,
        )

        self.assertEqual(output.shape, self.frame.shape)
        # Verify frame has been modified (overlay drawn)
        self.assertFalse(np.array_equal(output, self.frame))

    def test_render_statistics_panel(self):
        stats = {
            "total": 4,
            "empty": 3,
            "occupied": 1,
            "uncertain": 0,
            "available_percentage": 75.0,
        }

        frame_copy = self.frame.copy()
        render_statistics_panel(frame_copy, stats, top_left=(20, 20), width=340)

        # Pixels in the panel region must be modified
        self.assertFalse(np.array_equal(frame_copy[20:180, 20:360], self.frame[20:180, 20:360]))

    def test_render_live_monitoring_frame_full(self):
        results = {
            "P1": {"state": "EMPTY", "change_score": 0.02},
            "P2": {"state": "OCCUPIED", "change_score": 0.60},
        }
        stats = compute_parking_statistics(self.sample_slots[:2], results)

        full_display = render_live_monitoring_frame(
            frame=self.frame,
            slots=self.sample_slots[:2],
            slot_results=results,
            stats=stats,
            selected_slot_id="P1",
            fps=28.5,
            is_paused=False,
            status_banner="Test Banner Active",
            empty_threshold=0.10,
            occupied_threshold=0.25,
        )

        self.assertEqual(full_display.shape, self.frame.shape)


if __name__ == "__main__":
    unittest.main()

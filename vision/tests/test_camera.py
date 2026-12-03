"""
test_camera.py - Unit tests for low-latency Camera and capture utilities.
"""

import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from vision.camera import Camera, load_config, read_frame, release_camera


class TestCamera(unittest.TestCase):
    def test_load_config_fallback(self):
        """Verify load_config falls back to sensible defaults when path is missing."""
        cfg = load_config(Path("non_existent_config.json"))
        self.assertIn("camera_source", cfg)
        self.assertIn("window_title", cfg)

    def test_camera_threaded_capture_lifecycle(self):
        """Verify Camera starts background thread and returns latest frame."""
        cam = Camera(threaded=True)
        
        # Mock VideoCapture
        mock_cap = MagicMock()
        dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)
        dummy_frame[10:50, 10:50] = 255
        mock_cap.isOpened.return_value = True
        mock_cap.read.return_value = (True, dummy_frame)

        with patch("vision.camera.init_camera", return_value=mock_cap):
            opened = cam.open()
            self.assertTrue(opened)
            self.assertTrue(cam.is_opened())
            self.assertIsNotNone(cam._thread)
            self.assertTrue(cam._thread.is_alive())

            # Verify read() returns the frame
            ret, frame = cam.read()
            self.assertTrue(ret)
            self.assertIsNotNone(frame)
            self.assertEqual(frame.shape, (480, 640, 3))

            # Verify release cleans up thread and cap
            cam.release()
            self.assertFalse(cam._running)
            self.assertIsNone(cam.cap)
            self.assertIsNone(cam._thread)

    def test_camera_context_manager(self):
        """Verify Camera works cleanly inside a with-statement context manager."""
        mock_cap = MagicMock()
        mock_cap.isOpened.return_value = True
        mock_cap.read.return_value = (True, np.ones((100, 100, 3), dtype=np.uint8))

        with patch("vision.camera.init_camera", return_value=mock_cap):
            with Camera(threaded=True) as cam:
                self.assertTrue(cam.is_opened())
                ret, frame = cam.read()
                self.assertTrue(ret)
            
            # After context exit, resources should be released
            self.assertFalse(cam.is_opened())
            self.assertIsNone(cam._thread)


if __name__ == "__main__":
    unittest.main()

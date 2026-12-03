"""
camera.py - Camera capture module for parkit.

Handles camera initialization, frame capture, configuration loading,
and clean resource teardown for webcams and network streams.
"""

import json
import logging
import os
import subprocess
import threading
import time
from pathlib import Path
from typing import Any, Dict, Optional, Tuple, Union

# Optimize OpenCV ffmpeg network stream decoding to prevent buffering latency
os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "fflags;nobuffer|flags;low_delay|max_delay;0"

import cv2
import numpy as np

# Configure module logger
logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
logger = logging.getLogger("parkit.camera")

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent / "config.json"


def load_config(config_path: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
    """
    Load configuration from config.json.

    Args:
        config_path: Path to the JSON configuration file.
                     Defaults to config.json in the same directory.

    Returns:
        dict: Parsed configuration dictionary.
    """
    path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
    if not path.is_file():
        logger.warning("Config file not found at '%s'. Using default settings.", path)
        return {
            "camera_source": 0,
            "stream_url": None,
            "frame_width": 1280,
            "frame_height": 720,
            "window_title": "parkit - Camera Preview",
        }

    try:
        with open(path, "r", encoding="utf-8") as f:
            config = json.load(f)
            logger.info("Loaded configuration from '%s'", path)
            return config
    except Exception as exc:
        logger.error("Failed to parse config file '%s': %s. Using default settings.", path, exc)
        return {
            "camera_source": 0,
            "stream_url": None,
            "frame_width": 1280,
            "frame_height": 720,
            "window_title": "parkit - Camera Preview",
        }


def ensure_adb_forward(port: int = 4747) -> None:
    """
    Ensure the ADB port forward is active for USB smartphone streaming.
    Silently attempts to bind localhost port to phone port if an Android device is attached.
    """
    adb_candidates = [
        "adb",
        str(Path.home() / "AppData" / "Local" / "Android" / "Sdk" / "platform-tools" / "adb.exe"),
        r"C:\Program Files\DroidCam\Client\bin\adb.exe",
    ]
    for adb_bin in adb_candidates:
        try:
            res = subprocess.run(
                [adb_bin, "forward", f"tcp:{port}", f"tcp:{port}"],
                capture_output=True,
                text=True,
                timeout=2,
            )
            if res.returncode == 0:
                logger.info("USB ADB port forward active (tcp:%d -> tcp:%d).", port, port)
                return
        except Exception:
            continue


def init_camera(config: Optional[Dict[str, Any]] = None) -> Optional[cv2.VideoCapture]:
    """
    Initialize and open the camera or video stream based on configuration.

    Args:
        config: Configuration dictionary. If None, loads from config.json.

    Returns:
        cv2.VideoCapture or None: The initialized video capture object if successful,
                                  or None if initialization fails.
    """
    if config is None:
        config = load_config()

    # Determine source: prioritize stream_url if provided, otherwise camera_source
    stream_url = config.get("stream_url")
    if stream_url and str(stream_url).strip():
        source = str(stream_url).strip()
        if "127.0.0.1:4747" in source or "localhost:4747" in source:
            ensure_adb_forward(4747)
        logger.info("Using smartphone/network stream URL: %s", source)
    else:
        source = config.get("camera_source", 0)
        # Convert numeric string to int if needed (e.g., "0" -> 0)
        if isinstance(source, str) and source.strip().isdigit():
            source = int(source.strip())
        logger.info("Using local camera index: %s", source)
        if source == 1:
            logger.warning(
                "Camera source is set to Index 1. On laptops with facial recognition (such as ASUS, Dell, Lenovo), "
                "Index 1 is the built-in Windows Hello IR sensor, which produces an uninitialized solid green screen. "
                "If you connected DroidCam wirelessly, set 'stream_url' in 'vision/config.json' instead of 'camera_source'."
            )

    # Initialize VideoCapture
    cap = cv2.VideoCapture(source)

    if not cap.isOpened():
        # On Windows, try DirectShow backend if numeric index failed with default backend
        if isinstance(source, int):
            logger.info("Attempting fallback with cv2.CAP_DSHOW for camera index %d...", source)
            cap = cv2.VideoCapture(source, cv2.CAP_DSHOW)

    if not cap.isOpened():
        logger.error(
            "ERROR: Failed to open camera source '%s'.\n"
            "Troubleshooting checks:\n"
            "  1. If using a built-in or USB webcam, ensure no other application is using it.\n"
            "  2. Verify that Windows camera privacy permissions allow desktop apps to access the camera.\n"
            "  3. Check camera index in 'vision/config.json' (try 0, 1, or 2).\n"
            "  4. If using a smartphone stream (e.g. IP Webcam), check Wi-Fi connection and URL format.\n",
            source,
        )
        return None

    # Minimize internal frame buffer size to 1 frame to prevent queue buildup
    try:
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    except Exception:
        pass

    # Configure requested resolution if specified
    width = config.get("frame_width")
    height = config.get("frame_height")
    if width and height:
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, int(width))
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, int(height))

    actual_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    actual_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    actual_fps = cap.get(cv2.CAP_PROP_FPS)
    logger.info("Camera initialized successfully. Resolution: %dx%d, Backend FPS: %.1f", actual_w, actual_h, actual_fps)

    return cap


_green_warned = False


def read_frame(cap: cv2.VideoCapture) -> Tuple[bool, Optional[np.ndarray]]:
    """
    Read a single frame from the camera.

    Args:
        cap: The active cv2.VideoCapture object.

    Returns:
        tuple (bool, np.ndarray or None): (True, frame) if successful,
                                          (False, None) if frame cannot be read.
    """
    global _green_warned

    if cap is None or not cap.isOpened():
        return False, None

    ret, frame = cap.read()
    if not ret or frame is None:
        return False, None

    # Detect uninitialized YUV dummy frames (solid green: B < 15, G > 90, R < 15)
    if not _green_warned and frame.size > 0:
        b_mean = float(frame[:, :, 0].mean())
        g_mean = float(frame[:, :, 1].mean())
        r_mean = float(frame[:, :, 2].mean())
        if b_mean < 15.0 and g_mean > 90.0 and r_mean < 15.0:
            _green_warned = True
            logger.warning(
                "SOLID GREEN SCREEN DETECTED: The current camera source is returning an uninitialized dummy buffer "
                "(typical for laptop Windows Hello IR cameras or inactive virtual webcam drivers). "
                "If using DroidCam wirelessly, please configure 'stream_url' in 'vision/config.json'."
            )

    return True, frame


def release_camera(cap: Optional[cv2.VideoCapture]) -> None:
    """
    Release camera hardware resources cleanly.

    Args:
        cap: The active cv2.VideoCapture object to release.
    """
    if cap is not None:
        try:
            if cap.isOpened():
                cap.release()
                logger.info("Camera released cleanly.")
        except Exception as exc:
            logger.error("Error while releasing camera: %s", exc)


class Camera:
    """
    Object-oriented wrapper around cv2.VideoCapture with an asynchronous
    background frame grabber to ensure zero-latency / real-time streaming.
    Eliminates OpenCV internal buffer buildup for network and USB streams.
    """

    def __init__(self, config_path: Optional[Union[str, Path]] = None, threaded: bool = True):
        self.config = load_config(config_path)
        self.cap: Optional[cv2.VideoCapture] = None
        self.threaded = threaded
        self._thread: Optional[threading.Thread] = None
        self._running: bool = False
        self._lock = threading.Lock()
        self._latest_frame: Optional[np.ndarray] = None
        self._ret: bool = False

    def open(self) -> bool:
        """Open and initialize camera and launch low-latency background grabber."""
        self.release()

        self.cap = init_camera(self.config)
        if self.cap is None or not self.cap.isOpened():
            return False

        if self.threaded:
            # Grab initial frame synchronously to verify stream and seed latest_frame
            ret, frame = read_frame(self.cap)
            with self._lock:
                self._ret = ret
                self._latest_frame = frame

            self._running = True
            self._thread = threading.Thread(
                target=self._capture_worker,
                daemon=True,
                name="parkit-CameraWorker",
            )
            self._thread.start()

        return True

    def _capture_worker(self) -> None:
        """Background thread continuously polling frames to eliminate network/MJPEG buffer latency."""
        while self._running:
            if self.cap is None or not self.cap.isOpened():
                time.sleep(0.01)
                continue

            ret, frame = self.cap.read()
            if ret and frame is not None:
                with self._lock:
                    self._ret = True
                    self._latest_frame = frame
            else:
                with self._lock:
                    self._ret = False
                time.sleep(0.005)

    def read(self) -> Tuple[bool, Optional[np.ndarray]]:
        """
        Read a frame from the camera.
        In threaded mode, immediately returns a copy of the freshest frame,
        completely bypassing any buffered backlog.
        """
        if self.cap is None or not self.cap.isOpened():
            return False, None

        if self.threaded:
            with self._lock:
                if not self._ret or self._latest_frame is None:
                    return False, None
                return True, self._latest_frame.copy()

        return read_frame(self.cap)

    def is_opened(self) -> bool:
        """Check if camera is currently opened."""
        return self.cap is not None and self.cap.isOpened()

    def release(self) -> None:
        """Release camera resources and safely stop the background thread."""
        self._running = False
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=1.0)
            self._thread = None

        if self.cap is not None:
            release_camera(self.cap)
            self.cap = None

        with self._lock:
            self._latest_frame = None
            self._ret = False

    def __enter__(self) -> "Camera":
        self.open()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.release()


def list_available_cameras(max_indices: int = 6) -> list:
    """
    Scan and return a list of available local camera indices and their properties.

    Args:
        max_indices: Number of camera indices to probe (default 6).

    Returns:
        list of dicts containing index, readable status, and resolution.
    """
    found = []
    for idx in range(max_indices):
        cap = cv2.VideoCapture(idx)
        if cap.isOpened():
            ret, _ = cap.read()
            w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            found.append({"index": idx, "readable": ret, "resolution": f"{w}x{h}"})
            cap.release()
    return found


if __name__ == "__main__":
    print("\nScanning available camera hardware on your system...")
    devices = list_available_cameras()
    if devices:
        print("\nDetected Cameras:")
        for dev in devices:
            print(f"  - Camera Index {dev['index']}: Accessible={dev['readable']}, Resolution={dev['resolution']}")
        print("\nTip: In vision/config.json, set 'camera_source' to the index matching your desired device.")
    else:
        print("\nNo local cameras detected.")
    
    cfg = load_config()
    print("\nCurrent config.json settings:")
    print(f"  camera_source : {cfg.get('camera_source')}")
    print(f"  stream_url    : {cfg.get('stream_url')}")


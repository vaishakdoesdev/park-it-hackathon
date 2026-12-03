"""
vision_service.py - Modular Camera and Computer Vision Service for Step 3.

Manages camera streaming, parking slot ROI extraction, resolution mismatch handling,
traditional OpenCV occupancy classification, and background thread execution.
"""

import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import cv2
import numpy as np

from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.schemas.vision import (
    CameraStatusResponse,
    SlotDetectionResult,
    VisionControlResponse,
    VisionDetectionsResponse,
)
from backend.app.services.parking_service import parking_service

# Import existing vision pipeline components (reusing working implementations)
try:
    from aruco_calibrator import ArucoPerspectiveCorrector
    from camera import Camera, load_config as load_cam_config
    from occupancy_detector import (
        DEFAULT_CONFIG as DEFAULT_OCCUPANCY_CONFIG,
        TemporalSlotFilter,
        compute_slot_occupancy,
        extract_slot_roi,
        load_occupancy_config,
        load_reference_image,
    )
except ImportError:
    from vision.aruco_calibrator import ArucoPerspectiveCorrector
    from vision.camera import Camera, load_config as load_cam_config
    from vision.occupancy_detector import (
        DEFAULT_CONFIG as DEFAULT_OCCUPANCY_CONFIG,
        TemporalSlotFilter,
        compute_slot_occupancy,
        extract_slot_roi,
        load_occupancy_config,
        load_reference_image,
    )


class VisionService:
    """
    Dedicated service for camera hardware streaming and parking occupancy analysis.
    Runs asynchronously in a background thread to prevent blocking FastAPI requests.
    """

    def __init__(self, references_dir: Optional[Union[str, Path]] = None):
        # Resolve references directory
        ref_path = Path(references_dir) if references_dir else Path(__file__).resolve().parent.parent.parent.parent / "vision" / "references"
        self.references_dir = ref_path
        self.references_dir.mkdir(parents=True, exist_ok=True)

        # Centralized occupancy detection configuration
        occ_config_file = Path(__file__).resolve().parent.parent.parent.parent / "vision" / "occupancy_config.json"
        self.occupancy_config = load_occupancy_config(occ_config_file)
        self.occupancy_config["references_dir"] = str(self.references_dir)

        # ArUco perspective corrector (aligns live camera frames to top-down calibrated coordinates)
        self._aruco_corrector = ArucoPerspectiveCorrector()

        # Temporal smoothing filter (prevents single-frame flicker between EMPTY/UNCERTAIN/OCCUPIED)
        win_size = int(self.occupancy_config.get("temporal_window_size", 10))
        stab_ratio = float(self.occupancy_config.get("temporal_stability_ratio", 0.70))
        self._temporal_filter = TemporalSlotFilter(window_size=win_size, stability_ratio=stab_ratio)

        # Thread management & state locks
        self._lock = threading.Lock()
        self._running: bool = False
        self._worker_thread: Optional[threading.Thread] = None
        self._camera: Optional[Camera] = None

        # Camera telemetry state
        self._connected: bool = False
        self._camera_id: str = settings.DEFAULT_CAMERA_ID
        self._actual_resolution: Optional[List[int]] = None
        self._last_frame_timestamp: Optional[str] = None
        self._last_frame_epoch: Optional[float] = None
        self._error_message: Optional[str] = "Vision worker stopped or camera stream unavailable"

        # Occupancy results store
        self._latest_detections: Dict[str, Dict[str, Any]] = {}
        self._last_evaluation_timestamp: Optional[str] = None
        self._reference_cache: Dict[str, np.ndarray] = {}
        self._latest_jpeg_frame: Optional[bytes] = None

        # Mismatch warning debouncing
        self._warned_resolution_mismatch: bool = False

        # Lifecycle and detection notification callback
        self._on_detection_callback: Optional[Any] = None

    def set_on_detection_callback(self, callback: Any) -> None:
        """Register a callback to be invoked whenever a frame is processed or worker state changes."""
        with self._lock:
            self._on_detection_callback = callback

    def get_latest_frame_jpeg(self) -> Optional[bytes]:
        """Return the latest camera frame encoded as JPEG bytes without opening a new camera."""
        with self._lock:
            return self._latest_jpeg_frame

    @property
    def is_worker_running(self) -> bool:
        """Check if background worker thread is active."""
        with self._lock:
            return self._running and self._worker_thread is not None and self._worker_thread.is_alive()

    @property
    def is_connected(self) -> bool:
        """Check if camera is currently connected and active."""
        with self._lock:
            return self._connected

    @property
    def last_frame_epoch(self) -> Optional[float]:
        """Return the epoch timestamp when the last frame was captured or ingested."""
        with self._lock:
            return self._last_frame_epoch

    @property
    def last_evaluation_timestamp(self) -> Optional[str]:
        """Return the ISO-8601 timestamp of the last vision evaluation."""
        with self._lock:
            return self._last_evaluation_timestamp

    def start_worker(self) -> Tuple[bool, str]:
        """
        Safely start the background vision processing worker thread.
        Does not crash if camera hardware is unavailable.
        """
        with self._lock:
            if self._running:
                return True, "Vision worker is already running"

            self._running = True
            self._worker_thread = threading.Thread(
                target=self._worker_loop,
                daemon=True,
                name="ParkitVisionWorker",
            )
            self._worker_thread.start()
            logger.info("Vision processing worker started in background thread.")
            return True, "Vision worker started successfully"

    def stop_worker(self, timeout: float = 2.0) -> Tuple[bool, str]:
        """
        Gracefully stop the background vision worker and release camera resources.
        """
        with self._lock:
            was_running = self._running
            self._running = False

        if was_running and self._worker_thread is not None and self._worker_thread.is_alive():
            self._worker_thread.join(timeout=timeout)
            self._worker_thread = None

        with self._lock:
            if self._camera is not None:
                try:
                    self._camera.release()
                except Exception as exc:
                    logger.warning("Error releasing camera during worker stop: %s", exc)
                self._camera = None

            self._connected = False
            self._actual_resolution = None
            self._last_frame_epoch = None
            self._error_message = "Vision worker stopped or camera stream unavailable"
            cb = self._on_detection_callback

        if cb is not None:
            try:
                cb(settings.DEFAULT_LOT_ID)
            except Exception as exc:
                logger.error("Error executing vision on_detection callback during worker stop: %s", exc)

        if was_running:
            logger.info("Vision processing worker stopped cleanly.")
            return True, "Vision worker stopped cleanly"
        return True, "Vision worker is not running"

    def is_running(self) -> bool:
        """Check if background worker thread is active."""
        with self._lock:
            return self._running and self._worker_thread is not None and self._worker_thread.is_alive()

    def get_camera_status(self) -> CameraStatusResponse:
        """
        Return the live camera connection status.
        Never falsely reports connected simply because config exists.
        """
        with self._lock:
            running = self._running and self._worker_thread is not None and self._worker_thread.is_alive()
            
            # Check frame freshness: if no frame in last 5 seconds, stream has stalled
            is_stalled = False
            if self._last_frame_epoch is not None and (time.time() - self._last_frame_epoch > 5.0):
                is_stalled = True

            is_external_active = self._connected and (self._last_frame_epoch is not None) and (not is_stalled)
            effective_connected = (running or is_external_active) and self._connected and not is_stalled
            effective_worker = running or is_external_active

            err = self._error_message
            if effective_worker and is_stalled and self._connected:
                err = "Camera stream stalled (no frames received in >5s)"
            elif not effective_connected and not err:
                err = "Camera is disconnected or vision worker is stopped"

            return CameraStatusResponse(
                connected=effective_connected,
                camera_id=self._camera_id,
                actual_resolution=self._actual_resolution if effective_connected else None,
                last_frame_timestamp=self._last_frame_timestamp,
                error_message=err if not effective_connected else None,
                worker_running=effective_worker,
            )

    def get_detections(self, lot_id: Optional[str] = None) -> VisionDetectionsResponse:
        """
        Retrieve the latest occupancy detection results for all calibrated slots.
        """
        target_lot_id = lot_id or settings.DEFAULT_LOT_ID

        # Load calibrated slots for this lot
        try:
            lot_detail = parking_service.get_lot(target_lot_id)
            configured_slots = lot_detail.slots
        except Exception as exc:
            logger.warning("Could not load slots for lot '%s': %s", target_lot_id, exc)
            configured_slots = []

        with self._lock:
            connected = self._connected and self._running
            eval_ts = self._last_evaluation_timestamp or datetime.now(timezone.utc).isoformat()
            detections_map = dict(self._latest_detections)

        slot_results: List[SlotDetectionResult] = []
        empty_count = 0
        occupied_count = 0
        uncertain_count = 0

        for slot in configured_slots:
            sid = slot.slot_id
            det = detections_map.get(sid)

            if det is not None:
                st = det.get("status", "UNCERTAIN")
                score = float(det.get("change_score", 0.0))
                conf = det.get("confidence")
                reason = det.get("reason", "")
                ts = det.get("last_updated", eval_ts)
            else:
                st = "UNCERTAIN"
                score = 0.0
                conf = None
                reason = "No camera frames evaluated yet"
                ts = eval_ts

            if st == "EMPTY":
                empty_count += 1
            elif st == "OCCUPIED":
                occupied_count += 1
            else:
                uncertain_count += 1

            slot_results.append(
                SlotDetectionResult(
                    slot_id=sid,
                    status=st,
                    change_score=round(max(0.0, min(1.0, score)), 4),
                    confidence=round(max(0.0, min(1.0, float(conf))), 4) if conf is not None else None,
                    reason=reason or None,
                    last_updated=ts,
                )
            )

        total = len(slot_results)
        avail_pct = round((empty_count / total) * 100.0, 2) if total > 0 else 0.0

        return VisionDetectionsResponse(
            lot_id=target_lot_id,
            parking_lot_id=target_lot_id,
            camera_id=self._camera_id,
            frame_resolution=self._actual_resolution,
            timestamp=eval_ts,
            camera_connected=connected,
            total_slots=total,
            empty_slots=empty_count,
            occupied_slots=occupied_count,
            uncertain_slots=uncertain_count,
            available_percentage=avail_pct,
            slots=slot_results,
        )

    def extract_slot_roi(
        self,
        frame: np.ndarray,
        points: Union[List[List[float]], List[List[int]]],
    ) -> Tuple[Optional[np.ndarray], Optional[np.ndarray], Tuple[int, int]]:
        """
        Extract bounding box ROI and binary mask for a 4-point polygon.
        Supports raw pixel coordinates or normalized [0..1] coordinates.
        """
        actual_h, actual_w = frame.shape[:2]
        is_norm = all(0.0 <= pt[0] <= 1.0 and 0.0 <= pt[1] <= 1.0 for pt in points)
        if is_norm:
            pts = [[int(round(pt[0] * actual_w)), int(round(pt[1] * actual_h))] for pt in points]
        else:
            pts = [[int(round(pt[0])), int(round(pt[1]))] for pt in points]
        return extract_slot_roi(frame, pts)

    def process_frame(self, frame: np.ndarray, lot_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Process a single OpenCV camera frame against calibrated parking polygons.
        Extracts regions, handles resolution mismatch, and computes occupancy.

        Returns:
            dict of {slot_id: {status, change_score, confidence, reason}}
        """
        # Apply ArUco perspective correction so live frames match warped calibration coordinates
        if self._aruco_corrector is not None:
            warped, _ = self._aruco_corrector.process_frame(frame)
            if warped is not None:
                frame = warped

        target_lot_id = lot_id or settings.DEFAULT_LOT_ID
        actual_h, actual_w = frame.shape[:2]
        now_ts = datetime.now(timezone.utc).isoformat()
        now_epoch = time.time()

        # Load calibrated lot details
        lot_detail = parking_service.get_lot(target_lot_id)
        configured_slots = lot_detail.slots
        calib_res = lot_detail.frame_resolution or [actual_w, actual_h]
        calib_w, calib_h = int(calib_res[0]), int(calib_res[1])

        # Detect and handle resolution mismatch safely
        resolution_mismatch = (actual_w != calib_w) or (actual_h != calib_h)
        if resolution_mismatch and not self._warned_resolution_mismatch:
            logger.warning(
                "Resolution mismatch detected: Camera stream is %dx%d, but calibration is %dx%d. "
                "Rescaling coordinates dynamically from normalized points.",
                actual_w, actual_h, calib_w, calib_h,
            )
            self._warned_resolution_mismatch = True

        new_detections: Dict[str, Dict[str, Any]] = {}

        for slot in configured_slots:
            sid = slot.slot_id

            # If resolution matches, use raw points; if mismatch, compute from normalized points
            if not resolution_mismatch:
                pts = [[int(round(p[0])), int(round(p[1]))] for p in slot.points]
            else:
                pts = [
                    [int(round(np_pt[0] * actual_w)), int(round(np_pt[1] * actual_h))]
                    for np_pt in slot.normalized_points
                ]

            # 1. Extract slot ROI and polygon mask
            roi, mask, _ = extract_slot_roi(frame, pts)
            if roi is None or mask is None:
                new_detections[sid] = {
                    "status": "UNCERTAIN",
                    "change_score": 0.0,
                    "confidence": None,
                    "reason": "Slot polygon out of frame bounds",
                    "last_updated": now_ts,
                }
                continue

            # 2. Load empty reference image (cache checked first)
            ref_roi = self._reference_cache.get(sid)
            if ref_roi is None:
                ref_roi = load_reference_image(sid, self.references_dir)
                if ref_roi is not None:
                    self._reference_cache[sid] = ref_roi

            if ref_roi is None:
                new_detections[sid] = {
                    "status": "UNCERTAIN",
                    "change_score": 0.0,
                    "confidence": None,
                    "reason": "Missing empty reference image in references/",
                    "last_updated": now_ts,
                }
                continue

            # 3. Traditional CV occupancy comparison + temporal smoothing
            res = compute_slot_occupancy(roi, ref_roi, mask, self.occupancy_config)
            raw_st = res.get("state", "UNCERTAIN")
            raw_score = float(res.get("change_score", 0.0))
            st, score = self._temporal_filter.update(sid, raw_st, raw_score)
            if st == "UNCERTAIN":
                st = "EMPTY"

            # Heuristic confidence calculation
            empty_th = float(self.occupancy_config.get("empty_threshold", 0.12))
            occ_th = float(self.occupancy_config.get("occupied_threshold", 0.28))
            if st == "EMPTY":
                conf = max(0.5, 1.0 - (score / empty_th) * 0.4) if empty_th > 0 else 0.8
            elif st == "OCCUPIED":
                conf = min(0.99, 0.6 + ((score - occ_th) / (1.0 - occ_th)) * 0.39) if occ_th < 1.0 else 0.8
            else:
                conf = 0.50

            new_detections[sid] = {
                "status": st,
                "change_score": score,
                "confidence": conf,
                "reason": res.get("reason", ""),
                "last_updated": now_ts,
            }

        # Encode latest frame to JPEG for authenticated admin live feed (non-blocking)
        jpeg_bytes: Optional[bytes] = None
        try:
            ok, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
            if ok:
                jpeg_bytes = buf.tobytes()
        except Exception:
            jpeg_bytes = None

        # Update service telemetry state
        with self._lock:
            self._connected = True
            self._actual_resolution = [actual_w, actual_h]
            self._last_frame_timestamp = now_ts
            self._last_frame_epoch = now_epoch
            self._error_message = None
            self._latest_detections.update(new_detections)
            self._last_evaluation_timestamp = now_ts
            if jpeg_bytes is not None:
                self._latest_jpeg_frame = jpeg_bytes
            cb = self._on_detection_callback

        if cb is not None:
            try:
                cb(target_lot_id)
            except Exception as exc:
                logger.error("Error executing vision on_detection callback: %s", exc)

        return new_detections

    def ingest_external_detection(
        self,
        slot_results: Union[Dict[str, Any], List[Dict[str, Any]]],
        camera_id: Optional[str] = None,
        frame_resolution: Optional[List[int]] = None,
    ) -> None:
        """
        Allows external standalone visualizer processes to push detections
        without competing for the camera device.
        """
        now_ts = datetime.now(timezone.utc).isoformat()
        now_epoch = time.time()

        parsed: Dict[str, Dict[str, Any]] = {}
        if isinstance(slot_results, list):
            items = [(s.get("slot_id") or s.get("id"), s) for s in slot_results if isinstance(s, dict)]
        else:
            items = list(slot_results.items())

        for sid, val in items:
            if not sid:
                continue
            if isinstance(val, dict):
                st = str(val.get("status") or val.get("state") or "UNCERTAIN").upper()
                score = float(val.get("change_score", 0.0))
                conf = val.get("confidence")
                reason = val.get("reason", "")
            else:
                st = str(getattr(val, "status", getattr(val, "state", "UNCERTAIN"))).upper()
                score = float(getattr(val, "change_score", 0.0))
                conf = getattr(val, "confidence", None)
                reason = getattr(val, "reason", "")

            parsed[str(sid)] = {
                "status": st,
                "change_score": score,
                "confidence": float(conf) if conf is not None else None,
                "reason": reason,
                "last_updated": now_ts,
            }

        with self._lock:
            self._connected = True
            if camera_id:
                self._camera_id = camera_id
            if frame_resolution:
                self._actual_resolution = frame_resolution
            self._last_frame_timestamp = now_ts
            self._last_frame_epoch = now_epoch
            self._error_message = None
            self._latest_detections.update(parsed)
            self._last_evaluation_timestamp = now_ts

            parsed[sid] = {
                "status": st,
                "change_score": score,
                "confidence": float(conf) if conf is not None else None,
                "reason": reason,
                "last_updated": now_ts,
            }

        with self._lock:
            self._connected = True
            if camera_id:
                self._camera_id = camera_id
            if frame_resolution:
                self._actual_resolution = frame_resolution
            self._last_frame_timestamp = now_ts
            self._last_frame_epoch = now_epoch
            self._error_message = None
            self._latest_detections.update(parsed)
            self._last_evaluation_timestamp = now_ts

    def _worker_loop(self) -> None:
        """
        Continuously captures frames from Camera and processes parking regions.
        """
        logger.info("Initializing camera for vision worker...")
        self._camera = Camera()

        # Attempt initial camera connection
        opened = False
        try:
            opened = self._camera.open()
        except Exception as exc:
            logger.error("Camera open exception: %s", exc)

        with self._lock:
            if opened and self._camera.is_opened():
                self._connected = True
                self._error_message = None
                logger.info("Camera connected successfully in vision worker.")
            else:
                self._connected = False
                self._error_message = "Failed to open camera device or network stream"
                logger.warning("Camera could not be opened. Worker will retry connection in loop.")

        last_retry_time = 0.0

        while True:
            with self._lock:
                if not self._running:
                    break

            # Handle reconnection if camera not open
            if self._camera is None or not self._camera.is_opened():
                now = time.time()
                if now - last_retry_time >= 3.0:
                    last_retry_time = now
                    try:
                        if self._camera is None:
                            self._camera = Camera()
                        if self._camera.open():
                            with self._lock:
                                self._connected = True
                                self._error_message = None
                            logger.info("Camera reconnected successfully.")
                    except Exception as exc:
                        with self._lock:
                            self._connected = False
                            self._error_message = f"Camera retry error: {exc}"
                time.sleep(0.1)
                continue

            # Read frame from camera
            try:
                ret, frame = self._camera.read()
            except Exception as exc:
                ret, frame = False, None
                with self._lock:
                    self._connected = False
                    self._error_message = f"Frame read exception: {exc}"

            if not ret or frame is None:
                with self._lock:
                    self._connected = False
                    self._error_message = "Camera disconnected or failed frame acquisition"
                time.sleep(0.05)
                continue

            # Process frame
            try:
                self.process_frame(frame)
            except Exception as exc:
                logger.error("Error processing camera frame: %s", exc)
                with self._lock:
                    self._error_message = f"Processing error: {exc}"

            # Small sleep to cap CPU usage at ~30 FPS
            time.sleep(0.03)

        # Teardown camera on exit
        if self._camera is not None:
            try:
                self._camera.release()
            except Exception:
                pass
            self._camera = None


# Global singleton instance
vision_service = VisionService()

"""
backend_client.py - Non-blocking HTTP Communication Client for PARKLINK Step 7.

Maintains asynchronous, background communication with the FastAPI backend:
  - Transmits structured occupancy JSON payloads without blocking OpenCV capture/render loops.
  - State-change detection: sends updates immediately when any slot's status changes.
  - Periodic heartbeat: sends updates every N seconds even if states remain unchanged.
  - Handles server offline / connection failures gracefully with backoff and error logging.
  - Auto-recovers when backend comes back online.
"""

import logging
import os
import queue
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Tuple, Union

import requests

try:
    from schemas import DetectionPayload, build_detection_payload, validate_payload_dict
    from camera import load_config
except ImportError:
    from vision.schemas import DetectionPayload, build_detection_payload, validate_payload_dict
    from vision.camera import load_config

logger = logging.getLogger("parklink.client")


class BackendClient:
    """
    Non-blocking, thread-safe client for transmitting parking occupancy
    data to the PARKLINK FastAPI backend.
    """

    def __init__(
        self,
        base_url: Optional[str] = None,
        parking_lot_id: Optional[str] = None,
        camera_id: Optional[str] = None,
        heartbeat_interval: float = 5.0,
        timeout: float = 2.0,
        config_path: Optional[Union[str, Path]] = None,
    ):
        config = load_config(config_path)

        # 1. Base URL: env var > argument > config.json > default
        env_url = os.environ.get("PARKLINK_BACKEND_URL")
        self.base_url = (
            env_url
            or base_url
            or config.get("backend_url")
            or "http://127.0.0.1:8000"
        ).rstrip("/")

        # 2. Lot & Camera identifiers
        self.parking_lot_id = (
            os.environ.get("PARKLINK_LOT_ID")
            or parking_lot_id
            or config.get("parking_lot_id")
            or "LOT_001"
        )
        self.camera_id = (
            os.environ.get("PARKLINK_CAMERA_ID")
            or camera_id
            or config.get("camera_id")
            or "CAM_01"
        )

        self.heartbeat_interval = float(
            config.get("backend_heartbeat_seconds", heartbeat_interval)
        )
        self.timeout = float(timeout)

        # Detection endpoints
        self.ingest_endpoint = (
            os.environ.get("PARKLINK_INGEST_ENDPOINT")
            or config.get("ingest_endpoint")
            or f"{self.base_url}/api/detections"
        )
        self.health_endpoint = (
            os.environ.get("PARKLINK_HEALTH_ENDPOINT")
            or config.get("health_endpoint")
            or f"{self.base_url}/api/system/health"
        )

        # Worker thread and queue
        self._queue: queue.Queue = queue.Queue(maxsize=10)
        self._running: bool = False
        self._thread: Optional[threading.Thread] = None

        # State tracking for deduplication & heartbeat
        self._lock = threading.Lock()
        self._last_sent_states: Dict[str, str] = {}
        self._last_sent_time: float = 0.0

        # Telemetry & status
        self.is_connected: bool = False
        self.last_success_time: Optional[float] = None
        self.last_attempt_time: Optional[float] = None
        self.last_error: Optional[str] = None
        self.total_transmissions: int = 0
        self.failed_transmissions: int = 0
        self._last_warn_time: float = 0.0

    def start(self) -> None:
        """Start the background transmission worker thread."""
        if self._running:
            return

        self._running = True
        self._thread = threading.Thread(
            target=self._worker_loop,
            daemon=True,
            name="ParklinkBackendWorker",
        )
        self._thread.start()
        logger.info(
            "BackendClient started. Target: %s (Lot: %s, Heartbeat: %.1fs)",
            self.ingest_endpoint,
            self.parking_lot_id,
            self.heartbeat_interval,
        )

    def stop(self, timeout: float = 1.0) -> None:
        """Gracefully stop the background worker thread."""
        self._running = False
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=timeout)
            self._thread = None
        logger.info("BackendClient stopped.")

    def check_health(self) -> bool:
        """Perform a synchronous health check probe against the backend."""
        try:
            resp = requests.get(self.health_endpoint, timeout=self.timeout)
            if resp.status_code == 200:
                self.is_connected = True
                return True
        except Exception:
            pass
        self.is_connected = False
        return False

    def update_occupancy(
        self,
        slot_results: Dict[str, Any],
        force: bool = False,
    ) -> bool:
        """
        Evaluate current slot occupancy results and enqueue an update
        if a slot state has changed or heartbeat interval has elapsed.

        Non-blocking: returns in microseconds without waiting for HTTP request.

        Args:
            slot_results: Dictionary mapping slot IDs to SlotDetectionResult or dict.
            force: If True, bypass deduplication and enqueue immediately.

        Returns:
            bool: True if payload was queued, False if skipped as duplicate.
        """
        if not slot_results:
            return False

        # Extract current statuses for delta detection
        current_states: Dict[str, str] = {}
        for sid, res in slot_results.items():
            if hasattr(res, "status"):
                current_states[sid] = str(res.status)
            elif isinstance(res, dict):
                current_states[sid] = str(res.get("status", "UNCERTAIN"))
            else:
                current_states[sid] = "UNCERTAIN"

        now = time.time()
        states_changed = current_states != self._last_sent_states
        heartbeat_due = (now - self._last_sent_time) >= self.heartbeat_interval

        if not force and not states_changed and not heartbeat_due:
            # Duplicate / no change and heartbeat not due yet
            return False

        # Build validated payload
        try:
            payload = build_detection_payload(
                slot_results=slot_results,
                parking_lot_id=self.parking_lot_id,
                camera_id=self.camera_id,
            )
        except Exception as exc:
            logger.error("Failed to build detection payload: %s", exc)
            return False

        # Update cache tracking
        self._last_sent_states = dict(current_states)
        self._last_sent_time = now

        # Enqueue with drop-oldest strategy if queue is full
        try:
            self._queue.put_nowait(payload)
            return True
        except queue.Full:
            try:
                # Discard stale un-transmitted frame
                self._queue.get_nowait()
            except queue.Empty:
                pass
            self._queue.put_nowait(payload)
            return True

    def _worker_loop(self) -> None:
        """Background worker thread continuously draining and sending payloads."""
        session = requests.Session()

        while self._running:
            try:
                payload: DetectionPayload = self._queue.get(timeout=0.2)
            except queue.Empty:
                continue

            self._transmit(session, payload)
            self._queue.task_done()

        session.close()

    def _transmit(self, session: requests.Session, payload: DetectionPayload) -> bool:
        """Execute HTTP POST with response validation and error handling."""
        self.last_attempt_time = time.time()
        data = payload.model_dump()

        try:
            resp = session.post(
                self.ingest_endpoint,
                json=data,
                headers={"Content-Type": "application/json"},
                timeout=self.timeout,
            )

            if resp.status_code in (200, 201):
                was_disconnected = not self.is_connected
                self.is_connected = True
                self.last_success_time = time.time()
                self.last_error = None
                self.total_transmissions += 1

                if was_disconnected:
                    logger.info("Connection established with PARKLINK backend at %s", self.base_url)

                return True
            else:
                self.failed_transmissions += 1
                self.is_connected = False
                err_msg = f"HTTP {resp.status_code}: {resp.text[:100]}"
                self.last_error = err_msg
                self._log_warning(f"Backend rejected payload: {err_msg}")
                return False

        except requests.exceptions.RequestException as exc:
            self.failed_transmissions += 1
            self.is_connected = False
            self.last_error = str(exc)
            self._log_warning(f"Backend transmission error ({self.base_url}): {exc}")
            return False

    def _log_warning(self, msg: str) -> None:
        """Rate-limit repetitive failure logs to once every 5 seconds."""
        now = time.time()
        if now - self._last_warn_time >= 5.0:
            self._last_warn_time = now
            logger.warning(msg)

    def get_status_summary(self) -> Dict[str, Any]:
        """Return diagnostic status summary for UI overlays and telemetry."""
        return {
            "connected": self.is_connected,
            "target_url": self.ingest_endpoint,
            "lot_id": self.parking_lot_id,
            "total_sent": self.total_transmissions,
            "failed_sent": self.failed_transmissions,
            "last_success": self.last_success_time,
            "last_error": self.last_error,
        }

    def __enter__(self) -> "BackendClient":
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.stop()

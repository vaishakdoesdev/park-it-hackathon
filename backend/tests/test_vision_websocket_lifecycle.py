"""
test_vision_websocket_lifecycle.py - Tests for Vision Service & WebSocket Lifecycle Decoupling.

Verifies:
  1. WebSocket connects before camera startup.
  2. Initial snapshot reports UNKNOWN and UNCERTAIN bays when vision is stopped.
  3. Starting vision produces live updates (LIVE status, calibrated bay metrics).
  4. Stopping vision does not disconnect WebSocket clients (keeps connection open and reports UNKNOWN).
  5. Restarting vision resumes live updates.
  6. Multiple WebSocket clients work simultaneously throughout the lifecycle.
"""

import asyncio
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.main import app
from backend.app.services.availability_service import availability_service
from backend.app.services.parking_service import parking_service
from backend.app.services.vision_service import vision_service
from backend.app.services.websocket_manager import connection_manager


class TestVisionWebSocketLifecycle(unittest.TestCase):
    """Test suite decoupling WebSocket connectivity from camera/vision lifecycle."""

    def setUp(self):
        self.client = TestClient(app)
        self.lot_id = "LOT_001"

        # Ensure vision worker is completely stopped before test
        vision_service.stop_worker()
        # Reset last state signature
        connection_manager._last_state_signature.pop(self.lot_id, None)

    def tearDown(self):
        vision_service.stop_worker()
        connection_manager._last_state_signature.pop(self.lot_id, None)

    def _get_ingest_payload(self, p1_status="EMPTY", p2_status="EMPTY"):
        slots = []
        for s in parking_service.get_slots(self.lot_id):
            status = p1_status if s.id == "P1" else (p2_status if s.id == "P2" else "EMPTY")
            change_score = 0.85 if status == "OCCUPIED" else 0.02
            confidence = 0.98 if status == "OCCUPIED" else 0.95
            slots.append({
                "slot_id": s.id,
                "status": status,
                "change_score": change_score,
                "confidence": confidence,
            })
        return {
            "lot_id": self.lot_id,
            "camera_id": "CAM_01",
            "camera_connected": True,
            "slots": slots,
        }

    # -------------------------------------------------------------------------
    # TEST 1: WebSocket connects before camera startup
    # -------------------------------------------------------------------------
    def test_01_websocket_connects_before_camera_starts(self):
        """Verify client can connect to WebSocket when camera/vision worker is stopped."""
        self.assertFalse(vision_service.is_worker_running)
        self.assertFalse(vision_service.is_connected)

        with self.client.websocket_connect(f"/ws/parking/{self.lot_id}") as ws:
            self.assertTrue(connection_manager.has_connections(self.lot_id))
            self.assertEqual(connection_manager.get_subscriber_count(self.lot_id), 1)

    # -------------------------------------------------------------------------
    # TEST 2: Initial snapshot reports UNKNOWN when vision is stopped
    # -------------------------------------------------------------------------
    def test_02_initial_snapshot_reports_unknown_when_vision_stopped(self):
        """Verify initial snapshot reports availability_status UNKNOWN and bays UNCERTAIN."""
        self.assertFalse(vision_service.is_worker_running)
        total_slots = len(parking_service.get_slots(self.lot_id))

        with self.client.websocket_connect(f"/ws/parking/{self.lot_id}") as ws:
            data = ws.receive_json()

            self.assertEqual(data["lot_id"], self.lot_id)
            self.assertEqual(data["availability_status"], "UNKNOWN")
            self.assertEqual(data["camera_connected"], False)
            self.assertEqual(data["worker_running"], False)
            self.assertEqual(data["total_slots"], total_slots)
            self.assertEqual(data["uncertain_slots"], total_slots)
            self.assertEqual(data["available_slots"], 0)
            self.assertEqual(data["occupied_slots"], 0)

            # All calibrated slots must be present but reported as UNCERTAIN
            slot_statuses = {s["slot_id"]: s["status"] for s in data["slots"]}
            self.assertEqual(slot_statuses["P1"], "UNCERTAIN")
            self.assertEqual(slot_statuses["P2"], "UNCERTAIN")
            self.assertFalse(data["slots"][0]["available"])
            self.assertFalse(data["slots"][1]["available"])

    # -------------------------------------------------------------------------
    # TEST 3: Starting vision produces live updates over WebSocket
    # -------------------------------------------------------------------------
    def test_03_starting_vision_produces_live_updates(self):
        """Verify that ingesting vision detections transitions stream to LIVE and broadcasts."""
        total_slots = len(parking_service.get_slots(self.lot_id))
        with self.client.websocket_connect(f"/ws/parking/{self.lot_id}") as ws:
            # 1. Initial snapshot (UNKNOWN)
            initial = ws.receive_json()
            self.assertEqual(initial["availability_status"], "UNKNOWN")

            # 2. Start vision by ingesting detections (all bays EMPTY)
            ingest_payload = self._get_ingest_payload("EMPTY", "EMPTY")
            res = self.client.post("/api/vision/ingest", json=ingest_payload)
            self.assertEqual(res.status_code, 200)

            # 3. Client receives LIVE broadcast
            update = ws.receive_json()
            self.assertEqual(update["availability_status"], "LIVE")
            self.assertEqual(update["available_slots"], total_slots)
            self.assertEqual(update["occupied_slots"], 0)
            self.assertEqual(update["uncertain_slots"], 0)
            self.assertEqual(update["availability_percentage"], 100.0)

    # -------------------------------------------------------------------------
    # TEST 4: Stopping vision does not disconnect WebSocket clients
    # -------------------------------------------------------------------------
    def test_04_stopping_vision_does_not_disconnect_client(self):
        """Verify POST /api/vision/stop broadcasts UNKNOWN while keeping socket open."""
        # Baseline with active ingest
        ingest_payload = self._get_ingest_payload("EMPTY", "EMPTY")
        self.client.post("/api/vision/ingest", json=ingest_payload)

        with self.client.websocket_connect(f"/ws/parking/{self.lot_id}") as ws:
            initial = ws.receive_json()
            self.assertEqual(initial["availability_status"], "LIVE")

            # Execute /api/vision/stop
            res = self.client.post("/api/vision/stop")
            self.assertEqual(res.status_code, 200)

            # WebSocket client receives UNKNOWN broadcast
            update = ws.receive_json()
            self.assertEqual(update["availability_status"], "UNKNOWN")

            # Socket remains fully functional: ping/pong works
            ws.send_text("ping")
            self.assertEqual(ws.receive_text(), "pong")

            # ConnectionManager still tracks the client
            self.assertTrue(connection_manager.has_connections(self.lot_id))

    # -------------------------------------------------------------------------
    # TEST 5: Restarting vision resumes live updates
    # -------------------------------------------------------------------------
    def test_05_restarting_vision_resumes_live_updates(self):
        """Verify start -> stop -> restart full lifecycle keeps socket alive and resumes LIVE."""
        total_slots = len(parking_service.get_slots(self.lot_id))
        with self.client.websocket_connect(f"/ws/parking/{self.lot_id}") as ws:
            # 1. Initial snapshot (UNKNOWN)
            ws.receive_json()

            # 2. Start vision
            self.client.post("/api/vision/ingest", json=self._get_ingest_payload("EMPTY", "EMPTY"))
            live_1 = ws.receive_json()
            self.assertEqual(live_1["availability_status"], "LIVE")

            # 3. Stop vision
            self.client.post("/api/vision/stop")
            stoppped = ws.receive_json()
            self.assertEqual(stoppped["availability_status"], "UNKNOWN")

            # 4. Restart vision (with vehicle parked in P1)
            self.client.post("/api/vision/ingest", json=self._get_ingest_payload("OCCUPIED", "EMPTY"))
            live_2 = ws.receive_json()
            self.assertEqual(live_2["availability_status"], "LIVE")
            self.assertEqual(live_2["occupied_slots"], 1)
            self.assertEqual(live_2["available_slots"], total_slots - 1)

    # -------------------------------------------------------------------------
    # TEST 6: Multiple WebSocket clients work simultaneously
    # -------------------------------------------------------------------------
    def test_06_multiple_clients_work_simultaneously_across_lifecycle(self):
        """Verify multiple connected clients all receive start/stop lifecycle broadcasts."""
        with self.client.websocket_connect(f"/ws/parking/{self.lot_id}") as ws1:
            ws1.receive_json()

            with self.client.websocket_connect(f"/ws/parking/{self.lot_id}") as ws2:
                ws2.receive_json()

                self.assertEqual(connection_manager.get_subscriber_count(self.lot_id), 2)

                # Start vision
                self.client.post("/api/vision/ingest", json=self._get_ingest_payload("EMPTY", "EMPTY"))
                self.assertEqual(ws1.receive_json()["availability_status"], "LIVE")
                self.assertEqual(ws2.receive_json()["availability_status"], "LIVE")

                # Stop vision
                self.client.post("/api/vision/stop")
                self.assertEqual(ws1.receive_json()["availability_status"], "UNKNOWN")
                self.assertEqual(ws2.receive_json()["availability_status"], "UNKNOWN")

                # Both sockets remain connected and responsive
                ws1.send_text("ping")
                self.assertEqual(ws1.receive_text(), "pong")
                ws2.send_text("ping")
                self.assertEqual(ws2.receive_text(), "pong")


if __name__ == "__main__":
    unittest.main()

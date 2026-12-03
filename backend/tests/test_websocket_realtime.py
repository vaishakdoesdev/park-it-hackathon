"""
test_websocket_realtime.py - Comprehensive Unit & Integration Tests for Real-Time Updates (Step 6).

Covers all 10 verification scenarios:
  1. WebSocket connection establishment (/ws/parking/LOT_001)
  2. Immediate initial availability snapshot reception upon connection
  3. Live availability update broadcast when slot status changes (EMPTY -> OCCUPIED)
  4. Multiple connected clients receiving simultaneous broadcasts
  5. Client disconnection cleanup (unregistered from ConnectionManager)
  6. Invalid parking lot ID rejection (code 1008 and error message)
  7. Reconnection after disconnection
  8. No unnecessary broadcasts when availability state remains unchanged
  9. UNKNOWN availability status broadcast when stream stalls/disconnects
  10. Client ping/pong heartbeat handling
"""

import asyncio
import sys
import time
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.main import app
from backend.app.services.availability_service import availability_service
from backend.app.services.parking_service import parking_service
from backend.app.services.vision_service import vision_service
from backend.app.services.websocket_manager import connection_manager


class TestWebSocketRealtime(unittest.TestCase):
    """Test suite for Step 6 real-time WebSocket communication."""

    def setUp(self):
        self.client = TestClient(app)
        self.lot_id = "LOT_001"

        # Reset vision service to clean state for LOT_001 (both slots EMPTY, fresh timestamp)
        self._reset_vision_service_for_lot(self.lot_id)

    def tearDown(self):
        self._reset_vision_service_for_lot(self.lot_id)

    def _reset_vision_service_for_lot(self, lot_id: str):
        """Set up clean baseline detections for all slots: all EMPTY."""
        all_slots = {
            s.id: {
                "slot_id": s.id,
                "status": "EMPTY",
                "change_score": 0.02,
                "confidence": 0.95,
                "reason": "Test baseline empty",
            }
            for s in parking_service.get_slots(lot_id)
        }
        vision_service.ingest_external_detection(
            slot_results=all_slots,
            camera_id="CAM_01",
            frame_resolution=[1280, 720],
        )
        # Clear last state signature in connection_manager
        connection_manager._last_state_signature.pop(lot_id, None)

    # -------------------------------------------------------------------------
    # TEST 1: WebSocket connection establishment
    # -------------------------------------------------------------------------
    def test_01_websocket_connection_establishment(self):
        """Verify successful WebSocket handshake at /ws/parking/LOT_001."""
        with self.client.websocket_connect(f"/ws/parking/{self.lot_id}") as ws:
            # Client should be registered in connection manager
            self.assertTrue(connection_manager.has_connections(self.lot_id))
            self.assertGreaterEqual(connection_manager.get_subscriber_count(self.lot_id), 1)

    # -------------------------------------------------------------------------
    # TEST 2: Immediate initial availability snapshot reception
    # -------------------------------------------------------------------------
    def test_02_immediate_initial_snapshot_received(self):
        """Verify initial availability snapshot is transmitted immediately upon connection."""
        total_slots = len(parking_service.get_slots(self.lot_id))
        with self.client.websocket_connect(f"/ws/parking/{self.lot_id}") as ws:
            data = ws.receive_json()

            self.assertEqual(data["lot_id"], self.lot_id)
            self.assertEqual(data["total_slots"], total_slots)
            self.assertEqual(data["available_slots"], total_slots)
            self.assertEqual(data["occupied_slots"], 0)
            self.assertEqual(data["availability_status"], "LIVE")
            self.assertEqual(data["availability_percentage"], 100.0)
            self.assertEqual(data["occupancy_percentage"], 0.0)
            self.assertIn("slots", data)
            self.assertEqual(len(data["slots"]), total_slots)

            slot_ids = [s["slot_id"] for s in data["slots"]]
            self.assertIn("P1", slot_ids)
            self.assertIn("P2", slot_ids)

    # -------------------------------------------------------------------------
    # TEST 3: Live update broadcast when slot status changes (EMPTY -> OCCUPIED)
    # -------------------------------------------------------------------------
    def test_03_live_update_broadcast_on_occupancy_change(self):
        """Verify live update message is sent when slot P1 becomes OCCUPIED."""
        total_slots = len(parking_service.get_slots(self.lot_id))
        with self.client.websocket_connect(f"/ws/parking/{self.lot_id}") as ws:
            # Consume initial snapshot
            initial = ws.receive_json()
            self.assertEqual(initial["available_slots"], total_slots)

            # Post through ingest endpoint (which triggers check_and_broadcast_lot)
            slots_list = [
                {
                    "slot_id": s.id,
                    "status": "OCCUPIED" if s.id == "P1" else "EMPTY",
                    "change_score": 0.85 if s.id == "P1" else 0.03,
                    "confidence": 0.98 if s.id == "P1" else 0.92,
                    "reason": "Vehicle parked in bay 1" if s.id == "P1" else "Bay empty",
                }
                for s in parking_service.get_slots(self.lot_id)
            ]
            ingest_payload = {
                "lot_id": self.lot_id,
                "camera_id": "CAM_01",
                "camera_connected": True,
                "slots": slots_list,
            }
            res = self.client.post("/api/vision/ingest", json=ingest_payload)
            self.assertEqual(res.status_code, 200)

            # Receive the broadcasted update
            update = ws.receive_json()
            self.assertEqual(update["lot_id"], self.lot_id)
            self.assertEqual(update["available_slots"], total_slots - 1)
            self.assertEqual(update["occupied_slots"], 1)
            expected_occ_pct = round((1.0 / total_slots) * 100.0, 2)
            self.assertEqual(update["occupancy_percentage"], expected_occ_pct)

            p1_slot = next(s for s in update["slots"] if s["slot_id"] == "P1")
            self.assertEqual(p1_slot["status"], "OCCUPIED")
            self.assertFalse(p1_slot["available"])

    # -------------------------------------------------------------------------
    # TEST 4: Multiple connected clients receiving simultaneous broadcasts
    # -------------------------------------------------------------------------
    def test_04_multiple_connected_clients_receive_broadcasts(self):
        """Verify multiple connected WebSocket clients all receive the broadcast."""
        total_slots = len(parking_service.get_slots(self.lot_id))
        with self.client.websocket_connect(f"/ws/parking/{self.lot_id}") as ws1:
            ws1.receive_json()  # initial snapshot client 1

            with self.client.websocket_connect(f"/ws/parking/{self.lot_id}") as ws2:
                ws2.receive_json()  # initial snapshot client 2

                self.assertEqual(connection_manager.get_subscriber_count(self.lot_id), 2)

                # Ingest state change (all slots OCCUPIED)
                all_occ_slots = [
                    {
                        "slot_id": s.id,
                        "status": "OCCUPIED",
                        "change_score": 0.85,
                        "confidence": 0.98,
                    }
                    for s in parking_service.get_slots(self.lot_id)
                ]
                ingest_payload = {
                    "lot_id": self.lot_id,
                    "camera_id": "CAM_01",
                    "camera_connected": True,
                    "slots": all_occ_slots,
                }
                res = self.client.post("/api/vision/ingest", json=ingest_payload)
                self.assertEqual(res.status_code, 200)

                # Both clients receive the update
                update1 = ws1.receive_json()
                update2 = ws2.receive_json()

                self.assertEqual(update1["available_slots"], 0)
                self.assertEqual(update1["occupied_slots"], total_slots)
                self.assertEqual(update1["occupancy_percentage"], 100.0)

                self.assertEqual(update2["available_slots"], 0)
                self.assertEqual(update2["occupied_slots"], total_slots)
                self.assertEqual(update2["occupancy_percentage"], 100.0)

    # -------------------------------------------------------------------------
    # TEST 5: Client disconnection cleanup
    # -------------------------------------------------------------------------
    def test_05_client_disconnection_cleanup(self):
        """Verify connection manager cleans up unregistered clients upon exit."""
        initial_count = connection_manager.get_subscriber_count(self.lot_id)
        self.assertEqual(initial_count, 0)

        with self.client.websocket_connect(f"/ws/parking/{self.lot_id}") as ws:
            ws.receive_json()
            self.assertEqual(connection_manager.get_subscriber_count(self.lot_id), 1)

        # After exiting context, subscriber count must return to 0
        self.assertEqual(connection_manager.get_subscriber_count(self.lot_id), 0)
        self.assertFalse(connection_manager.has_connections(self.lot_id))

    # -------------------------------------------------------------------------
    # TEST 6: Invalid parking lot ID rejected with code 1008
    # -------------------------------------------------------------------------
    def test_06_invalid_parking_lot_rejected(self):
        """Verify connection to non-existent lot returns error and closes with 1008."""
        invalid_lot = "LOT_DOES_NOT_EXIST"
        with self.client.websocket_connect(f"/ws/parking/{invalid_lot}") as ws:
            err_data = ws.receive_json()
            self.assertEqual(err_data["error"], "not_found")
            self.assertIn(invalid_lot, err_data["message"])

            # Next receive should raise WebSocketDisconnect with code 1008
            with self.assertRaises(WebSocketDisconnect) as ctx:
                ws.receive_json()
            self.assertEqual(ctx.exception.code, 1008)

    # -------------------------------------------------------------------------
    # TEST 7: Reconnection after disconnection
    # -------------------------------------------------------------------------
    def test_07_reconnection_after_disconnection(self):
        """Verify client can disconnect and cleanly reconnect."""
        # First connection
        with self.client.websocket_connect(f"/ws/parking/{self.lot_id}") as ws1:
            data1 = ws1.receive_json()
            self.assertEqual(data1["lot_id"], self.lot_id)

        self.assertEqual(connection_manager.get_subscriber_count(self.lot_id), 0)

        # Reconnect
        with self.client.websocket_connect(f"/ws/parking/{self.lot_id}") as ws2:
            data2 = ws2.receive_json()
            self.assertEqual(data2["lot_id"], self.lot_id)
            self.assertEqual(connection_manager.get_subscriber_count(self.lot_id), 1)

        self.assertEqual(connection_manager.get_subscriber_count(self.lot_id), 0)

    # -------------------------------------------------------------------------
    # TEST 8: No unnecessary broadcasts when state is unchanged
    # -------------------------------------------------------------------------
    def test_08_no_redundant_broadcast_when_state_unchanged(self):
        """Verify check_and_broadcast_lot suppresses duplicates when signature matches."""
        with self.client.websocket_connect(f"/ws/parking/{self.lot_id}") as ws:
            # Initial snapshot
            ws.receive_json()

            # Record current signature
            current_avail = availability_service.calculate_availability(self.lot_id, include_slots=True)
            connection_manager.record_initial_signature(self.lot_id, current_avail)

            # Check broadcast with exact same availability
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                broadcasted = loop.run_until_complete(
                    connection_manager.check_and_broadcast_lot(self.lot_id, availability_service)
                )
            finally:
                loop.close()

            # Should NOT broadcast because state signature didn't change
            self.assertFalse(broadcasted)

    # -------------------------------------------------------------------------
    # TEST 9: UNKNOWN availability status broadcast when stream stalls
    # -------------------------------------------------------------------------
    def test_09_unknown_status_broadcast_when_stream_stalls(self):
        """Verify transition to UNKNOWN occurs and broadcasts when stream data is stale."""
        with self.client.websocket_connect(f"/ws/parking/{self.lot_id}") as ws:
            # Initial snapshot
            initial = ws.receive_json()
            self.assertEqual(initial["availability_status"], "LIVE")

            # Simulate stream staleness by setting last_frame_epoch 30s in past
            with vision_service._lock:
                vision_service._last_frame_epoch = time.time() - 30.0

            # Trigger check_and_broadcast
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                broadcasted = loop.run_until_complete(
                    connection_manager.check_and_broadcast_lot(self.lot_id, availability_service)
                )
            finally:
                loop.close()

            self.assertTrue(broadcasted)
            update = ws.receive_json()
            self.assertEqual(update["availability_status"], "UNKNOWN")

    # -------------------------------------------------------------------------
    # TEST 10: Client ping/pong heartbeat handling
    # -------------------------------------------------------------------------
    def test_10_client_ping_pong_heartbeat(self):
        """Verify WebSocket responds with pong when client transmits ping."""
        with self.client.websocket_connect(f"/ws/parking/{self.lot_id}") as ws:
            # Consume initial snapshot
            ws.receive_json()

            # Send ping text
            ws.send_text("ping")
            pong = ws.receive_text()
            self.assertEqual(pong, "pong")

            # Send refresh text
            ws.send_text("refresh")
            snapshot = ws.receive_json()
            self.assertEqual(snapshot["lot_id"], self.lot_id)


if __name__ == "__main__":
    unittest.main()

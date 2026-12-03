"""
test_frontend_compatibility.py - Comprehensive Test Suite for Backend Compatibility Integration.

Verifies:
  1. GET /api/locations (all locations, camelCase schemas, GPS distance sorting).
  2. GET /api/locations/nearby (filtering by radius and user coordinates).
  3. GET /api/locations/{location_id} (retrieval by ID and alias, 404 for unknown).
  4. GET /api/locations/{location_id}/slots (bay geometry and live availability status).
  5. GET /api/locations/{location_id}/status (camera telemetry and slot counts).
  6. GET /api/system/health (system diagnostics, uptime, and database status).
  7. POST /api/cameras/{camera_id}/recalibrate (trigger recalibration).
  8. POST /api/slots/{slot_id}/override (manual occupancy override).
  9. GET /api/payments/verify-session/{session_id} (frontend payment verification).
  10. GET /api/users/me/payments (driver payment history).
  11. User session and vehicle routes (/api/users/me/sessions, /api/users/me/vehicles).
  12. POST /api/auth/google (cryptographic token verification and 401 rejection on forged tokens).
  13. WebSocket /ws/parking/{lot_id} (connection and initial snapshot for LOT_001 and alias loc_mys_01).
"""

import json
import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from google.auth.exceptions import GoogleAuthError

from backend.app.core.config import settings
from backend.app.db.init_db import init_db
from backend.app.db.models import ParkingLot, ParkingSlot, Payment, utc_now
from backend.app.db.session import SessionLocal, engine
from backend.app.main import app
from backend.app.services.availability_service import availability_service
from backend.app.services.parking_service import parking_service


class TestFrontendCompatibilityIntegration(unittest.TestCase):
    """Integration test suite ensuring complete frontend compatibility."""

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.db = SessionLocal()
        init_db(cls.db)

    @classmethod
    def tearDownClass(cls):
        cls.db.close()

    def setUp(self):
        # Clean up any test payment records
        self.db.query(Payment).filter(Payment.id.like("PAY_VERIFY_%")).delete()
        self.db.commit()

        # Ensure default lot exists
        lot = self.db.query(ParkingLot).filter(ParkingLot.id == "LOT_001").first()
        if not lot:
            lot = ParkingLot(
                id="LOT_001",
                name="Main Tech Park Parking Bay",
                location="Mysuru Innovation Center, Ring Road",
                address="Ring Road, Hebbal Industrial Area, Mysuru, Karnataka 570016",
                latitude=12.3556,
                longitude=76.6138,
                camera_id="CAM_01",
                total_slots=6,
            )
            self.db.add(lot)
            self.db.commit()

    # -------------------------------------------------------------------------
    # 1. Location Endpoints & Distance Sorting
    # -------------------------------------------------------------------------

    def test_01_get_all_locations_schema_and_camelcase(self):
        """1. GET /api/locations returns camelCase schemas with live slot counts."""
        resp = self.client.get("/api/locations")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIsInstance(data, list)
        self.assertGreaterEqual(len(data), 1)

        loc = next(item for item in data if item["id"] == "LOT_001")
        self.assertIn("name", loc)
        self.assertIn("address", loc)
        self.assertIn("coordinates", loc)
        self.assertIn("lat", loc["coordinates"])
        self.assertIn("lng", loc["coordinates"])
        self.assertIn("totalSlots", loc)
        self.assertIn("availableSlots", loc)
        self.assertIn("occupiedSlots", loc)
        self.assertIn("status", loc)
        self.assertIn("slots", loc)
        self.assertIn("camera", loc)

    def test_02_get_locations_with_gps_distance_sorting(self):
        """2. GET /api/locations with lat & lng computes distanceMeters."""
        # Mysuru coordinate close to 12.3556, 76.6138
        resp = self.client.get("/api/locations?lat=12.3550&lng=76.6130")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        loc = next(item for item in data if item["id"] == "LOT_001")
        self.assertIsNotNone(loc["distanceMeters"])
        self.assertGreater(loc["distanceMeters"], 0)
        self.assertLess(loc["distanceMeters"], 15000)

    def test_03_get_locations_nearby_radius_filtering(self):
        """3. GET /api/locations/nearby filters facilities within radius."""
        # 1. Nearby search within 10km (10000m) should include Mysuru LOT_001
        resp = self.client.get("/api/locations/nearby?lat=12.3556&lng=76.6138&radius=10000")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(any(l["id"] == "LOT_001" for l in data))

        # 2. Far away search (Bengaluru ~140km away) with 1km radius should exclude Mysuru LOT_001
        resp_far = self.client.get("/api/locations/nearby?lat=12.9716&lng=77.5946&radius=1000")
        self.assertEqual(resp_far.status_code, 200)
        self.assertEqual(len(resp_far.json()), 0)

    def test_04_get_location_by_id_and_alias(self):
        """4. GET /api/locations/{location_id} retrieves lot by ID and demo alias."""
        # Direct ID
        resp = self.client.get("/api/locations/LOT_001")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["id"], "LOT_001")

        # Frontend Demo Alias loc_mys_01 resolves seamlessly to LOT_001
        resp_alias = self.client.get("/api/locations/loc_mys_01")
        self.assertEqual(resp_alias.status_code, 200)
        self.assertEqual(resp_alias.json()["id"], "LOT_001")

        # Unknown ID returns 404
        resp_404 = self.client.get("/api/locations/NON_EXISTENT_LOT")
        self.assertEqual(resp_404.status_code, 404)

    # -------------------------------------------------------------------------
    # 2. Parking Telemetry & Slots
    # -------------------------------------------------------------------------

    def test_05_get_location_slots(self):
        """5. GET /api/locations/{location_id}/slots returns slot status array."""
        resp = self.client.get("/api/locations/LOT_001/slots")
        self.assertEqual(resp.status_code, 200)
        slots = resp.json()
        self.assertIsInstance(slots, list)
        self.assertGreaterEqual(len(slots), 1)

        first_slot = slots[0]
        self.assertIn("id", first_slot)
        self.assertIn("slotNumber", first_slot)
        self.assertIn("status", first_slot)
        self.assertIn("isOccupied", first_slot)

    def test_06_get_location_status_telemetry(self):
        """6. GET /api/locations/{location_id}/status aggregates live vision & camera status."""
        resp = self.client.get("/api/locations/LOT_001/status")
        self.assertEqual(resp.status_code, 200)
        stat = resp.json()
        self.assertEqual(stat["locationId"], "LOT_001")
        self.assertIn("empty", stat)
        self.assertIn("occupied", stat)
        self.assertIn("total", stat)
        self.assertIn("camera", stat)
        self.assertIn("status", stat["camera"])

    # -------------------------------------------------------------------------
    # 3. System Health & Hardware Endpoints
    # -------------------------------------------------------------------------

    def test_07_system_health(self):
        """7. GET /api/system/health returns comprehensive operational diagnostics."""
        resp = self.client.get("/api/system/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "HEALTHY")
        self.assertIn("database", data)
        self.assertIn("cameraService", data)
        self.assertIn("availabilityEngine", data)
        self.assertGreaterEqual(data["uptimeSeconds"], 0)

    def test_08_camera_recalibrate(self):
        """8. POST /api/cameras/{camera_id}/recalibrate triggers vision recalibration."""
        resp = self.client.post("/api/cameras/CAM_01/recalibrate")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["cameraId"], "CAM_01")
        self.assertIn("recalibratedAt", data)

    def test_09_slot_override(self):
        """9. POST /api/slots/{slot_id}/override updates slot state."""
        resp = self.client.post("/api/slots/P1/override?occupied=true")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["slotId"], "P1")
        self.assertTrue(data["isOccupied"])
        self.assertEqual(data["status"], "OCCUPIED")

        # Clean up / reset back to false to avoid polluting subsequent payment tests
        resp_reset = self.client.post("/api/slots/P1/override?occupied=false")
        self.assertEqual(resp_reset.status_code, 200)

    # -------------------------------------------------------------------------
    # 4. Payment Compatibility & Verification
    # -------------------------------------------------------------------------

    def test_10_verify_payment_session(self):
        """10. GET /api/payments/verify-session/{session_id} checks session completion."""
        # Insert a completed payment record
        p = Payment(
            id="PAY_VERIFY_TEST",
            stripe_session_id="cs_test_verify_abc",
            amount=50.0,
            amount_cents=5000,
            currency="inr",
            status="COMPLETED",
            lot_id="LOT_001",
            created_at=utc_now(),
            completed_at=utc_now(),
        )
        self.db.add(p)
        self.db.commit()

        resp = self.client.get("/api/payments/verify-session/cs_test_verify_abc")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["verified"])
        self.assertEqual(data["status"], "COMPLETED")
        self.assertEqual(data["sessionId"], "cs_test_verify_abc")
        self.assertEqual(data["amount"], 50.0)
        self.assertTrue(data["verifiedByBackend"])

    def test_11_get_user_payments_history(self):
        """11. GET /api/users/me/payments returns driver transaction receipts."""
        p = Payment(
            id="PAY_VERIFY_TEST_HIST",
            stripe_session_id="cs_test_verify_hist",
            amount=75.0,
            amount_cents=7500,
            currency="inr",
            status="COMPLETED",
            lot_id="LOT_001",
            created_at=utc_now(),
            completed_at=utc_now(),
        )
        self.db.add(p)
        self.db.commit()

        resp = self.client.get("/api/users/me/payments")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIsInstance(data, list)
        self.assertTrue(any(p["id"] == "PAY_VERIFY_TEST_HIST" for p in data))

    def test_12_user_sessions_and_vehicles(self):
        """12. User active sessions and vehicles endpoints respond cleanly."""
        # Active session
        resp_sess = self.client.get("/api/users/me/sessions/active")
        self.assertEqual(resp_sess.status_code, 200)

        # Vehicle registration
        resp_veh_post = self.client.post(
            "/api/users/me/vehicles",
            json={"licensePlate": "KA-09-MA-9999", "model": "Tata Nexon EV", "type": "SUV"},
        )
        self.assertEqual(resp_veh_post.status_code, 201)
        veh = resp_veh_post.json()
        self.assertEqual(veh["licensePlate"], "KA-09-MA-9999")
        veh_id = veh["id"]

        # Vehicle retrieval
        resp_veh_get = self.client.get("/api/users/me/vehicles")
        self.assertEqual(resp_veh_get.status_code, 200)
        self.assertTrue(any(v["id"] == veh_id for v in resp_veh_get.json()))

    # -------------------------------------------------------------------------
    # 5. Cryptographic Google Auth Verification
    # -------------------------------------------------------------------------

    def test_13_google_auth_rejects_forged_or_empty_token(self):
        """13. POST /api/auth/google rejects invalid/forged tokens with 401 Unauthorized."""
        # Empty or short token
        resp_bad = self.client.post("/api/auth/google", json={"credential": "abc"})
        self.assertIn(resp_bad.status_code, [400, 422])

        # Forged JWT
        forged_jwt = "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NSJ9.invalid_signature"
        resp_forged = self.client.post("/api/auth/google", json={"credential": forged_jwt})
        self.assertEqual(resp_forged.status_code, 401)
        err_payload = resp_forged.json()
        err_msg = err_payload.get("detail") or err_payload.get("error", {}).get("message", "")
        self.assertIn("Google authentication failed", err_msg)

    @patch("google.oauth2.id_token.verify_oauth2_token")
    def test_14_google_auth_success_with_valid_token(self, mock_verify):
        """14. POST /api/auth/google returns user profile and session token on verified token."""
        mock_verify.return_value = {
            "sub": "google_user_987654321",
            "email": "driver.mysuru@parklink.io",
            "name": "Mysuru Driver",
            "picture": "https://lh3.googleusercontent.com/a/sample_avatar.jpg",
        }

        resp = self.client.post(
            "/api/auth/google",
            json={"credential": "valid_signed_google_id_token_1234567890"},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("token", data)
        self.assertEqual(data["user"]["id"], "google_user_987654321")
        self.assertEqual(data["user"]["email"], "driver.mysuru@parklink.io")
        self.assertEqual(data["user"]["name"], "Mysuru Driver")
        self.assertFalse(data["is_new_user"])

    # -------------------------------------------------------------------------
    # 6. WebSocket Connectivity
    # -------------------------------------------------------------------------

    def test_15_websocket_connection_and_initial_snapshot(self):
        """15. /ws/parking/{lot_id} accepts connections and pushes availability."""
        # LOT_001
        with self.client.websocket_connect("/ws/parking/LOT_001") as ws:
            data = ws.receive_json()
            self.assertEqual(data["lot_id"], "LOT_001")
            self.assertIn("available_slots", data)
            self.assertIn("total_slots", data)
            self.assertIn("slots", data)

        # Frontend alias loc_mys_01
        with self.client.websocket_connect("/ws/parking/loc_mys_01") as ws_alias:
            data_alias = ws_alias.receive_json()
            self.assertEqual(data_alias["lot_id"], "LOT_001")
            self.assertIn("available_slots", data_alias)


if __name__ == "__main__":
    unittest.main()

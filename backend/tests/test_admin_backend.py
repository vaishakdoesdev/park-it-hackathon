"""
test_admin_backend.py - Comprehensive integration tests for PARKIT Admin Backend & Tailscale Hosting.
"""

import shutil
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.core.config import settings
from backend.app.db.base import Base
from backend.app.db.init_db import init_db
from backend.app.db.models import TransactionRecord
from backend.app.db.session import get_db
from backend.app.main import create_application


class TestAdminBackend(unittest.TestCase):
    """End-to-end verification of admin auth, registration, dashboard, notifications, access, transactions, and WS."""

    def setUp(self):
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="parkit_admin_test_"))
        self.db_path = self.tmp_dir / "test_admin.db"
        self.engine = create_engine(
            f"sqlite:///{self.db_path.as_posix()}",
            connect_args={"check_same_thread": False},
        )
        Base.metadata.create_all(bind=self.engine)
        self.TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)

        db = self.TestingSessionLocal()
        try:
            init_db(db, engine_instance=self.engine)
        finally:
            db.close()

        # Save & override upload directory and admin credentials for deterministic tests
        self._orig_upload_dir = settings.UPLOAD_DIRECTORY
        self._orig_admin_user = settings.ADMIN_USERNAME
        self._orig_admin_pass = settings.ADMIN_PASSWORD
        settings.UPLOAD_DIRECTORY = self.tmp_dir / "uploads"
        settings.ADMIN_USERNAME = "admin"
        settings.ADMIN_PASSWORD = "test-secret-password"

        self.app = create_application()

        def override_get_db():
            db = self.TestingSessionLocal()
            try:
                yield db
            finally:
                db.close()

        self.app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(self.app)

    def tearDown(self):
        self.app.dependency_overrides.clear()
        self.engine.dispose()
        settings.UPLOAD_DIRECTORY = self._orig_upload_dir
        settings.ADMIN_USERNAME = self._orig_admin_user
        settings.ADMIN_PASSWORD = self._orig_admin_pass
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def _login(self):
        return self.client.post(
            "/api/admin/login",
            json={"username": "admin", "password": "test-secret-password"},
        )

    def test_01_auth_login_logout_and_protection(self):
        # Unauthenticated requests must be rejected
        self.assertEqual(self.client.get("/api/admin/dashboard").status_code, 401)
        self.assertEqual(self.client.get("/api/admin/camera/frame").status_code, 401)
        self.assertEqual(self.client.get("/api/admin/session").status_code, 401)

        # Invalid credentials rejected
        bad = self.client.post(
            "/api/admin/login",
            json={"username": "admin", "password": "wrong-password"},
        )
        self.assertEqual(bad.status_code, 401)

        # Valid login sets HTTP-only cookie and reports first-login registration status
        res = self._login()
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertTrue(body["authenticated"])
        self.assertFalse(body["registration_completed"])
        self.assertEqual(body["redirect_to"], "/register-location")
        self.assertIn(settings.SESSION_COOKIE_NAME, res.cookies)

        # Authenticated session check succeeds
        sess = self.client.get("/api/admin/session")
        self.assertEqual(sess.status_code, 200)
        self.assertEqual(sess.json()["username"], "admin")

        # Logout destroys session
        out = self.client.post("/api/admin/logout")
        self.assertEqual(out.status_code, 200)
        self.assertEqual(self.client.get("/api/admin/dashboard").status_code, 401)

    def test_02_first_time_registration_edit_and_photos(self):
        self._login()

        # Invalid Google Maps URL rejected
        bad_reg = self.client.post(
            "/api/admin/registration",
            json={
                "name": "Central Lot",
                "address": "123 MG Road, Mysuru",
                "google_maps_url": "https://example.com/not-maps",
                "total_slots": 6,
            },
        )
        self.assertEqual(bad_reg.status_code, 422)

        # Valid first-time registration succeeds
        reg = self.client.post(
            "/api/admin/registration",
            json={
                "name": "PARKIT Mysuru Hub",
                "address": "JLB Road, Chamarajapuram, Mysuru",
                "google_maps_url": "https://maps.google.com/?q=12.3015,76.6410",
                "total_slots": 6,
            },
        )
        self.assertEqual(reg.status_code, 201)
        data = reg.json()
        self.assertTrue(data["is_registered"])
        self.assertEqual(data["total_slots"], 6)

        # Duplicate registration blocked
        dup = self.client.post(
            "/api/admin/registration",
            json={
                "name": "Another",
                "address": "Another Address 123",
                "google_maps_url": "https://maps.google.com/?q=12.30,76.64",
                "total_slots": 6,
            },
        )
        self.assertEqual(dup.status_code, 409)

        # Subsequent login redirects straight to dashboard
        res2 = self._login()
        self.assertTrue(res2.json()["registration_completed"])
        self.assertEqual(res2.json()["redirect_to"], "/dashboard")

        # Upload valid photo and reject invalid extension
        bad_file = self.client.post(
            "/api/admin/location/photos",
            files=[("files", ("evil.exe", b"mz-data", "application/octet-stream"))],
        )
        self.assertEqual(bad_file.status_code, 400)

        good_file = self.client.post(
            "/api/admin/location/photos",
            files=[("files", ("lot.png", b"\x89PNG\r\n\x1a\nfake", "image/png"))],
        )
        self.assertEqual(good_file.status_code, 201)
        photo_id = good_file.json()["uploaded"][0]["id"]
        self.assertEqual(self.client.get(f"/api/admin/location/photos/{photo_id}").status_code, 200)

        # Edit location details and verify persistence
        upd = self.client.put(
            "/api/admin/location",
            json={"name": "PARKIT Mysuru Flagship", "total_slots": 8},
        )
        self.assertEqual(upd.status_code, 200)
        self.assertEqual(upd.json()["name"], "PARKIT Mysuru Flagship")
        self.assertEqual(upd.json()["total_slots"], 8)

    def test_03_dashboard_grid_uncertainty_notifications_and_activity(self):
        self._login()

        # Simulate vision ingest with P3 UNCERTAIN
        from backend.app.services.admin_service import admin_service
        from backend.app.services.vision_service import vision_service

        vision_service.ingest_external_detection(
            slot_results={
                "P1": {"slot_id": "P1", "status": "EMPTY", "confidence": 0.95},
                "P2": {"slot_id": "P2", "status": "OCCUPIED", "confidence": 0.92},
                "P3": {"slot_id": "P3", "status": "UNCERTAIN", "confidence": 0.45},
            },
            camera_id="CAM_01",
        )
        db = self.TestingSessionLocal()
        try:
            admin_service.sync_uncertain_notifications(
                db,
                "LOT_001",
                {"P3": {"slot_id": "P3", "status": "UNCERTAIN", "confidence": 0.45}},
            )
        finally:
            db.close()

        dash = self.client.get("/api/admin/dashboard")
        self.assertEqual(dash.status_code, 200)
        metrics = dash.json()["metrics"]
        self.assertEqual(metrics["total_parking_spots"], 6)
        self.assertEqual(len(dash.json()["unresolved_notifications"]), 1)

        notif_id = dash.json()["unresolved_notifications"][0]["id"]

        # Action 1: CHECK_CAMERA_FEED keeps notification unresolved
        chk = self.client.post(
            f"/api/admin/notifications/{notif_id}/action",
            json={"action": "CHECK_CAMERA_FEED"},
        )
        self.assertEqual(chk.status_code, 200)
        self.assertFalse(chk.json()["resolved"])

        # Action 2: Mark as EMPTY resolves notification and logs activity
        resolve = self.client.post(
            f"/api/admin/notifications/{notif_id}/action",
            json={"action": "EMPTY"},
        )
        self.assertEqual(resolve.status_code, 200)
        self.assertTrue(resolve.json()["resolved"])
        self.assertEqual(resolve.json()["status"], "EMPTY")
        self.assertEqual(resolve.json()["detection_source"], "manual")

        open_after = self.client.get("/api/admin/notifications?status=UNRESOLVED").json()
        self.assertEqual(open_after["count"], 0)

        acts = self.client.get("/api/admin/activity?limit=10").json()["activities"]
        act_types = [a["activity_type"] for a in acts]
        self.assertIn("SLOT_MARKED_EMPTY", act_types)
        self.assertIn("NOTIFICATION_RESOLVED", act_types)

    def test_04_access_transactions_and_monthly_earnings(self):
        self._login()

        # Grant and revoke access
        gr = self.client.post(
            "/api/admin/access/grant",
            json={"subject_name": "Anusha", "slot_id": "P1", "vehicle_plate": "KA09MN4821"},
        )
        self.assertEqual(gr.status_code, 201)
        acc_id = gr.json()["id"]

        active_list = self.client.get("/api/admin/access?status=ACTIVE").json()
        self.assertEqual(active_list["count"], 1)

        rev = self.client.post(f"/api/admin/access/{acc_id}/revoke")
        self.assertEqual(rev.status_code, 200)
        self.assertEqual(rev.json()["access_status"], "REVOKED")

        # Seed real transactions directly in DB (no fabricated earnings)
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        db = self.TestingSessionLocal()
        try:
            db.add_all(
                [
                    TransactionRecord(
                        id="TXN_001",
                        parking_lot_id="LOT_001",
                        slot_id="P1",
                        vehicle_or_user_ref="KA09MN4821",
                        entry_time=now - timedelta(hours=2),
                        exit_time=now,
                        duration_minutes=120,
                        amount=Decimal("120.50"),
                        currency="INR",
                        payment_status="SUCCESSFUL",
                        payment_method="UPI",
                        created_at=now,
                    ),
                    TransactionRecord(
                        id="TXN_002",
                        parking_lot_id="LOT_001",
                        slot_id="P2",
                        vehicle_or_user_ref="KA09AB1234",
                        entry_time=now - timedelta(hours=1),
                        amount=Decimal("60.00"),
                        currency="INR",
                        payment_status="PENDING",
                        payment_method="Card",
                        created_at=now,
                    ),
                ]
            )
            db.commit()
        finally:
            db.close()

        txns = self.client.get("/api/admin/transactions?payment_status=SUCCESSFUL").json()
        self.assertEqual(txns["total"], 1)
        self.assertEqual(txns["transactions"][0]["amount"], "120.50")

        earn = self.client.get("/api/admin/earnings/monthly").json()
        self.assertEqual(earn["total_earnings_this_month"], "120.50")
        self.assertEqual(earn["completed_transactions_this_month"], 1)
        self.assertEqual(earn["average_transaction_value"], "120.50")

    def test_05_admin_websocket_auth_and_events(self):
        # Unauthenticated WS must be rejected
        with self.assertRaises(Exception):
            with self.client.websocket_connect("/ws/admin") as ws:
                ws.receive_text()

        # Authenticated WS connects and responds to ping
        self._login()
        with self.client.websocket_connect("/ws/admin") as ws:
            ws.send_text("ping")
            self.assertEqual(ws.receive_text(), "pong")


if __name__ == "__main__":
    unittest.main()

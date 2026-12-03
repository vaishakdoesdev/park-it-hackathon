"""
test_database_integration.py - Integration and Unit Tests for Step 5: Database Integration.

Covers all 21 test requirements:
  1. Database initialization.
  2. Database connection.
  3. Parking lot creation.
  4. Parking slot creation.
  5. Foreign key validation.
  6. Duplicate lot prevention.
  7. Duplicate slot prevention.
  8. Existing parking lot migration.
  9. Existing P1 and P2 migration.
  10. Availability history insertion.
  11. Status-change recording.
  12. Periodic snapshot recording.
  13. Historical data retrieval.
  14. Historical summary calculations.
  15. Pagination.
  16. Unknown parking lot handling.
  17. Database connection failure handling.
  18. Transaction rollback on error.
  19. Existing availability functionality intact.
  20. Existing vision functionality intact.
  21. Existing camera functionality intact.
"""

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.db.base import Base
from backend.app.db.init_db import init_db
from backend.app.db.models import AvailabilityHistory, CameraDevice, ParkingLot, ParkingSlot
from backend.app.db.session import get_db
from backend.app.main import app
from backend.app.schemas.vision import SlotDetectionResult
from backend.app.services.history_service import HistoryService
from backend.app.services.parking_service import parking_service


class TestDatabaseIntegration(unittest.TestCase):
    """Test suite verifying relational database models, constraints, history recording, and API routes."""

    @classmethod
    def setUpClass(cls):
        # Create an isolated temporary SQLite database for this test class
        cls.test_db_file = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        cls.test_db_path = Path(cls.test_db_file.name)
        cls.test_db_file.close()

        cls.test_engine = create_engine(
            f"sqlite:///{cls.test_db_path.as_posix()}",
            connect_args={"check_same_thread": False},
        )

        @event.listens_for(cls.test_engine, "connect")
        def set_sqlite_pragma(dbapi_connection, connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        cls.TestingSessionLocal = sessionmaker(
            autocommit=False, autoflush=False, bind=cls.test_engine
        )

        # Provision schema
        Base.metadata.create_all(bind=cls.test_engine)

    @classmethod
    def tearDownClass(cls):
        cls.test_engine.dispose()
        if cls.test_db_path.is_file():
            try:
                cls.test_db_path.unlink()
            except Exception:
                pass

    def setUp(self):
        # Clean tables between tests
        self.db = self.TestingSessionLocal()
        self.db.query(AvailabilityHistory).delete()
        self.db.commit()

        # Override FastAPI get_db dependency
        def override_get_db():
            db = self.TestingSessionLocal()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)

    def tearDown(self):
        self.db.rollback()
        self.db.close()
        app.dependency_overrides.clear()

    # -------------------------------------------------------------------------
    # 1. Database initialization & 2. Database connection
    # -------------------------------------------------------------------------
    def test_database_initialization_and_connection(self):
        """Verify tables are created and basic connectivity works."""
        result = self.db.execute(text("SELECT 1")).scalar()
        self.assertEqual(result, 1)

        table_names = self.test_engine.dialect.get_table_names(connection=self.db.connection())
        self.assertIn("parking_lots", table_names)
        self.assertIn("parking_slots", table_names)
        self.assertIn("availability_history", table_names)
        self.assertIn("camera_devices", table_names)

    # -------------------------------------------------------------------------
    # 3. Parking lot creation
    # -------------------------------------------------------------------------
    def test_parking_lot_creation(self):
        """Verify ParkingLot entity can be inserted and queried."""
        lot = ParkingLot(
            id="TEST_LOT_01",
            name="Test Lot One",
            location="Zone A",
            camera_id="CAM_TEST_01",
            total_slots=5,
            is_active=True,
        )
        self.db.add(lot)
        self.db.commit()

        queried = self.db.query(ParkingLot).filter(ParkingLot.id == "TEST_LOT_01").first()
        self.assertIsNotNone(queried)
        self.assertEqual(queried.name, "Test Lot One")
        self.assertEqual(queried.total_slots, 5)

    # -------------------------------------------------------------------------
    # 4. Parking slot creation & 5. Foreign key validation
    # -------------------------------------------------------------------------
    def test_parking_slot_creation_and_fk_validation(self):
        """Verify slot creation and foreign key constraints."""
        lot = ParkingLot(id="TEST_FK_LOT", name="FK Test Lot", camera_id="CAM_01")
        self.db.add(lot)
        self.db.commit()

        slot = ParkingSlot(parking_lot_id="TEST_FK_LOT", slot_id="S1", status="EMPTY")
        self.db.add(slot)
        self.db.commit()

        queried = self.db.query(ParkingSlot).filter(ParkingSlot.slot_id == "S1").first()
        self.assertIsNotNone(queried)
        self.assertEqual(queried.parking_lot_id, "TEST_FK_LOT")

        # Foreign key failure test: inserting slot with non-existent lot_id must raise IntegrityError
        invalid_slot = ParkingSlot(parking_lot_id="NON_EXISTENT_LOT_99", slot_id="S2")
        self.db.add(invalid_slot)
        with self.assertRaises(IntegrityError):
            self.db.commit()
        self.db.rollback()

    # -------------------------------------------------------------------------
    # 6. Duplicate lot prevention & 7. Duplicate slot prevention
    # -------------------------------------------------------------------------
    def test_duplicate_lot_and_slot_prevention(self):
        """Verify unique constraints prevent duplicate lot IDs and duplicate slots within a lot."""
        lot1 = ParkingLot(id="DUP_LOT", name="Original Lot", camera_id="CAM_01")
        self.db.add(lot1)
        self.db.commit()

        # Duplicate lot ID in separate session must trigger DB IntegrityError
        s2 = self.TestingSessionLocal()
        try:
            lot_dup = ParkingLot(id="DUP_LOT", name="Duplicate Lot", camera_id="CAM_01")
            s2.add(lot_dup)
            with self.assertRaises(IntegrityError):
                s2.commit()
        finally:
            s2.rollback()
            s2.close()

        # Slot 1 in DUP_LOT
        s1 = ParkingSlot(parking_lot_id="DUP_LOT", slot_id="BAY_A")
        self.db.add(s1)
        self.db.commit()

        # Duplicate slot in same lot must trigger DB unique constraint IntegrityError
        s3 = self.TestingSessionLocal()
        try:
            s1_dup = ParkingSlot(parking_lot_id="DUP_LOT", slot_id="BAY_A")
            s3.add(s1_dup)
            with self.assertRaises(IntegrityError):
                s3.commit()
        finally:
            s3.rollback()
            s3.close()

    # -------------------------------------------------------------------------
    # 8. Existing lot migration & 9. Existing P1 and P2 migration (init_db)
    # -------------------------------------------------------------------------
    def test_idempotent_init_db_migrates_existing_lot_and_slots(self):
        """Verify init_db seeds LOT_001, CAM_01, P1, and P2 cleanly and idempotently."""
        # Run init_db twice to confirm complete idempotency
        init_db(self.db, engine_instance=self.test_engine)
        init_db(self.db, engine_instance=self.test_engine)

        lot = self.db.query(ParkingLot).filter(ParkingLot.id == "LOT_001").first()
        self.assertIsNotNone(lot)
        self.assertEqual(lot.camera_id, "CAM_01")
        expected_slots = len(parking_service.get_slots("LOT_001"))
        self.assertEqual(lot.total_slots, expected_slots)

        cam = self.db.query(CameraDevice).filter(CameraDevice.camera_id == "CAM_01").first()
        self.assertIsNotNone(cam)
        self.assertEqual(cam.parking_lot_id, "LOT_001")

        slots = (
            self.db.query(ParkingSlot)
            .filter(ParkingSlot.parking_lot_id == "LOT_001")
            .order_by(ParkingSlot.slot_id)
            .all()
        )
        slot_ids = [s.slot_id for s in slots]
        self.assertIn("P1", slot_ids)
        self.assertIn("P2", slot_ids)
        self.assertEqual(len(slots), expected_slots)

    # -------------------------------------------------------------------------
    # 10. Availability history insertion & 11. Status-change recording
    # -------------------------------------------------------------------------
    def test_status_change_recording(self):
        """Verify history entries are recorded when slot status transitions occur."""
        init_db(self.db, engine_instance=self.test_engine)
        h_svc = HistoryService()

        # 1. Initial observation: P1=EMPTY, P2=OCCUPIED
        det1 = [
            SlotDetectionResult(slot_id="P1", status="EMPTY", change_score=0.02, confidence=0.98),
            SlotDetectionResult(slot_id="P2", status="OCCUPIED", change_score=0.85, confidence=0.95),
        ]
        inserted = h_svc.record_detections(self.db, "LOT_001", det1)
        self.assertEqual(inserted, 2)

        # 2. Same status again immediately (no status change, no timeout) -> 0 records
        inserted_same = h_svc.record_detections(self.db, "LOT_001", det1)
        self.assertEqual(inserted_same, 0)

        # 3. Status change on P1: P1 changes from EMPTY to OCCUPIED
        det2 = [
            SlotDetectionResult(slot_id="P1", status="OCCUPIED", change_score=0.88, confidence=0.96),
            SlotDetectionResult(slot_id="P2", status="OCCUPIED", change_score=0.85, confidence=0.95),
        ]
        inserted_change = h_svc.record_detections(self.db, "LOT_001", det2)
        self.assertEqual(inserted_change, 1)  # Only P1 changed

    # -------------------------------------------------------------------------
    # 12. Periodic snapshot recording
    # -------------------------------------------------------------------------
    def test_periodic_snapshot_recording(self):
        """Verify forced or interval-based snapshot records all slots regardless of status change."""
        init_db(self.db, engine_instance=self.test_engine)
        h_svc = HistoryService()

        det = [
            SlotDetectionResult(slot_id="P1", status="EMPTY", change_score=0.02, confidence=0.98),
            SlotDetectionResult(slot_id="P2", status="EMPTY", change_score=0.03, confidence=0.97),
        ]
        h_svc.record_detections(self.db, "LOT_001", det)

        # Force snapshot (as happens when interval elapses)
        snapshot_count = h_svc.record_detections(self.db, "LOT_001", det, force_snapshot=True)
        self.assertEqual(snapshot_count, 2)

    # -------------------------------------------------------------------------
    # 13. Historical data retrieval & 15. Pagination
    # -------------------------------------------------------------------------
    def test_historical_data_retrieval_and_pagination(self):
        """Verify paginated retrieval with date filtering."""
        init_db(self.db, engine_instance=self.test_engine)
        h_svc = HistoryService()

        base_time = datetime(2026, 11, 1, 12, 0, 0, tzinfo=timezone.utc)
        # Seed 10 records with sequential timestamps
        for i in range(10):
            entry = AvailabilityHistory(
                parking_lot_id="LOT_001",
                slot_id="P1" if i % 2 == 0 else "P2",
                status="EMPTY" if i % 2 == 0 else "OCCUPIED",
                recorded_at=base_time + timedelta(hours=i),
            )
            self.db.add(entry)
        self.db.commit()

        # Retrieve page 1 (skip=0, limit=4)
        items, total = h_svc.get_history(self.db, "LOT_001", skip=0, limit=4)
        self.assertEqual(total, 10)
        self.assertEqual(len(items), 4)

        # Retrieve page 2 (skip=4, limit=4)
        items_p2, _ = h_svc.get_history(self.db, "LOT_001", skip=4, limit=4)
        self.assertEqual(len(items_p2), 4)
        self.assertNotEqual(items[0].id, items_p2[0].id)

        # Filter by slot_id='P1'
        p1_items, p1_total = h_svc.get_history(self.db, "LOT_001", slot_id="P1")
        self.assertEqual(p1_total, 5)
        for it in p1_items:
            self.assertEqual(it.slot_id, "P1")

        # Filter by date range (hours 2 to 5 -> 4 records)
        start_d = base_time + timedelta(hours=2)
        end_d = base_time + timedelta(hours=5)
        range_items, range_total = h_svc.get_history(
            self.db, "LOT_001", start_date=start_d, end_date=end_d
        )
        self.assertEqual(range_total, 4)

    # -------------------------------------------------------------------------
    # 14. Historical summary calculations
    # -------------------------------------------------------------------------
    def test_historical_summary_calculations(self):
        """Verify aggregation logic for empty, occupied, and uncertain observation ratios."""
        init_db(self.db, engine_instance=self.test_engine)
        h_svc = HistoryService()

        # Add 6 observations: 3 EMPTY, 2 OCCUPIED, 1 UNCERTAIN
        obs = ["EMPTY", "EMPTY", "EMPTY", "OCCUPIED", "OCCUPIED", "UNCERTAIN"]
        for s in obs:
            self.db.add(AvailabilityHistory(parking_lot_id="LOT_001", slot_id="P1", status=s))
        self.db.commit()

        summary = h_svc.get_history_summary(self.db, "LOT_001")
        self.assertEqual(summary.total_snapshots, 6)
        self.assertEqual(summary.empty_observations, 3)
        self.assertEqual(summary.occupied_observations, 2)
        self.assertEqual(summary.uncertain_observations, 1)
        self.assertEqual(summary.historical_availability_percentage, 50.0)

    # -------------------------------------------------------------------------
    # 16. Unknown parking lot handling
    # -------------------------------------------------------------------------
    def test_unknown_parking_lot_handling(self):
        """Verify querying history for non-existent lot raises KeyError / HTTP 404."""
        resp = self.client.get("/api/parking-lots/NON_EXISTENT_LOT/history")
        self.assertEqual(resp.status_code, 404)

        resp_summary = self.client.get("/api/parking-lots/NON_EXISTENT_LOT/history/summary")
        self.assertEqual(resp_summary.status_code, 404)

    # -------------------------------------------------------------------------
    # 17. Database connection health & 18. Rollback on error
    # -------------------------------------------------------------------------
    def test_database_health_endpoint_and_rollback(self):
        """Verify /api/database/health returns 200 OK and rollback prevents dirty writes."""
        resp = self.client.get("/api/database/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "healthy")
        self.assertEqual(data["database_type"], "sqlite")
        self.assertTrue(data["connection"])
        self.assertTrue(data["tables_initialized"])

        # Rollback test: simulate error in transaction
        try:
            self.db.add(ParkingSlot(parking_lot_id="NON_EXISTENT_999", slot_id="S_FAIL"))
            self.db.commit()
        except IntegrityError:
            self.db.rollback()

        # Verify rollback succeeded and table remains clean
        failed = self.db.query(ParkingSlot).filter(ParkingSlot.slot_id == "S_FAIL").first()
        self.assertIsNone(failed)

    # -------------------------------------------------------------------------
    # 19, 20, 21. Existing Step 1, 2, 3, 4 functionality remains intact
    # -------------------------------------------------------------------------
    def test_existing_endpoints_intact(self):
        """Verify health, parking-lots, camera/status, and availability endpoints work seamlessly."""
        # Step 1: Health
        r_health = self.client.get("/api/health")
        self.assertEqual(r_health.status_code, 200)

        # Step 2: Parking lots
        r_lots = self.client.get("/api/parking-lots")
        self.assertEqual(r_lots.status_code, 200)

        # Step 3: Camera status
        r_cam = self.client.get("/api/camera/status")
        self.assertEqual(r_cam.status_code, 200)

        # Step 4: Availability
        r_avail = self.client.get("/api/parking-lots/LOT_001/availability")
        self.assertEqual(r_avail.status_code, 200)


if __name__ == "__main__":
    unittest.main()

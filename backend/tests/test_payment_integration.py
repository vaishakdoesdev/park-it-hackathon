"""
test_payment_integration.py - Automated Test Suite for Step 8: Stripe Test Payment Integration.

Verifies:
  1. Payment service initialization and configuration retrieval (publishable key only, no secrets).
  2. Missing/unconfigured Stripe secret key raises HTTP 503 Service Unavailable.
  3. Live Stripe keys (sk_live_...) are strictly rejected by the test mode safeguard.
  4. Minimum amount validation enforces valid currency bounds.
  5. Checkout session creation persists a PENDING payment record and returns redirect URL.
  6. Retrieving session status polls and synchronizes with Stripe when pending.
  7. Non-existent session IDs return HTTP 404 Not Found.
  8. User cancellation marks session as CANCELLED.
  9. Webhook signature verification rejects invalid signatures with HTTP 400 Bad Request.
  10. Webhook checkout.session.completed marks payment COMPLETED with completion timestamp.
  11. Webhook processing is idempotent: duplicate completed events are safe and return already_processed.
  12. Webhook checkout.session.expired marks pending payments as EXPIRED.
  13. Webhook payment_intent.payment_failed marks pending payments as FAILED.
  14. Database Payment model correctly persists session ID, amounts, currency, and timestamps.
"""

from datetime import datetime, timezone
from pathlib import Path
import sys
import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import stripe

import tempfile

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.core.config import settings
from backend.app.db.base import Base
from backend.app.db.models import Payment, utc_now
from backend.app.db.session import get_db
from backend.app.main import app
from backend.app.schemas.payment import CreateCheckoutSessionRequest
from backend.app.services.payment_service import payment_service


class TestStripePaymentIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Create an isolated temporary SQLite database
        cls.test_db_file = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        cls.test_db_path = Path(cls.test_db_file.name)
        cls.test_db_file.close()

        cls.engine = create_engine(
            f"sqlite:///{cls.test_db_path.as_posix()}",
            connect_args={"check_same_thread": False},
        )
        cls.TestingSessionLocal = sessionmaker(
            autocommit=False, autoflush=False, bind=cls.engine
        )
        Base.metadata.create_all(bind=cls.engine)
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        cls.engine.dispose()
        if cls.test_db_path.is_file():
            try:
                cls.test_db_path.unlink()
            except Exception:
                pass

    def setUp(self):
        self.db = self.TestingSessionLocal()
        self.db.query(Payment).delete()
        self.db.commit()

        # Override dependency in FastAPI app
        def override_get_db():
            db = self.TestingSessionLocal()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db

    def tearDown(self):
        app.dependency_overrides.clear()
        self.db.close()

    def test_01_payment_config_endpoint_safe_exposure(self):
        """1. GET /api/payments/config exposes publishable key safely and hides secret keys."""
        resp = self.client.get("/api/payments/config")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()

        self.assertIn("publishable_key", data)
        self.assertIn("currency", data)
        self.assertIn("is_configured", data)
        self.assertEqual(data["mode"], "test")

        # Ensure no secret keys or webhook secrets leaked
        self.assertNotIn("STRIPE_SECRET_KEY", str(data))
        self.assertNotIn("sk_test", str(data))
        self.assertNotIn("whsec", str(data))

    def test_02_unconfigured_stripe_raises_503(self):
        """2. Initiating checkout when Stripe is unconfigured returns HTTP 503."""
        with patch.object(settings, "STRIPE_SECRET_KEY", None):
            resp = self.client.post(
                "/api/payments/create-checkout-session",
                json={"amount": 5.0, "currency": "usd"},
            )
            self.assertEqual(resp.status_code, 503)
            err_msg = resp.json().get("error", {}).get("message") or resp.json().get("detail", "")
            self.assertIn("Stripe test payments are not configured", err_msg)

    def test_03_live_key_safeguard_rejection(self):
        """3. Live Stripe keys are strictly rejected to prevent accidental charges."""
        with patch.object(settings, "STRIPE_SECRET_KEY", "sk_live_1234567890abcdef"):
            resp = self.client.post(
                "/api/payments/create-checkout-session",
                json={"amount": 5.0, "currency": "usd"},
            )
            self.assertEqual(resp.status_code, 400)
            err_msg = resp.json().get("error", {}).get("message") or resp.json().get("detail", "")
            self.assertIn("strictly prohibited", err_msg)

    def test_04_minimum_amount_validation(self):
        """4. Payments below minimum threshold are rejected with 422 Unprocessable Entity."""
        with patch.object(settings, "STRIPE_SECRET_KEY", "sk_test_mock_key_valid"):
            # 0.20 is below 0.50 minimum
            resp = self.client.post(
                "/api/payments/create-checkout-session",
                json={"amount": 0.20, "currency": "usd"},
            )
            self.assertEqual(resp.status_code, 422)

    def test_05_checkout_session_creation_success(self):
        """5. Successful checkout creation persists PENDING payment and returns session URL."""
        mock_session = MagicMock()
        mock_session.id = "cs_test_session_abc123"
        mock_session.url = "https://checkout.stripe.com/c/pay/cs_test_session_abc123"

        with patch.object(settings, "STRIPE_SECRET_KEY", "sk_test_mock_secret_key"):
            with patch("stripe.checkout.Session.create", return_value=mock_session):
                resp = self.client.post(
                    "/api/payments/create-checkout-session",
                    json={
                        "amount": 7.50,
                        "currency": "usd",
                        "lot_id": "LOT_001",
                        "slot_id": "P1",
                        "description": "1-Hour Test Parking Reservation",
                    },
                )

                self.assertEqual(resp.status_code, 201)
                data = resp.json()
                self.assertEqual(data["session_id"], "cs_test_session_abc123")
                self.assertEqual(data["checkout_url"], "https://checkout.stripe.com/c/pay/cs_test_session_abc123")
                self.assertEqual(data["amount"], 7.50)
                self.assertEqual(data["currency"], "usd")
                self.assertEqual(data["status"], "PENDING")

                # Verify database record
                db_payment = self.db.query(Payment).filter(Payment.stripe_session_id == "cs_test_session_abc123").first()
                self.assertIsNotNone(db_payment)
                self.assertEqual(db_payment.amount, 7.50)
                self.assertEqual(db_payment.amount_cents, 750)
                self.assertEqual(db_payment.status, "PENDING")
                self.assertEqual(db_payment.lot_id, "LOT_001")
                self.assertEqual(db_payment.slot_id, "P1")
                self.assertIsNone(db_payment.completed_at)

    def test_06_get_session_status_synchronization(self):
        """6. GET /api/payments/session/{session_id} checks Stripe and updates to COMPLETED."""
        # Create a pending payment record
        p = Payment(
            id="PAY_TEST001",
            stripe_session_id="cs_test_sync_123",
            amount=5.00,
            amount_cents=500,
            currency="usd",
            status="PENDING",
            lot_id="LOT_001",
            created_at=utc_now(),
        )
        self.db.add(p)
        self.db.commit()

        # Mock Stripe reporting payment as paid
        mock_remote = MagicMock()
        mock_remote.payment_status = "paid"
        mock_remote.payment_intent = "pi_mock_intent_999"
        mock_remote.status = "complete"
        mock_remote.customer_details = MagicMock()
        mock_remote.customer_details.email = "driver@example.com"

        with patch.object(settings, "STRIPE_SECRET_KEY", "sk_test_mock_secret_key"):
            with patch("stripe.checkout.Session.retrieve", return_value=mock_remote):
                resp = self.client.get("/api/payments/session/cs_test_sync_123")
                self.assertEqual(resp.status_code, 200)
                data = resp.json()

                self.assertEqual(data["status"], "COMPLETED")
                self.assertEqual(data["stripe_payment_intent_id"], "pi_mock_intent_999")
                self.assertIsNotNone(data["completed_at"])

                # Check database updated
                refreshed = self.db.query(Payment).filter(Payment.id == "PAY_TEST001").first()
                self.assertEqual(refreshed.status, "COMPLETED")
                self.assertIsNotNone(refreshed.completed_at)
                self.assertEqual(refreshed.customer_email, "driver@example.com")

    def test_07_nonexistent_session_returns_404(self):
        """7. Querying non-existent session ID returns HTTP 404."""
        with patch.object(settings, "STRIPE_SECRET_KEY", "sk_test_mock_secret_key"):
            with patch("stripe.checkout.Session.retrieve", side_effect=stripe.error.InvalidRequestError("No such session", "id")):
                resp = self.client.get("/api/payments/session/cs_test_does_not_exist")
                self.assertEqual(resp.status_code, 404)

    def test_08_cancel_checkout_session(self):
        """8. Cancelling a session marks status as CANCELLED."""
        p = Payment(
            id="PAY_CANCEL_01",
            stripe_session_id="cs_test_to_cancel",
            amount=10.00,
            amount_cents=1000,
            currency="usd",
            status="PENDING",
            created_at=utc_now(),
        )
        self.db.add(p)
        self.db.commit()

        resp = self.client.post("/api/payments/session/cs_test_to_cancel/cancel")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "CANCELLED")

        refreshed = self.db.query(Payment).filter(Payment.id == "PAY_CANCEL_01").first()
        self.assertEqual(refreshed.status, "CANCELLED")

    def test_09_webhook_invalid_signature_rejected(self):
        """9. Webhook with invalid signature is rejected with HTTP 400."""
        with patch.object(settings, "STRIPE_WEBHOOK_SECRET", "whsec_mock_test_secret"):
            with patch("stripe.Webhook.construct_event", side_effect=stripe.error.SignatureVerificationError("Invalid sig", "header")):
                resp = self.client.post(
                    "/api/payments/webhook",
                    content=b'{"id": "evt_test"}',
                    headers={"stripe-signature": "invalid_sig_header"},
                )
                self.assertEqual(resp.status_code, 400)
                err_msg = resp.json().get("error", {}).get("message") or resp.json().get("detail", "")
                self.assertIn("Invalid webhook signature", err_msg)

    def test_10_webhook_checkout_completed_processing(self):
        """10. Webhook checkout.session.completed updates payment status to COMPLETED."""
        p = Payment(
            id="PAY_WH_01",
            stripe_session_id="cs_test_webhook_success",
            amount=5.00,
            amount_cents=500,
            currency="usd",
            status="PENDING",
            created_at=utc_now(),
        )
        self.db.add(p)
        self.db.commit()

        mock_event = {
            "type": "checkout.session.completed",
            "data": {
                "object": {
                    "id": "cs_test_webhook_success",
                    "payment_intent": "pi_webhook_paid_123",
                    "customer_details": {"email": "webhook_customer@test.com"},
                    "amount_total": 500,
                    "currency": "usd",
                }
            },
        }

        with patch.object(settings, "STRIPE_WEBHOOK_SECRET", "whsec_mock_secret"):
            with patch("stripe.Webhook.construct_event", return_value=mock_event):
                resp = self.client.post(
                    "/api/payments/webhook",
                    content=b'{"type": "checkout.session.completed"}',
                    headers={"stripe-signature": "valid_test_signature"},
                )
                self.assertEqual(resp.status_code, 200)
                self.assertEqual(resp.json()["status"], "COMPLETED")

                refreshed = self.db.query(Payment).filter(Payment.id == "PAY_WH_01").first()
                self.assertEqual(refreshed.status, "COMPLETED")
                self.assertEqual(refreshed.stripe_payment_intent_id, "pi_webhook_paid_123")
                self.assertEqual(refreshed.customer_email, "webhook_customer@test.com")
                self.assertIsNotNone(refreshed.completed_at)

    def test_11_webhook_idempotency_prevents_duplicate_processing(self):
        """11. Duplicate webhook delivery is handled idempotently without re-processing."""
        p = Payment(
            id="PAY_IDEMPOTENT_01",
            stripe_session_id="cs_test_idempotent",
            amount=5.00,
            amount_cents=500,
            currency="usd",
            status="COMPLETED",
            completed_at=utc_now(),
            stripe_payment_intent_id="pi_already_paid",
            created_at=utc_now(),
        )
        self.db.add(p)
        self.db.commit()

        mock_event = {
            "type": "checkout.session.completed",
            "data": {
                "object": {
                    "id": "cs_test_idempotent",
                    "payment_intent": "pi_already_paid",
                }
            },
        }

        with patch.object(settings, "STRIPE_WEBHOOK_SECRET", "whsec_mock_secret"):
            with patch("stripe.Webhook.construct_event", return_value=mock_event):
                resp = self.client.post(
                    "/api/payments/webhook",
                    content=b'{"type": "checkout.session.completed"}',
                    headers={"stripe-signature": "valid_sig"},
                )
                self.assertEqual(resp.status_code, 200)
                data = resp.json()
                self.assertTrue(data.get("idempotent"))
                self.assertEqual(data.get("status"), "already_processed")

    def test_12_webhook_checkout_session_expired(self):
        """12. Webhook checkout.session.expired marks pending payment as EXPIRED."""
        p = Payment(
            id="PAY_EXPIRE_01",
            stripe_session_id="cs_test_will_expire",
            amount=8.00,
            amount_cents=800,
            currency="usd",
            status="PENDING",
            created_at=utc_now(),
        )
        self.db.add(p)
        self.db.commit()

        mock_event = {
            "type": "checkout.session.expired",
            "data": {"object": {"id": "cs_test_will_expire"}},
        }

        with patch.object(settings, "STRIPE_WEBHOOK_SECRET", "whsec_mock_secret"):
            with patch("stripe.Webhook.construct_event", return_value=mock_event):
                resp = self.client.post(
                    "/api/payments/webhook",
                    content=b'{"type": "checkout.session.expired"}',
                    headers={"stripe-signature": "valid_sig"},
                )
                self.assertEqual(resp.status_code, 200)
                refreshed = self.db.query(Payment).filter(Payment.id == "PAY_EXPIRE_01").first()
                self.assertEqual(refreshed.status, "EXPIRED")

    def test_13_webhook_payment_intent_failed(self):
        """13. Webhook payment_intent.payment_failed marks associated payment as FAILED."""
        p = Payment(
            id="PAY_FAIL_01",
            stripe_session_id="cs_test_will_fail",
            stripe_payment_intent_id="pi_test_failure",
            amount=15.00,
            amount_cents=1500,
            currency="usd",
            status="PENDING",
            created_at=utc_now(),
        )
        self.db.add(p)
        self.db.commit()

        mock_event = {
            "type": "payment_intent.payment_failed",
            "data": {"object": {"id": "pi_test_failure"}},
        }

        with patch.object(settings, "STRIPE_WEBHOOK_SECRET", "whsec_mock_secret"):
            with patch("stripe.Webhook.construct_event", return_value=mock_event):
                resp = self.client.post(
                    "/api/payments/webhook",
                    content=b'{"type": "payment_intent.payment_failed"}',
                    headers={"stripe-signature": "valid_sig"},
                )
                self.assertEqual(resp.status_code, 200)
                refreshed = self.db.query(Payment).filter(Payment.id == "PAY_FAIL_01").first()
                self.assertEqual(refreshed.status, "FAILED")

    def test_14_database_model_constraints_and_persistence(self):
        """14. Payment model correctly persists session ID, amounts, currency, and timestamps."""
        payment = Payment(
            id="PAY_DB_TEST",
            stripe_session_id="cs_test_db_persistence",
            stripe_payment_intent_id="pi_test_db",
            amount=20.00,
            amount_cents=2000,
            currency="usd",
            status="PENDING",
            customer_email="test_user@parklink.com",
            lot_id="LOT_001",
            slot_id="P2",
            reservation_id=None,  # explicitly nullable until Step 9
            description="Test DB Persistence",
            created_at=utc_now(),
        )
        self.db.add(payment)
        self.db.commit()
        self.db.refresh(payment)

        fetched = self.db.query(Payment).filter(Payment.id == "PAY_DB_TEST").first()
        self.assertIsNotNone(fetched)
        self.assertEqual(fetched.stripe_session_id, "cs_test_db_persistence")
        self.assertEqual(fetched.amount, 20.00)
        self.assertEqual(fetched.amount_cents, 2000)
        self.assertEqual(fetched.currency, "usd")
        self.assertEqual(fetched.status, "PENDING")
        self.assertEqual(fetched.customer_email, "test_user@parklink.com")
        self.assertIsNone(fetched.reservation_id)
        self.assertIn("PAY_DB_TEST", repr(fetched))

    def test_15_webhook_event_id_idempotency_table(self):
        """15. ProcessedWebhookEvent prevents duplicate processing when identical Stripe event ID arrives."""
        p = Payment(
            id="PAY_EVT_IDEMPOTENT",
            stripe_session_id="cs_test_evt_idempotent",
            amount=12.00,
            amount_cents=1200,
            currency="usd",
            status="PENDING",
            created_at=utc_now(),
        )
        self.db.add(p)
        self.db.commit()

        mock_event = {
            "id": "evt_unique_123456789",
            "type": "checkout.session.completed",
            "data": {
                "object": {
                    "id": "cs_test_evt_idempotent",
                    "payment_intent": "pi_evt_paid",
                    "amount_total": 1200,
                    "currency": "usd",
                }
            },
        }

        with patch.object(settings, "STRIPE_WEBHOOK_SECRET", "whsec_mock_secret"):
            with patch("stripe.Webhook.construct_event", return_value=mock_event):
                # First delivery
                resp1 = self.client.post(
                    "/api/payments/webhook",
                    content=b'{"id": "evt_unique_123456789"}',
                    headers={"stripe-signature": "valid_sig"},
                )
                self.assertEqual(resp1.status_code, 200)
                self.assertEqual(resp1.json()["status"], "COMPLETED")

                # Duplicate delivery of same event ID
                resp2 = self.client.post(
                    "/api/payments/webhook",
                    content=b'{"id": "evt_unique_123456789"}',
                    headers={"stripe-signature": "valid_sig"},
                )
                self.assertEqual(resp2.status_code, 200)
                data2 = resp2.json()
                self.assertEqual(data2["status"], "already_processed")
                self.assertTrue(data2["idempotent"])
                self.assertEqual(data2["event_id"], "evt_unique_123456789")

    def test_16_prevent_downgrade_of_completed_payment(self):
        """16. Out-of-order events (expired/failed) never downgrade an already COMPLETED payment."""
        p = Payment(
            id="PAY_TERMINAL_SUCCESS",
            stripe_session_id="cs_test_terminal_success",
            stripe_payment_intent_id="pi_terminal_success",
            amount=5.00,
            amount_cents=500,
            currency="usd",
            status="COMPLETED",
            created_at=utc_now(),
            completed_at=utc_now(),
        )
        self.db.add(p)
        self.db.commit()

        mock_expired_event = {
            "id": "evt_late_expired_999",
            "type": "checkout.session.expired",
            "data": {"object": {"id": "cs_test_terminal_success"}},
        }

        with patch.object(settings, "STRIPE_WEBHOOK_SECRET", "whsec_mock_secret"):
            with patch("stripe.Webhook.construct_event", return_value=mock_expired_event):
                resp = self.client.post(
                    "/api/payments/webhook",
                    content=b'{"type": "checkout.session.expired"}',
                    headers={"stripe-signature": "valid_sig"},
                )
                self.assertEqual(resp.status_code, 200)
                self.assertEqual(resp.json()["status"], "ignored_downgrade_prevented")

                # Verify payment status was NOT downgraded
                refreshed = self.db.query(Payment).filter(Payment.id == "PAY_TERMINAL_SUCCESS").first()
                self.assertEqual(refreshed.status, "COMPLETED")

    def test_17_webhook_async_payment_events(self):
        """17. Handle checkout.session.async_payment_succeeded and async_payment_failed."""
        p1 = Payment(
            id="PAY_ASYNC_OK",
            stripe_session_id="cs_test_async_ok",
            amount=5.00,
            amount_cents=500,
            currency="usd",
            status="PENDING",
            created_at=utc_now(),
        )
        p2 = Payment(
            id="PAY_ASYNC_FAIL",
            stripe_session_id="cs_test_async_fail",
            amount=5.00,
            amount_cents=500,
            currency="usd",
            status="PENDING",
            created_at=utc_now(),
        )
        self.db.add_all([p1, p2])
        self.db.commit()

        with patch.object(settings, "STRIPE_WEBHOOK_SECRET", "whsec_mock_secret"):
            # Test async succeeded
            with patch("stripe.Webhook.construct_event", return_value={
                "id": "evt_async_ok_01",
                "type": "checkout.session.async_payment_succeeded",
                "data": {"object": {"id": "cs_test_async_ok", "amount_total": 500, "currency": "usd"}},
            }):
                resp = self.client.post("/api/payments/webhook", content=b'{}', headers={"stripe-signature": "sig"})
                self.assertEqual(resp.status_code, 200)
                self.assertEqual(self.db.query(Payment).filter(Payment.id == "PAY_ASYNC_OK").first().status, "COMPLETED")

            # Test async failed
            with patch("stripe.Webhook.construct_event", return_value={
                "id": "evt_async_fail_01",
                "type": "checkout.session.async_payment_failed",
                "data": {"object": {"id": "cs_test_async_fail"}},
            }):
                resp = self.client.post("/api/payments/webhook", content=b'{}', headers={"stripe-signature": "sig"})
                self.assertEqual(resp.status_code, 200)
                self.assertEqual(self.db.query(Payment).filter(Payment.id == "PAY_ASYNC_FAIL").first().status, "FAILED")

    def test_18_unknown_session_id_handling(self):
        """18. Webhooks with unknown sessions return safe status without crashing, and GET returns 404."""
        # 1. Webhook for unknown session
        mock_event = {
            "id": "evt_unknown_session_01",
            "type": "checkout.session.expired",
            "data": {"object": {"id": "cs_test_nonexistent_session"}},
        }
        with patch.object(settings, "STRIPE_WEBHOOK_SECRET", "whsec_mock_secret"):
            with patch("stripe.Webhook.construct_event", return_value=mock_event):
                resp = self.client.post("/api/payments/webhook", content=b'{}', headers={"stripe-signature": "sig"})
                self.assertEqual(resp.status_code, 200)
                self.assertEqual(resp.json()["status"], "session_not_found")

        # 2. GET for unknown payment ID returns 404
        get_resp = self.client.get("/api/payments/PAY_DOES_NOT_EXIST")
        self.assertEqual(get_resp.status_code, 404)

    def test_19_payment_status_retrieval_by_id(self):
        """19. GET /api/payments/{payment_id} retrieves payment status and details."""
        p = Payment(
            id="PAY_RETRIEVE_01",
            stripe_session_id="cs_test_retrieve_01",
            stripe_payment_intent_id="pi_retrieve_123",
            amount=5.00,
            amount_cents=500,
            currency="usd",
            status="COMPLETED",
            customer_email="driver@parklink.com",
            lot_id="LOT_001",
            slot_id="P1",
            reservation_id="RES_001",
            created_at=utc_now(),
            completed_at=utc_now(),
        )
        self.db.add(p)
        self.db.commit()

        # Retrieve by internal payment ID
        resp = self.client.get("/api/payments/PAY_RETRIEVE_01")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["payment_id"], "PAY_RETRIEVE_01")
        self.assertEqual(data["status"], "COMPLETED")
        self.assertEqual(data["amount"], 5.00)
        self.assertEqual(data["lot_id"], "LOT_001")
        self.assertEqual(data["slot_id"], "P1")
        self.assertEqual(data["reservation_id"], "RES_001")
        self.assertEqual(data["customer_email"], "driver@parklink.com")

        # Retrieve by Stripe session ID
        resp2 = self.client.get("/api/payments/cs_test_retrieve_01")
        self.assertEqual(resp2.status_code, 200)
        self.assertEqual(resp2.json()["payment_id"], "PAY_RETRIEVE_01")

    def test_20_unauthorized_payment_status_retrieval(self):
        """20. GET /api/payments/{payment_id} enforces customer ownership and rejects unauthorized access."""
        p = Payment(
            id="PAY_AUTH_TEST",
            stripe_session_id="cs_test_auth_test",
            amount=5.00,
            amount_cents=500,
            currency="usd",
            status="COMPLETED",
            customer_email="alice@parklink.com",
            created_at=utc_now(),
        )
        self.db.add(p)
        self.db.commit()

        # 1. Unauthorized token rejected with 401
        resp_401 = self.client.get(
            "/api/payments/PAY_AUTH_TEST",
            headers={"Authorization": "Bearer unauthorized"},
        )
        self.assertEqual(resp_401.status_code, 401)

        # 2. Mismatched email header rejected with 403 Forbidden
        resp_403 = self.client.get(
            "/api/payments/PAY_AUTH_TEST",
            headers={"x-customer-email": "mallory@evil.com"},
        )
        self.assertEqual(resp_403.status_code, 403)
        err_msg = resp_403.json().get("error", {}).get("message", "")
        self.assertIn("Not authorized", err_msg)

        # 3. Matching email header succeeds with 200
        resp_200 = self.client.get(
            "/api/payments/PAY_AUTH_TEST",
            headers={"x-customer-email": "alice@parklink.com"},
        )
        self.assertEqual(resp_200.status_code, 200)
        self.assertEqual(resp_200.json()["payment_id"], "PAY_AUTH_TEST")

    def test_21_backend_restart_and_persistence(self):
        """21. Payment records and processed events persist cleanly across database sessions and restarts."""
        p = Payment(
            id="PAY_PERSIST_TEST",
            stripe_session_id="cs_test_persist",
            amount=7.50,
            amount_cents=750,
            currency="usd",
            status="COMPLETED",
            created_at=utc_now(),
        )
        self.db.add(p)
        self.db.commit()

        # Simulate restart by creating a completely new DB session
        new_session = self.TestingSessionLocal()
        try:
            reloaded = new_session.query(Payment).filter(Payment.id == "PAY_PERSIST_TEST").first()
            self.assertIsNotNone(reloaded)
            self.assertEqual(reloaded.amount, 7.50)
            self.assertEqual(reloaded.status, "COMPLETED")
        finally:
            new_session.close()

    def test_22_booking_occupied_slot_rejected_with_409(self):
        """22. Attempting to book an occupied parking slot is rejected with HTTP 409 Conflict."""
        from backend.app.db.models import ParkingLot, ParkingSlot
        # Ensure parent lot exists
        lot = self.db.query(ParkingLot).filter(ParkingLot.id == "LOT_001").first()
        if not lot:
            lot = ParkingLot(
                id="LOT_001",
                name="Main Facility",
                total_slots=6,
                is_active=True,
            )
            self.db.add(lot)
            self.db.flush()

        slot_p2 = ParkingSlot(
            parking_lot_id="LOT_001",
            slot_id="P2",
            status="OCCUPIED",
        )
        self.db.add(slot_p2)
        self.db.commit()

        with patch.object(settings, "STRIPE_SECRET_KEY", "sk_test_mock_secret_key"):
            resp = self.client.post(
                "/api/payments/create-checkout-session",
                json={
                    "amount": 7.50,
                    "currency": "usd",
                    "lot_id": "LOT_001",
                    "slot_id": "P2",
                    "description": "Occupied Bay Test Reservation",
                },
            )
            self.assertEqual(resp.status_code, 409)
            data = resp.json()
            err_msg = data.get("error", {}).get("message") or data.get("detail", "")
            self.assertIn("occupied", err_msg.lower())


if __name__ == "__main__":
    unittest.main()

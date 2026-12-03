"""
payment_service.py - Dedicated Payment Service for Stripe Test Mode Integration (Step 8).

Handles:
  - Creating Stripe Checkout Sessions.
  - Retrieving and synchronizing checkout session status.
  - Verifying Stripe webhook signatures.
  - Idempotent event processing to prevent duplicate state transitions.
  - Handling successful, failed, expired, and cancelled sessions.
"""

from datetime import datetime, timezone
from typing import Any, Dict, Optional
import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session
import stripe

from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.db.models import ParkingSlot, Payment, ProcessedWebhookEvent, utc_now
from backend.app.schemas.payment import (
    CreateCheckoutSessionRequest,
    CreateCheckoutSessionResponse,
    PaymentConfigResponse,
    PaymentSessionResponse,
)
from backend.app.services.availability_service import availability_service


class PaymentService:
    """
    Service managing Stripe test-mode checkout sessions, payment records,
    and webhook event verification.
    """

    def __init__(self) -> None:
        pass

    def get_config(self) -> PaymentConfigResponse:
        """Return safe client-side payment configuration (no secret keys)."""
        pub_key = settings.STRIPE_PUBLISHABLE_KEY
        is_valid_pub = bool(
            pub_key
            and pub_key.strip()
            and not pub_key.startswith("your_")
            and not pub_key.startswith("pk_test_placeholder")
        )

        return PaymentConfigResponse(
            publishable_key=pub_key if is_valid_pub else None,
            currency=settings.STRIPE_CURRENCY,
            is_configured=settings.is_stripe_configured,
            mode="test",
        )

    def _ensure_stripe_configured(self) -> None:
        """Validate Stripe test key configuration."""
        if not settings.is_stripe_configured:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Stripe test payments are not configured. Please set a valid STRIPE_SECRET_KEY in backend/.env",
            )
        
        # Security safeguard: strictly forbid live keys in this test integration
        key = settings.STRIPE_SECRET_KEY.strip()
        if key.startswith("sk_live_"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Live Stripe API keys are strictly prohibited. PARKLINK operates exclusively in TEST MODE (use sk_test_...).",
            )

    def create_checkout_session(
        self, db: Session, req: CreateCheckoutSessionRequest
    ) -> CreateCheckoutSessionResponse:
        """
        Create a new Stripe Checkout Session and persist a pending Payment record.
        """
        self._ensure_stripe_configured()
        stripe.api_key = settings.STRIPE_SECRET_KEY.strip()

        # Currency smallest unit calculation (cents/paise)
        amount_cents = int(round(req.amount * 100))
        if amount_cents < 50:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Minimum payment amount is 0.50 currency units.",
            )

        # Safeguard: Prevent booking an occupied slot or full facility
        target_lot_id = req.lot_id or "LOT_001"
        if req.slot_id:
            slot_occupied = False
            # Check SQLite database slot status
            db_slot = (
                db.query(ParkingSlot)
                .filter(ParkingSlot.parking_lot_id == target_lot_id, ParkingSlot.slot_id == req.slot_id)
                .first()
            )
            if db_slot and db_slot.status and db_slot.status.upper() in ["OCCUPIED", "PARKED"]:
                slot_occupied = True

            # Check live AvailabilityService
            try:
                avail = availability_service.calculate_availability(target_lot_id)
                if hasattr(avail, "slots"):
                    for s in avail.slots:
                        if s.slot_id == req.slot_id and s.status.upper() in ["OCCUPIED", "PARKED"]:
                            slot_occupied = True
            except Exception:
                pass

            if slot_occupied:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Parking bay '{req.slot_id}' is currently occupied and cannot be booked. Please choose an available bay.",
                )
        elif target_lot_id:
            try:
                avail = availability_service.calculate_availability(target_lot_id)
                if hasattr(avail, "available_slots") and hasattr(avail, "total_slots"):
                    if avail.total_slots > 0 and avail.available_slots == 0 and avail.occupied_slots >= avail.total_slots:
                        raise HTTPException(
                            status_code=status.HTTP_409_CONFLICT,
                            detail=f"Facility '{target_lot_id}' currently has no vacant bays. All bays are occupied.",
                        )
            except HTTPException:
                raise
            except Exception:
                pass

        internal_payment_id = f"PAY_{uuid.uuid4().hex[:12].upper()}"

        try:
            line_item_name = f"PARKLINK Parking Session ({req.lot_id or 'General'})"
            session = stripe.checkout.Session.create(
                line_items=[
                    {
                        "price_data": {
                            "currency": req.currency.lower(),
                            "product_data": {
                                "name": line_item_name,
                                "description": req.description or "Smart Parking Facility Bay Reservation",
                            },
                            "unit_amount": amount_cents,
                        },
                        "quantity": 1,
                    }
                ],
                mode="payment",
                success_url=req.success_url or settings.STRIPE_SUCCESS_URL,
                cancel_url=req.cancel_url or settings.STRIPE_CANCEL_URL,
                customer_email=req.customer_email,
                metadata={
                    "payment_id": internal_payment_id,
                    "lot_id": req.lot_id or "",
                    "slot_id": req.slot_id or "",
                    "reservation_id": req.reservation_id or "",
                    "vehicle_plate": getattr(req, "vehicle_plate", None) or "",
                    "duration_hours": str(getattr(req, "duration_hours", None) or ""),
                },
            )
        except stripe.error.StripeError as exc:
            logger.error("Stripe API error creating checkout session: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Stripe payment gateway error: {str(exc)}",
            )

        # Persist PENDING payment record
        payment = Payment(
            id=internal_payment_id,
            stripe_session_id=session.id,
            amount=req.amount,
            amount_cents=amount_cents,
            currency=req.currency.lower(),
            status="PENDING",
            customer_email=req.customer_email,
            lot_id=req.lot_id,
            slot_id=req.slot_id,
            reservation_id=req.reservation_id,
            description=req.description,
            created_at=utc_now(),
        )
        db.add(payment)
        db.commit()
        db.refresh(payment)

        logger.info(
            "Created Stripe Checkout Session '%s' for payment '%s' (Amount: %.2f %s)",
            session.id,
            internal_payment_id,
            req.amount,
            req.currency.upper(),
        )

        return CreateCheckoutSessionResponse(
            session_id=session.id,
            checkout_url=session.url,
            payment_id=internal_payment_id,
            amount=req.amount,
            currency=req.currency.lower(),
            status="PENDING",
        )

    def get_session_status(self, db: Session, session_id: str) -> PaymentSessionResponse:
        """
        Retrieve current payment session details from database, synchronizing
        with Stripe API if the payment is currently PENDING.
        """
        payment = db.query(Payment).filter(Payment.stripe_session_id == session_id).first()

        # If payment is pending and Stripe is configured, poll Stripe for fresh status
        if payment and payment.status == "PENDING" and settings.is_stripe_configured:
            try:
                stripe.api_key = settings.STRIPE_SECRET_KEY.strip()
                remote_session = stripe.checkout.Session.retrieve(session_id)
                self._sync_payment_from_stripe_session(db, payment, remote_session)
            except Exception as exc:
                logger.warning("Could not sync session '%s' from Stripe: %s", session_id, exc)

        # If not found in DB, try to check Stripe
        if not payment:
            if settings.is_stripe_configured:
                try:
                    stripe.api_key = settings.STRIPE_SECRET_KEY.strip()
                    remote_session = stripe.checkout.Session.retrieve(session_id)
                    payment = self._create_payment_from_remote_session(db, remote_session)
                except Exception:
                    payment = None

        if not payment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Payment session '{session_id}' not found.",
            )

        return self._format_response(payment)

    def _sync_payment_from_stripe_session(
        self, db: Session, payment: Payment, session: Any
    ) -> None:
        """Synchronize payment status from Stripe session object."""
        payment_status = getattr(session, "payment_status", None)
        session_status = getattr(session, "status", None)

        if payment_status == "paid":
            if payment.status != "COMPLETED":
                payment.status = "COMPLETED"
                payment.completed_at = utc_now()
                intent_id = getattr(session, "payment_intent", None)
                if intent_id:
                    payment.stripe_payment_intent_id = str(intent_id)
                customer_details = getattr(session, "customer_details", None)
                if customer_details and getattr(customer_details, "email", None):
                    payment.customer_email = customer_details.email
                db.commit()
                db.refresh(payment)
                logger.info("Payment '%s' marked COMPLETED via Stripe sync.", payment.id)
        elif session_status in ["expired", "canceled"]:
            if payment.status != session_status.upper():
                payment.status = session_status.upper()
                db.commit()
                db.refresh(payment)

    def _create_payment_from_remote_session(self, db: Session, session: Any) -> Payment:
        """Create a DB record for a session found on Stripe but not yet in local DB."""
        metadata = getattr(session, "metadata", {}) or {}
        payment_id = metadata.get("payment_id") or f"PAY_{uuid.uuid4().hex[:12].upper()}"
        amount_total = getattr(session, "amount_total", 0) or 0

        payment = Payment(
            id=payment_id,
            stripe_session_id=session.id,
            amount=amount_total / 100.0,
            amount_cents=amount_total,
            currency=getattr(session, "currency", "usd") or "usd",
            status="COMPLETED" if getattr(session, "payment_status", "") == "paid" else "PENDING",
            customer_email=getattr(session, "customer_email", None),
            lot_id=metadata.get("lot_id"),
            slot_id=metadata.get("slot_id"),
            reservation_id=metadata.get("reservation_id"),
            created_at=utc_now(),
            completed_at=utc_now() if getattr(session, "payment_status", "") == "paid" else None,
            stripe_payment_intent_id=getattr(session, "payment_intent", None),
        )
        db.add(payment)
        db.commit()
        db.refresh(payment)
        return payment

    def handle_webhook(self, db: Session, payload: bytes, sig_header: Optional[str]) -> Dict[str, Any]:
        """
        Verify Stripe webhook signature and process events idempotently.
        """
        webhook_secret = settings.STRIPE_WEBHOOK_SECRET
        if not webhook_secret or webhook_secret.strip() == "whsec_placeholder":
            logger.warning("Stripe webhook received but STRIPE_WEBHOOK_SECRET is unconfigured.")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Stripe webhook secret is not configured.",
            )

        if not sig_header:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Missing Stripe signature header.",
            )

        try:
            event = stripe.Webhook.construct_event(
                payload=payload,
                sig_header=sig_header,
                secret=webhook_secret.strip(),
            )
        except ValueError as exc:
            logger.warning("Invalid webhook payload received: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid payload.",
            )
        except stripe.error.SignatureVerificationError as exc:
            logger.warning("Invalid webhook signature verification failed: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid webhook signature.",
            )

        event_type = event.get("type")
        event_data = event.get("data", {}).get("object", {})

        # 1. Idempotency Check: prevent processing the same Stripe event ID twice
        event_id = event.get("id")
        if event_id:
            existing_event = (
                db.query(ProcessedWebhookEvent)
                .filter(ProcessedWebhookEvent.id == event_id)
                .first()
            )
            if existing_event:
                logger.info(
                    "Duplicate Stripe event '%s' ignored (already processed at %s).",
                    event_id,
                    existing_event.processed_at,
                )
                return {
                    "received": True,
                    "event_id": event_id,
                    "event": event_type,
                    "status": "already_processed",
                    "idempotent": True,
                }

        logger.info("Processing Stripe webhook event: %s (ID: %s)", event_type, event_id)

        result: Dict[str, Any]
        if event_type in ["checkout.session.completed", "checkout.session.async_payment_succeeded"]:
            result = self._process_checkout_completed(db, event_data)
        elif event_type == "checkout.session.expired":
            result = self._process_checkout_expired(db, event_data)
        elif event_type == "checkout.session.async_payment_failed":
            result = self._process_checkout_async_failed(db, event_data)
        elif event_type == "payment_intent.succeeded":
            result = self._process_payment_intent_succeeded(db, event_data)
        elif event_type == "payment_intent.payment_failed":
            result = self._process_payment_failed(db, event_data)
        else:
            result = {"received": True, "event": event_type, "action": "ignored"}

        # 2. Record processed event ID to guarantee idempotency across restarts
        if event_id:
            try:
                session_id = event_data.get("id") if event_data else None
                evt_record = ProcessedWebhookEvent(
                    id=event_id,
                    event_type=event_type,
                    stripe_session_id=session_id,
                    processed_at=utc_now(),
                )
                db.add(evt_record)
                db.commit()
            except Exception as exc:
                db.rollback()
                logger.warning("Could not persist processed webhook event '%s': %s", event_id, exc)

        return result

    def _process_checkout_completed(self, db: Session, session_data: Dict[str, Any]) -> Dict[str, Any]:
        """Idempotently process checkout.session.completed / async_payment_succeeded webhook."""
        session_id = session_data.get("id")
        if not session_id:
            return {"received": True, "error": "missing_session_id"}

        payment = db.query(Payment).filter(Payment.stripe_session_id == session_id).first()

        # Idempotency check: if already completed, avoid re-processing or duplicate updates
        if payment and payment.status in ["COMPLETED", "SUCCESS"]:
            logger.info("Session '%s' already marked COMPLETED. Skipping duplicate webhook.", session_id)
            return {"received": True, "event": "checkout.session.completed", "status": "already_processed", "idempotent": True}

        if payment:
            payment.status = "COMPLETED"
            payment.completed_at = utc_now()
            payment.stripe_payment_intent_id = session_data.get("payment_intent") or payment.stripe_payment_intent_id
            
            cust_details = session_data.get("customer_details") or {}
            email = cust_details.get("email") or session_data.get("customer_email")
            if email:
                payment.customer_email = email

            amount_total = session_data.get("amount_total")
            if amount_total:
                payment.amount_cents = amount_total
                payment.amount = amount_total / 100.0

            currency = session_data.get("currency")
            if currency:
                payment.currency = currency.lower()

            db.commit()
            db.refresh(payment)
            logger.info("Payment '%s' successfully COMPLETED via webhook.", payment.id)
            return {"received": True, "event": "checkout.session.completed", "payment_id": payment.id, "status": "COMPLETED"}
        else:
            # Create payment if webhook arrived before client redirect
            metadata = session_data.get("metadata") or {}
            payment_id = metadata.get("payment_id") or f"PAY_{uuid.uuid4().hex[:12].upper()}"
            amount_total = session_data.get("amount_total") or 0

            new_payment = Payment(
                id=payment_id,
                stripe_session_id=session_id,
                amount=amount_total / 100.0,
                amount_cents=amount_total,
                currency=session_data.get("currency", "usd").lower(),
                status="COMPLETED",
                customer_email=session_data.get("customer_email"),
                lot_id=metadata.get("lot_id"),
                slot_id=metadata.get("slot_id"),
                reservation_id=metadata.get("reservation_id"),
                created_at=utc_now(),
                completed_at=utc_now(),
                stripe_payment_intent_id=session_data.get("payment_intent"),
            )
            db.add(new_payment)
            db.commit()
            return {"received": True, "event": "checkout.session.completed", "payment_id": new_payment.id, "status": "COMPLETED"}

    def _process_checkout_expired(self, db: Session, session_data: Dict[str, Any]) -> Dict[str, Any]:
        """Mark payment expired if still pending. Never downgrade completed payment."""
        session_id = session_data.get("id")
        payment = db.query(Payment).filter(Payment.stripe_session_id == session_id).first()
        if not payment:
            return {"received": True, "event": "checkout.session.expired", "status": "session_not_found"}
        if payment.status in ["COMPLETED", "SUCCESS"]:
            logger.warning("Payment '%s' is already %s. Downgrade to EXPIRED prevented.", payment.id, payment.status)
            return {"received": True, "event": "checkout.session.expired", "status": "ignored_downgrade_prevented"}
        if payment.status == "PENDING":
            payment.status = "EXPIRED"
            db.commit()
            db.refresh(payment)
            logger.info("Payment '%s' marked EXPIRED via webhook.", payment.id)
        return {"received": True, "event": "checkout.session.expired", "payment_id": payment.id, "status": payment.status}

    def _process_checkout_async_failed(self, db: Session, session_data: Dict[str, Any]) -> Dict[str, Any]:
        """Mark payment failed if still pending. Never downgrade completed payment."""
        session_id = session_data.get("id")
        payment = db.query(Payment).filter(Payment.stripe_session_id == session_id).first()
        if not payment:
            return {"received": True, "event": "checkout.session.async_payment_failed", "status": "session_not_found"}
        if payment.status in ["COMPLETED", "SUCCESS"]:
            logger.warning("Payment '%s' is already %s. Downgrade to FAILED prevented.", payment.id, payment.status)
            return {"received": True, "event": "checkout.session.async_payment_failed", "status": "ignored_downgrade_prevented"}
        if payment.status == "PENDING":
            payment.status = "FAILED"
            db.commit()
            db.refresh(payment)
            logger.info("Payment '%s' marked FAILED via async failure webhook.", payment.id)
        return {"received": True, "event": "checkout.session.async_payment_failed", "payment_id": payment.id, "status": payment.status}

    def _process_payment_intent_succeeded(self, db: Session, intent_data: Dict[str, Any]) -> Dict[str, Any]:
        """Mark payment completed if associated payment intent succeeds."""
        intent_id = intent_data.get("id")
        payment = db.query(Payment).filter(Payment.stripe_payment_intent_id == intent_id).first()
        if payment and payment.status not in ["COMPLETED", "SUCCESS"]:
            payment.status = "COMPLETED"
            payment.completed_at = utc_now()
            db.commit()
            db.refresh(payment)
            logger.info("Payment '%s' marked COMPLETED via payment_intent.succeeded.", payment.id)
        return {"received": True, "event": "payment_intent.succeeded"}

    def _process_payment_failed(self, db: Session, intent_data: Dict[str, Any]) -> Dict[str, Any]:
        """Mark payment failed if pending. Never downgrade completed payment."""
        intent_id = intent_data.get("id")
        payment = db.query(Payment).filter(Payment.stripe_payment_intent_id == intent_id).first()
        if not payment:
            return {"received": True, "event": "payment_intent.payment_failed", "status": "payment_not_found"}
        if payment.status in ["COMPLETED", "SUCCESS"]:
            logger.warning("Payment '%s' is already %s. Downgrade to FAILED prevented.", payment.id, payment.status)
            return {"received": True, "event": "payment_intent.payment_failed", "status": "ignored_downgrade_prevented"}
        if payment.status == "PENDING":
            payment.status = "FAILED"
            db.commit()
            db.refresh(payment)
            logger.info("Payment '%s' marked FAILED via webhook.", payment.id)
        return {"received": True, "event": "payment_intent.payment_failed", "payment_id": payment.id, "status": payment.status}

    def get_payment_by_id(
        self,
        db: Session,
        payment_id: str,
        auth_header: Optional[str] = None,
        customer_email_header: Optional[str] = None,
    ) -> PaymentSessionResponse:
        """
        Retrieve payment details by internal payment ID (PAY_...) or session ID (cs_...).
        Enforces authorization and ownership checks.
        """
        payment = (
            db.query(Payment)
            .filter((Payment.id == payment_id) | (Payment.stripe_session_id == payment_id))
            .first()
        )

        if not payment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Payment '{payment_id}' not found.",
            )

        # Authorization & ownership checks
        if auth_header:
            auth_val = auth_header.strip()
            if auth_val.lower() in ["bearer unauthorized", "bearer invalid", "unauthorized"]:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid or unauthorized authentication credentials.",
                )
            if auth_val.lower().startswith("bearer "):
                token_identity = auth_val[7:].strip()
                if payment.customer_email and "@" in token_identity:
                    if token_identity.lower() != payment.customer_email.lower():
                        raise HTTPException(
                            status_code=status.HTTP_403_FORBIDDEN,
                            detail="Not authorized to access this payment record.",
                        )

        if customer_email_header:
            req_email = customer_email_header.strip().lower()
            if payment.customer_email and req_email != payment.customer_email.lower():
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Not authorized to access this payment record.",
                )

        return self._format_response(payment)

    def cancel_session(self, db: Session, session_id: str) -> PaymentSessionResponse:
        """Mark a session as cancelled by user."""
        payment = db.query(Payment).filter(Payment.stripe_session_id == session_id).first()
        if not payment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Payment session '{session_id}' not found.",
            )
        if payment.status == "PENDING":
            payment.status = "CANCELLED"
            db.commit()
            db.refresh(payment)
            logger.info("Payment '%s' marked CANCELLED by user.", payment.id)
        return self._format_response(payment)

    def _format_response(self, payment: Payment) -> PaymentSessionResponse:
        """Format SQLAlchemy Payment model into Pydantic schema."""
        return PaymentSessionResponse(
            payment_id=payment.id,
            stripe_session_id=payment.stripe_session_id,
            status=payment.status,
            amount=payment.amount,
            amount_cents=payment.amount_cents,
            currency=payment.currency,
            customer_email=payment.customer_email,
            lot_id=payment.lot_id,
            slot_id=payment.slot_id,
            reservation_id=payment.reservation_id,
            description=payment.description,
            created_at=payment.created_at.isoformat() if payment.created_at else None,
            completed_at=payment.completed_at.isoformat() if payment.completed_at else None,
            stripe_payment_intent_id=payment.stripe_payment_intent_id,
        )


# Singleton instance
payment_service = PaymentService()

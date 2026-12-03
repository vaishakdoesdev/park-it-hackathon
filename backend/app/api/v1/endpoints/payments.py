"""
payments.py - Stripe Test Mode Payment API Endpoints (Step 8).

Implements:
  - GET  /api/payments/config
  - POST /api/payments/create-checkout-session
  - GET  /api/payments/session/{session_id}
  - POST /api/payments/session/{session_id}/cancel
  - POST /api/payments/webhook
"""

from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.schemas.payment import (
    CreateCheckoutSessionRequest,
    CreateCheckoutSessionResponse,
    PaymentConfigResponse,
    PaymentSessionResponse,
    VerifySessionResponse,
)
from backend.app.services.payment_service import payment_service

router = APIRouter(prefix="/payments", tags=["Payments"])


@router.get(
    "/config",
    response_model=PaymentConfigResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Stripe Client Configuration",
    description="Retrieve Stripe test mode publishable key and active currency (safe for browser exposure).",
)
def get_payment_config() -> PaymentConfigResponse:
    """Retrieve browser-safe Stripe payment configuration."""
    return payment_service.get_config()


@router.post(
    "/create-checkout-session",
    response_model=CreateCheckoutSessionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create Stripe Checkout Session",
    description="Create a test-mode Stripe Checkout session and persist a pending payment record.",
)
def create_checkout_session(
    request: CreateCheckoutSessionRequest,
    db: Session = Depends(get_db),
) -> CreateCheckoutSessionResponse:
    """Create a Stripe Checkout session and return redirect URL."""
    return payment_service.create_checkout_session(db, request)


@router.get(
    "/verify-session/{session_id}",
    response_model=VerifySessionResponse,
    status_code=status.HTTP_200_OK,
    summary="Verify Payment Session",
    description="Frontend compatibility endpoint to verify payment session completion status.",
)
def verify_payment_session(
    session_id: str,
    db: Session = Depends(get_db),
) -> VerifySessionResponse:
    """Verify Stripe payment session status for frontend compatibility."""
    res = payment_service.get_session_status(db, session_id)
    is_verified = (res.status == "COMPLETED")
    return VerifySessionResponse(
        verified=is_verified,
        status=res.status,
        payment_id=res.payment_id,
        sessionId=res.stripe_session_id,
        amount=res.amount,
        currency=res.currency,
        lot_id=res.lot_id,
        verifiedByBackend=True,
    )


@router.get(
    "/session/{session_id}",
    response_model=PaymentSessionResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Payment Session Status",
    description="Retrieve current status, amounts, and completion state for a Stripe Checkout session.",
)
def get_session_status(
    session_id: str,
    db: Session = Depends(get_db),
) -> PaymentSessionResponse:
    """Retrieve payment session status by Stripe session ID."""
    return payment_service.get_session_status(db, session_id)


@router.post(
    "/session/{session_id}/cancel",
    response_model=PaymentSessionResponse,
    status_code=status.HTTP_200_OK,
    summary="Cancel Pending Checkout Session",
    description="Mark a pending payment session as cancelled by the user.",
)
def cancel_checkout_session(
    session_id: str,
    db: Session = Depends(get_db),
) -> PaymentSessionResponse:
    """Cancel a pending checkout session."""
    return payment_service.cancel_session(db, session_id)


@router.post(
    "/webhook",
    status_code=status.HTTP_200_OK,
    summary="Stripe Webhook Listener",
    description="Receive, verify, and idempotently process official Stripe webhook events.",
)
async def stripe_webhook(
    request: Request,
    stripe_signature: str = Header(None, alias="stripe-signature"),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Process incoming Stripe webhook events."""
    payload = await request.body()
    return payment_service.handle_webhook(db, payload, stripe_signature)


@router.get(
    "/{payment_id}",
    response_model=PaymentSessionResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Payment Status by ID",
    description="Retrieve verified payment details by internal payment ID or Stripe session ID with ownership validation.",
)
def get_payment_details(
    payment_id: str,
    authorization: Optional[str] = Header(None, alias="authorization"),
    x_customer_email: Optional[str] = Header(None, alias="x-customer-email"),
    db: Session = Depends(get_db),
) -> PaymentSessionResponse:
    """Retrieve payment details for a specific payment ID or session ID."""
    return payment_service.get_payment_by_id(
        db,
        payment_id=payment_id,
        auth_header=authorization,
        customer_email_header=x_customer_email,
    )

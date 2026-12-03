"""
payment.py - Pydantic Schemas for Stripe Test Mode Payment Integration (Step 8).

Defines request and response validation models for Stripe Checkout sessions,
payment status inquiries, configuration exposure, and webhook processing.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator, model_validator


class CreateCheckoutSessionRequest(BaseModel):
    """Payload to initiate a Stripe Checkout session."""
    amount: float = Field(..., gt=0.0, le=100000.0, description="Payment amount in decimal currency units")
    currency: str = Field(default="usd", min_length=3, max_length=3, description="Three-letter ISO currency code (e.g. inr, usd)")
    lot_id: Optional[str] = Field(default="LOT_001", description="Associated parking lot facility")
    location_id: Optional[str] = Field(None, description="Compatibility alias for lot_id used by frontend")
    slot_id: Optional[str] = Field(None, description="Associated parking bay identifier (optional)")
    reservation_id: Optional[str] = Field(None, description="Associated reservation reference (optional)")
    vehicle_plate: Optional[str] = Field(None, description="Karnataka vehicle license plate (e.g. KA09MN4821)")
    duration_hours: Optional[int] = Field(None, ge=1, le=24, description="Booking duration in hours")
    payment_method: Optional[str] = Field(None, description="Client selected payment method display string")
    customer_email: Optional[str] = Field(None, description="Customer email address for Stripe receipt")
    description: Optional[str] = Field(default=None, description="Item description for checkout page")
    success_url: Optional[str] = Field(None, description="Custom client success return URL")
    cancel_url: Optional[str] = Field(None, description="Custom client cancellation return URL")

    @model_validator(mode="after")
    def resolve_lot_and_description(self) -> "CreateCheckoutSessionRequest":
        # Map location_id to lot_id if supplied
        if self.location_id and (not self.lot_id or self.lot_id == "LOT_001"):
            self.lot_id = self.location_id
        if not self.description:
            plate_info = f" [{self.vehicle_plate}]" if self.vehicle_plate else ""
            self.description = f"PARKit Smart Parking ({self.lot_id or 'General'}){plate_info}"
        return self

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, v: str) -> str:
        return v.strip().lower()


class CreateCheckoutSessionResponse(BaseModel):
    """Response returned upon successful creation of a Stripe Checkout session."""
    session_id: str = Field(..., description="Stripe Checkout session ID (cs_test_...)")
    sessionId: Optional[str] = Field(None, description="CamelCase alias for frontend")
    checkout_url: str = Field(..., description="Stripe hosted checkout redirect URL")
    payment_id: str = Field(..., description="Internal PARKLINK payment reference (PAY_...)")
    amount: float = Field(..., description="Payment amount in decimal currency units")
    currency: str = Field(..., description="ISO currency code")
    status: str = Field(..., description="Initial payment record status (PENDING)")

    @model_validator(mode="after")
    def populate_session_id_alias(self) -> "CreateCheckoutSessionResponse":
        self.sessionId = self.session_id
        return self


class VerifySessionResponse(BaseModel):
    """Detailed verification response expected by paymentService.verifyPaymentSession()."""
    verified: bool = Field(..., description="True if payment status is COMPLETED or paid")
    status: str = Field(..., description="Payment status: COMPLETED, PENDING, FAILED, etc.")
    payment_id: Optional[str] = Field(None, description="Internal payment ID")
    sessionId: str = Field(..., description="Stripe Checkout session ID")
    amount: float = Field(..., description="Payment amount in decimal units")
    currency: str = Field(..., description="Currency code")
    lot_id: Optional[str] = Field(None, description="Associated parking lot")
    verifiedByBackend: bool = Field(default=True, description="Signed by backend verification engine")


class UserPaymentItem(BaseModel):
    """Past payment transaction receipt formatted for driver payment history."""
    id: str = Field(..., description="Unique receipt reference")
    transactionId: str = Field(..., description="Stripe session or payment intent ID")
    amount: float = Field(..., description="Charged amount")
    currency: str = Field(default="INR", description="Currency symbol/code")
    status: str = Field(..., description="Payment status: COMPLETED, PENDING, FAILED")
    date: str = Field(..., description="ISO timestamp")
    locationId: Optional[str] = Field(None, description="Associated parking lot facility")
    vehiclePlate: Optional[str] = Field(None, description="License plate")
    durationHours: Optional[int] = Field(None, description="Parked duration in hours")
    paymentMethod: str = Field(default="Stripe Test Mode", description="Payment rail")


class PaymentSessionResponse(BaseModel):
    """Detailed payment record and session status response."""
    payment_id: str = Field(..., description="Internal payment ID")
    stripe_session_id: str = Field(..., description="Stripe Checkout session ID")
    status: str = Field(..., description="Payment status: PENDING, COMPLETED, FAILED, CANCELLED, EXPIRED")
    amount: float = Field(..., description="Payment amount in decimal units")
    amount_cents: int = Field(..., description="Amount in smallest currency unit")
    currency: str = Field(..., description="Currency code")
    customer_email: Optional[str] = Field(None, description="Customer email")
    lot_id: Optional[str] = Field(None, description="Associated parking lot")
    slot_id: Optional[str] = Field(None, description="Associated parking slot")
    reservation_id: Optional[str] = Field(None, description="Associated reservation reference")
    description: Optional[str] = Field(None, description="Payment description")
    created_at: Optional[str] = Field(None, description="ISO timestamp of creation")
    completed_at: Optional[str] = Field(None, description="ISO timestamp of payment completion")
    stripe_payment_intent_id: Optional[str] = Field(None, description="Stripe PaymentIntent ID")


class PaymentConfigResponse(BaseModel):
    """Safe client-side payment configuration."""
    publishable_key: Optional[str] = Field(None, description="Stripe publishable test key (safe for browser)")
    currency: str = Field("usd", description="Configured default currency")
    is_configured: bool = Field(False, description="Whether Stripe test mode is active with valid keys")
    mode: str = Field("test", description="Stripe operating mode (strictly 'test')")

"""
users.py - User Profile, Payments, Sessions, and Vehicles Endpoints.
"""

import uuid
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.db.models import Payment, utc_now
from backend.app.schemas.payment import UserPaymentItem

router = APIRouter(prefix="/users", tags=["Users"])

_SAVED_VEHICLES: List[Dict[str, Any]] = []


@router.get(
    "/me/payments",
    response_model=List[UserPaymentItem],
    status_code=status.HTTP_200_OK,
    summary="Get Current User Payment History",
    description="Retrieve all past Stripe checkout records for the driver profile.",
)
def get_user_payments(db: Session = Depends(get_db)) -> List[UserPaymentItem]:
    """Retrieve driver payment history records."""
    payments = db.query(Payment).order_by(Payment.created_at.desc()).all()
    items: List[UserPaymentItem] = []
    for p in payments:
        items.append(
            UserPaymentItem(
                id=p.id,
                transactionId=p.stripe_session_id or p.id,
                amount=p.amount,
                currency=p.currency.upper() if p.currency else "INR",
                status=p.status,
                date=p.created_at.isoformat() if p.created_at else "",
                locationId=p.lot_id or "LOT_001",
                vehiclePlate="KA-09-MA-1234",
                durationHours=2,
                paymentMethod="Stripe Test Mode",
            )
        )
    return items


@router.get(
    "/me/sessions/active",
    status_code=status.HTTP_200_OK,
    summary="Get Active Parking Session",
    description="Retrieve current active session for the logged in user or null.",
)
def get_active_session() -> Optional[Dict[str, Any]]:
    """Return active session or None."""
    return None


@router.get(
    "/me/sessions",
    status_code=status.HTTP_200_OK,
    summary="Get Historical Parking Sessions",
    description="Retrieve parking session history.",
)
def get_all_sessions() -> List[Dict[str, Any]]:
    """Return past user sessions."""
    return []


@router.get(
    "/me/vehicles",
    status_code=status.HTTP_200_OK,
    summary="Get Registered Vehicles",
    description="Retrieve vehicles registered to the user profile.",
)
def get_vehicles() -> List[Dict[str, Any]]:
    """Return saved vehicles list."""
    return _SAVED_VEHICLES


@router.post(
    "/me/vehicles",
    status_code=status.HTTP_201_CREATED,
    summary="Register New Vehicle",
    description="Register a new vehicle for the user profile.",
)
def add_vehicle(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Save vehicle registration."""
    veh_id = payload.get("id") or f"veh_{uuid.uuid4().hex[:8]}"
    veh_data = {
        **payload,
        "id": veh_id,
        "createdAt": utc_now().isoformat(),
    }
    _SAVED_VEHICLES.append(veh_data)
    return veh_data


@router.put(
    "/me/vehicles/{vehicle_id}",
    status_code=status.HTTP_200_OK,
    summary="Update Vehicle",
    description="Update vehicle details.",
)
def update_vehicle(vehicle_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Update vehicle registration."""
    for idx, v in enumerate(_SAVED_VEHICLES):
        if v.get("id") == vehicle_id:
            _SAVED_VEHICLES[idx].update(payload)
            return _SAVED_VEHICLES[idx]
    payload["id"] = vehicle_id
    _SAVED_VEHICLES.append(payload)
    return payload


@router.delete(
    "/me/vehicles/{vehicle_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete Vehicle",
    description="Remove registered vehicle.",
)
def delete_vehicle(vehicle_id: str) -> Dict[str, Any]:
    """Delete vehicle registration."""
    global _SAVED_VEHICLES
    _SAVED_VEHICLES = [v for v in _SAVED_VEHICLES if v.get("id") != vehicle_id]
    return {"status": "deleted", "id": vehicle_id}

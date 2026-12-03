"""
admin.py - Protected Admin API Endpoints for PARKIT.

All endpoints except /login and /logout require a valid HTTP-only admin session cookie
(or Bearer token fallback) verified via require_admin_session.
"""

import asyncio
from datetime import date
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.orm import Session

from backend.app.core.admin_auth import (
    create_session_token,
    require_admin_session,
    verify_admin_credentials,
)
from backend.app.core.config import settings
from backend.app.db.session import get_db
from backend.app.schemas.admin import (
    AdminLoginRequest,
    GrantAccessRequest,
    LocationRegisterRequest,
    LocationUpdateRequest,
    NotificationActionRequest,
    SlotConfirmRequest,
    SpaceControlRequest,
)
from backend.app.services.admin_service import admin_service
from backend.app.services.vision_service import vision_service

router = APIRouter(prefix="/admin", tags=["Admin"])


# ------------------------------------------------------------------
# 1. Authentication (Single Admin Account via Env Vars)
# ------------------------------------------------------------------

@router.post("/login", summary="Admin Login")
def admin_login(
    payload: AdminLoginRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Validate admin credentials against env vars and issue HTTP-only session cookie."""
    if not verify_admin_credentials(payload.username, payload.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid admin username or password.",
        )

    token = create_session_token(payload.username)
    response.set_cookie(
        key=settings.SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=settings.SESSION_COOKIE_SECURE,
        samesite=settings.SESSION_COOKIE_SAMESITE,
        max_age=settings.SESSION_EXPIRE_SECONDS,
        path="/",
    )

    reg = admin_service.get_registration_status(db)
    admin_service.record_activity(
        db,
        activity_type="ADMIN_LOGIN",
        description="Admin logged in successfully.",
        actor="admin",
        lot_id=reg["lot_id"],
    )
    db.commit()

    return {
        "authenticated": True,
        "username": settings.ADMIN_USERNAME,
        "registration_completed": reg["registration_completed"],
        "redirect_to": reg["redirect_to"],
    }


@router.post("/logout", summary="Admin Logout")
def admin_logout(response: Response, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Destroy the admin session cookie."""
    response.delete_cookie(key=settings.SESSION_COOKIE_NAME, path="/")
    admin_service.record_activity(
        db,
        activity_type="ADMIN_LOGOUT",
        description="Admin logged out.",
        actor="admin",
    )
    db.commit()
    return {"authenticated": False, "message": "Logged out successfully."}


@router.get("/session", summary="Get Current Admin Session")
def get_admin_session(
    session: Dict[str, Any] = Depends(require_admin_session),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Return current authenticated admin session and registration status."""
    reg = admin_service.get_registration_status(db)
    return {
        "authenticated": True,
        "username": session["sub"],
        "expires_at": session["exp"],
        "registration_completed": reg["registration_completed"],
        "redirect_to": reg["redirect_to"],
    }


# ------------------------------------------------------------------
# 2. First-Time Location Registration & Location Details
# ------------------------------------------------------------------

@router.get("/registration/status", summary="Check Initial Location Registration Status")
def get_registration_status(
    _: Dict[str, Any] = Depends(require_admin_session),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return admin_service.get_registration_status(db)


@router.post("/registration", status_code=status.HTTP_201_CREATED, summary="Register Parking Location (First-Time)")
def register_location(
    payload: LocationRegisterRequest,
    _: Dict[str, Any] = Depends(require_admin_session),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    lot = admin_service.register_location(
        db,
        name=payload.name,
        address=payload.address,
        google_maps_url=payload.google_maps_url,
        total_slots=payload.total_slots,
    )
    return admin_service.get_location_details(db, lot.id)


@router.get("/location", summary="Get Parking Location Details")
def get_location_details(
    lot_id: Optional[str] = Query(None),
    _: Dict[str, Any] = Depends(require_admin_session),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return admin_service.get_location_details(db, lot_id=lot_id)


@router.put("/location", summary="Edit Parking Location Details")
def update_location_details(
    payload: LocationUpdateRequest,
    lot_id: Optional[str] = Query(None),
    _: Dict[str, Any] = Depends(require_admin_session),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return admin_service.update_location_details(
        db,
        name=payload.name,
        address=payload.address,
        google_maps_url=payload.google_maps_url,
        total_slots=payload.total_slots,
        lot_id=lot_id,
    )


@router.post("/location/photos", status_code=status.HTTP_201_CREATED, summary="Upload Parking Area Photographs")
async def upload_location_photos(
    files: List[UploadFile] = File(...),
    lot_id: Optional[str] = Query(None),
    _: Dict[str, Any] = Depends(require_admin_session),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    saved = await admin_service.save_location_photos(db, files, lot_id=lot_id)
    return {"uploaded": saved, "count": len(saved)}


@router.get("/location/photos/{photo_id}", summary="Retrieve Uploaded Parking Photo")
def get_location_photo(
    photo_id: str,
    _: Dict[str, Any] = Depends(require_admin_session),
    db: Session = Depends(get_db),
):
    rec = admin_service.get_photo_record(db, photo_id)
    return FileResponse(rec.file_path, media_type=rec.content_type, filename=rec.filename)


@router.delete("/location/photos/{photo_id}", summary="Delete Uploaded Parking Photo")
def delete_location_photo(
    photo_id: str,
    _: Dict[str, Any] = Depends(require_admin_session),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return admin_service.delete_location_photo(db, photo_id)


# ------------------------------------------------------------------
# 3. Dashboard Summary & Live Camera Feed
# ------------------------------------------------------------------

@router.get("/dashboard", summary="Get Admin Dashboard Metrics and State")
def get_dashboard(
    lot_id: Optional[str] = Query(None),
    _: Dict[str, Any] = Depends(require_admin_session),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return admin_service.get_dashboard_summary(db, lot_id=lot_id)


@router.get("/camera/frame", summary="Get Latest Camera Frame Snapshot (JPEG)")
def get_camera_frame(_: Dict[str, Any] = Depends(require_admin_session)):
    frame_bytes = vision_service.get_latest_frame_jpeg()
    if not frame_bytes:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Camera feed is currently unavailable or no frame has been captured yet.",
        )
    return Response(content=frame_bytes, media_type="image/jpeg")


@router.post("/camera/start", summary="Initialize Vision Camera Worker")
def start_admin_camera(
    _: Dict[str, Any] = Depends(require_admin_session),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Start the existing VisionService camera worker if not already running."""
    if vision_service.is_worker_running:
        return {"started": True, "already_running": True, "message": "Camera worker is already running."}
    ok, msg = vision_service.start_worker()
    if not ok:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=msg)
    admin_service.record_activity(
        db,
        activity_type="CAMERA_STARTED",
        description="Admin initialized the live camera worker.",
        actor="admin",
    )
    db.commit()
    return {"started": True, "already_running": False, "message": msg}


@router.get("/camera/stream", summary="Live MJPEG Camera Stream")
async def get_camera_stream(_: Dict[str, Any] = Depends(require_admin_session)):
    if not vision_service.get_latest_frame_jpeg() and not vision_service.is_connected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Camera stream is unavailable.",
        )

    async def mjpeg_generator():
        while True:
            frame_bytes = vision_service.get_latest_frame_jpeg()
            if frame_bytes:
                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n\r\n" + frame_bytes + b"\r\n"
                )
            await asyncio.sleep(0.2)

    return StreamingResponse(
        mjpeg_generator(),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


# ------------------------------------------------------------------
# 4. Parking Grid & Uncertainty Notifications
# ------------------------------------------------------------------

@router.get("/spaces", summary="Get Parking Lot Grid")
def get_parking_spaces(
    lot_id: Optional[str] = Query(None),
    _: Dict[str, Any] = Depends(require_admin_session),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    spaces = admin_service.get_parking_grid(db, lot_id=lot_id)
    return {"spaces": spaces, "total": len(spaces)}


@router.post("/spaces/{slot_id}/confirm", summary="Manually Confirm Parking Space Status")
def confirm_parking_space(
    slot_id: str,
    payload: SlotConfirmRequest,
    lot_id: Optional[str] = Query(None),
    _: Dict[str, Any] = Depends(require_admin_session),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return admin_service.confirm_slot_status(db, slot_id, payload.decision, lot_id=lot_id)


@router.patch("/spaces/{slot_id}/controls", summary="Update Space Booking Control (Stop/Resume/Reserve/Release)")
def update_space_control(
    slot_id: str,
    payload: SpaceControlRequest,
    lot_id: Optional[str] = Query(None),
    _: Dict[str, Any] = Depends(require_admin_session),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return admin_service.update_space_control(db, slot_id, payload.action, lot_id=lot_id)


@router.get("/notifications", summary="List Uncertainty Notifications")
def get_notifications(
    status_filter: Optional[str] = Query("UNRESOLVED", alias="status"),
    lot_id: Optional[str] = Query(None),
    _: Dict[str, Any] = Depends(require_admin_session),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    items = admin_service.list_notifications(db, status_filter=status_filter, lot_id=lot_id)
    return {"notifications": items, "count": len(items)}


@router.post("/notifications/{notification_id}/action", summary="Resolve or Inspect Uncertainty Notification")
def act_on_notification(
    notification_id: str,
    payload: NotificationActionRequest,
    _: Dict[str, Any] = Depends(require_admin_session),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return admin_service.handle_notification_action(db, notification_id, payload.action)


# ------------------------------------------------------------------
# 5. Manage Parking Access
# ------------------------------------------------------------------

@router.get("/access", summary="List Parking Access Records")
def list_access_records(
    status_filter: Optional[str] = Query(None, alias="status"),
    lot_id: Optional[str] = Query(None),
    _: Dict[str, Any] = Depends(require_admin_session),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    records = admin_service.list_access_records(db, status_filter=status_filter, lot_id=lot_id)
    return {"records": records, "count": len(records)}


@router.post("/access/grant", status_code=status.HTTP_201_CREATED, summary="Grant Parking Access")
def grant_parking_access(
    payload: GrantAccessRequest,
    lot_id: Optional[str] = Query(None),
    _: Dict[str, Any] = Depends(require_admin_session),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return admin_service.grant_access(
        db,
        subject_name=payload.subject_name,
        slot_id=payload.slot_id,
        subject_contact=payload.subject_contact,
        vehicle_plate=payload.vehicle_plate,
        notes=payload.notes,
        lot_id=lot_id,
    )


@router.post("/access/{access_id}/revoke", summary="Revoke Parking Access")
def revoke_parking_access(
    access_id: str,
    _: Dict[str, Any] = Depends(require_admin_session),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return admin_service.revoke_access(db, access_id)


# ------------------------------------------------------------------
# 6. Transaction History & Monthly Earnings
# ------------------------------------------------------------------

@router.get("/transactions", summary="List Historical Transactions")
def list_transactions(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort_order: str = Query("desc", pattern="^(asc|desc)$"),
    payment_status: Optional[str] = Query(None),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    search: Optional[str] = Query(None),
    space_id: Optional[str] = Query(None),
    month: Optional[str] = Query(None),
    lot_id: Optional[str] = Query(None),
    _: Dict[str, Any] = Depends(require_admin_session),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return admin_service.list_transactions(
        db,
        page=page,
        page_size=page_size,
        sort_order=sort_order,
        payment_status=payment_status,
        start_date=start_date or date_from,
        end_date=end_date or date_to,
        search=search,
        space_id=space_id,
        month=month,
        lot_id=lot_id,
    )


@router.get("/transactions/{transaction_id}", summary="Get Individual Transaction Details")
def get_transaction(
    transaction_id: str,
    _: Dict[str, Any] = Depends(require_admin_session),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return admin_service.get_transaction_by_id(db, transaction_id)


@router.get("/earnings/monthly", summary="Get Monthly Earnings Summary")
def get_monthly_earnings(
    year: Optional[int] = Query(None, ge=2020, le=2100),
    month: Optional[str] = Query(None),
    lot_id: Optional[str] = Query(None),
    _: Dict[str, Any] = Depends(require_admin_session),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    month_int: Optional[int] = None
    month_str: Optional[str] = None
    if month:
        if "-" in month:
            month_str = month
        elif month.isdigit():
            month_int = int(month)
    return admin_service.get_monthly_earnings(db, year=year, month=month_int, month_str=month_str, lot_id=lot_id)


# ------------------------------------------------------------------
# 7. Recent Activity
# ------------------------------------------------------------------

@router.get("/activity", summary="Get Recent Admin and System Activity")
def get_recent_activity(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    lot_id: Optional[str] = Query(None),
    _: Dict[str, Any] = Depends(require_admin_session),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return admin_service.list_recent_activity(db, limit=limit, offset=offset, lot_id=lot_id)

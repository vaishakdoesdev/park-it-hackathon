"""
admin_service.py - Core Business Logic for PARKIT Admin Backend.

Handles:
  - First-time parking location registration & editing
  - Validated photo uploads
  - Dashboard 6 real summary metrics
  - Parking lot grid & manual occupancy confirmation
  - Uncertainty notification lifecycle (create & resolve: EMPTY / OCCUPIED / CHECK_CAMERA_FEED)
  - Parking access management (view, grant, revoke)
  - Transaction history (pagination, sorting, filtering) & Decimal monthly earnings
  - Immutable recent activity audit log
"""

from datetime import date, datetime, time, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import uuid

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import asc, desc, func
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.db.models import (
    LocationPhoto,
    ParkingAccessRecord,
    ParkingLot,
    ParkingSlot,
    RecentActivity,
    TransactionRecord,
    UncertaintyNotification,
    utc_now,
)
from backend.app.services.availability_service import availability_service
from backend.app.services.parking_service import parking_service
from backend.app.services.vision_service import vision_service
from backend.app.services.websocket_manager import connection_manager

ALLOWED_IMAGE_TYPES = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}
ALLOWED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}


def _ensure_utc_iso(dt: Optional[datetime]) -> Optional[str]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()


class AdminService:
    """Modular service encapsulating all PARKIT admin operations."""

    # ------------------------------------------------------------------
    # Recent Activity Logging
    # ------------------------------------------------------------------

    def record_activity(
        self,
        db: Session,
        activity_type: str,
        description: str,
        actor: str = "admin",
        lot_id: Optional[str] = None,
        related_slot_id: Optional[str] = None,
        related_transaction_id: Optional[str] = None,
    ) -> RecentActivity:
        act = RecentActivity(
            id=f"ACT_{uuid.uuid4().hex[:12].upper()}",
            parking_lot_id=lot_id or settings.DEFAULT_LOT_ID,
            activity_type=activity_type,
            description=description,
            related_slot_id=related_slot_id,
            related_transaction_id=related_transaction_id,
            actor=actor,
            created_at=utc_now(),
        )
        db.add(act)
        db.flush()
        return act

    def list_recent_activity(
        self,
        db: Session,
        limit: int = 20,
        offset: int = 0,
        lot_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        query = db.query(RecentActivity)
        if lot_id:
            query = query.filter(RecentActivity.parking_lot_id == lot_id)
        total = query.count()
        items = (
            query.order_by(RecentActivity.created_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )
        return {
            "total": total,
            "limit": limit,
            "offset": offset,
            "activities": [
                {
                    "id": a.id,
                    "activity_type": a.activity_type,
                    "description": a.description,
                    "parking_lot_id": a.parking_lot_id,
                    "related_slot_id": a.related_slot_id,
                    "related_transaction_id": a.related_transaction_id,
                    "actor": a.actor,
                    "timestamp": _ensure_utc_iso(a.created_at),
                }
                for a in items
            ],
        }

    # ------------------------------------------------------------------
    # Location Registration & Details
    # ------------------------------------------------------------------

    def _get_primary_lot(self, db: Session, lot_id: Optional[str] = None) -> ParkingLot:
        target_id = lot_id or settings.DEFAULT_LOT_ID
        lot = db.query(ParkingLot).filter(ParkingLot.id == target_id).first()
        if not lot:
            lot = db.query(ParkingLot).first()
        if not lot:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No parking location record found.",
            )
        return lot

    def get_registration_status(self, db: Session) -> Dict[str, Any]:
        lot = db.query(ParkingLot).filter(ParkingLot.id == settings.DEFAULT_LOT_ID).first()
        if not lot:
            lot = db.query(ParkingLot).first()
        is_reg = bool(lot and lot.is_registered)
        return {
            "registration_completed": is_reg,
            "lot_id": lot.id if lot else settings.DEFAULT_LOT_ID,
            "redirect_to": "/dashboard" if is_reg else "/register-location",
        }

    def register_location(
        self,
        db: Session,
        name: str,
        address: str,
        google_maps_url: str,
        total_slots: int,
    ) -> ParkingLot:
        lot = db.query(ParkingLot).filter(ParkingLot.id == settings.DEFAULT_LOT_ID).first()
        if lot and lot.is_registered:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Initial parking location registration is already completed. Use the edit endpoint to update details.",
            )

        if not lot:
            lot = ParkingLot(
                id=settings.DEFAULT_LOT_ID,
                name=name.strip(),
                address=address.strip(),
                location=address.strip(),
                google_maps_url=google_maps_url.strip(),
                camera_id=settings.DEFAULT_CAMERA_ID,
                total_slots=total_slots,
                is_active=True,
                is_registered=True,
            )
            db.add(lot)
            db.flush()
        else:
            lot.name = name.strip()
            lot.address = address.strip()
            lot.location = address.strip()
            lot.google_maps_url = google_maps_url.strip()
            lot.is_registered = True
            db.flush()

        self._sync_slot_count(db, lot, total_slots)
        self.record_activity(
            db,
            activity_type="LOCATION_REGISTERED",
            description=f"Registered parking location '{lot.name}' with {lot.total_slots} space(s).",
            actor="admin",
            lot_id=lot.id,
        )
        db.commit()
        db.refresh(lot)
        return lot

    def _sync_slot_count(self, db: Session, lot: ParkingLot, target_total: int) -> None:
        """
        Safely adjust ParkingSlot rows to match target_total without deleting
        historical TransactionRecord or RecentActivity rows.
        Preserves existing slot IDs (e.g., P1..P6).
        """
        existing_slots = (
            db.query(ParkingSlot)
            .filter(ParkingSlot.parking_lot_id == lot.id)
            .order_by(ParkingSlot.id.asc())
            .all()
        )
        current_count = len(existing_slots)

        if target_total > current_count:
            existing_ids = {s.slot_id for s in existing_slots}
            idx = 1
            while len(existing_ids) < target_total:
                candidate = f"P{idx}"
                if candidate not in existing_ids:
                    db.add(
                        ParkingSlot(
                            parking_lot_id=lot.id,
                            slot_id=candidate,
                            display_name=f"Space {candidate}",
                            status="UNKNOWN",
                            detection_source="automatic",
                        )
                    )
                    existing_ids.add(candidate)
                idx += 1
        elif target_total < current_count:
            # Remove only excess trailing slots; historical transactions/activities are unaffected
            to_remove = existing_slots[target_total:]
            for s in to_remove:
                db.delete(s)

        db.flush()
        lot.total_slots = target_total

    def get_location_details(self, db: Session, lot_id: Optional[str] = None) -> Dict[str, Any]:
        lot = self._get_primary_lot(db, lot_id)
        avail = availability_service.calculate_availability(lot.id, include_slots=False)
        photos = (
            db.query(LocationPhoto)
            .filter(LocationPhoto.parking_lot_id == lot.id)
            .order_by(LocationPhoto.uploaded_at.desc())
            .all()
        )
        return {
            "lot_id": lot.id,
            "name": lot.name,
            "address": lot.address or lot.location or "",
            "google_maps_url": lot.google_maps_url or "",
            "total_slots": lot.total_slots,
            "available_slots": avail.available_slots,
            "occupied_slots": avail.occupied_slots,
            "uncertain_slots": avail.uncertain_slots,
            "availability_status": avail.availability_status,
            "is_registered": bool(lot.is_registered),
            "photos": [
                {
                    "id": p.id,
                    "filename": p.filename,
                    "content_type": p.content_type,
                    "size_bytes": p.size_bytes,
                    "url": f"/api/admin/location/photos/{p.id}",
                    "uploaded_at": _ensure_utc_iso(p.uploaded_at),
                }
                for p in photos
            ],
            "updated_at": _ensure_utc_iso(lot.updated_at),
        }

    def update_location_details(
        self,
        db: Session,
        name: Optional[str] = None,
        address: Optional[str] = None,
        google_maps_url: Optional[str] = None,
        total_slots: Optional[int] = None,
        lot_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        lot = self._get_primary_lot(db, lot_id)
        if name is not None:
            lot.name = name.strip()
        if address is not None:
            lot.address = address.strip()
            lot.location = address.strip()
        if google_maps_url is not None:
            lot.google_maps_url = google_maps_url.strip()
        if total_slots is not None:
            self._sync_slot_count(db, lot, total_slots)

        self.record_activity(
            db,
            activity_type="LOCATION_UPDATED",
            description=f"Updated parking location details for '{lot.name}'.",
            actor="admin",
            lot_id=lot.id,
        )
        db.commit()
        db.refresh(lot)
        details = self.get_location_details(db, lot.id)
        connection_manager.notify_admin_event_threadsafe("location_updated", details)
        return details

    async def save_location_photos(
        self,
        db: Session,
        files: List[UploadFile],
        lot_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        lot = self._get_primary_lot(db, lot_id)
        upload_dir = settings.UPLOAD_DIRECTORY / lot.id
        upload_dir.mkdir(parents=True, exist_ok=True)

        saved: List[Dict[str, Any]] = []
        for file in files:
            orig_name = file.filename or "photo.jpg"
            ext = Path(orig_name).suffix.lower()
            ctype = (file.content_type or "").lower()
            if ext not in ALLOWED_IMAGE_EXTS and ctype not in ALLOWED_IMAGE_TYPES:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Unsupported file type for '{orig_name}'. Allowed: jpg, jpeg, png, webp.",
                )
            if not ext:
                ext = ALLOWED_IMAGE_TYPES.get(ctype, ".jpg")

            content = await file.read()
            if len(content) == 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Uploaded file '{orig_name}' is empty.",
                )
            if len(content) > settings.MAX_UPLOAD_SIZE_BYTES:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail=f"File '{orig_name}' exceeds max upload size ({settings.MAX_UPLOAD_SIZE_BYTES // (1024 * 1024)} MB).",
                )

            photo_id = f"PHT_{uuid.uuid4().hex[:12].upper()}"
            stored_name = f"{photo_id}{ext}"
            dest_path = upload_dir / stored_name
            dest_path.write_bytes(content)

            rec = LocationPhoto(
                id=photo_id,
                parking_lot_id=lot.id,
                filename=orig_name,
                file_path=str(dest_path),
                content_type=ctype or "image/jpeg",
                size_bytes=len(content),
                uploaded_at=utc_now(),
            )
            db.add(rec)
            saved.append(
                {
                    "id": rec.id,
                    "filename": rec.filename,
                    "content_type": rec.content_type,
                    "size_bytes": rec.size_bytes,
                    "url": f"/api/admin/location/photos/{rec.id}",
                    "uploaded_at": _ensure_utc_iso(rec.uploaded_at),
                }
            )

        if saved:
            self.record_activity(
                db,
                activity_type="LOCATION_PHOTOS_UPLOADED",
                description=f"Uploaded {len(saved)} photograph(s) for '{lot.name}'.",
                actor="admin",
                lot_id=lot.id,
            )
            db.commit()
        return saved

    def get_photo_record(self, db: Session, photo_id: str) -> LocationPhoto:
        rec = db.query(LocationPhoto).filter(LocationPhoto.id == photo_id).first()
        if not rec or not Path(rec.file_path).is_file():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Photo not found.")
        return rec

    # ------------------------------------------------------------------
    # Parking Grid, Manual Overrides & Uncertainty Notifications
    # ------------------------------------------------------------------

    def get_parking_grid(self, db: Session, lot_id: Optional[str] = None) -> List[Dict[str, Any]]:
        lot = self._get_primary_lot(db, lot_id)
        db_slots = (
            db.query(ParkingSlot)
            .filter(ParkingSlot.parking_lot_id == lot.id)
            .order_by(ParkingSlot.slot_id.asc())
            .all()
        )
        detections = vision_service.get_detections(lot.id)
        det_map = {s.slot_id: s for s in detections.slots}

        grid: List[Dict[str, Any]] = []
        for s in db_slots:
            det = det_map.get(s.slot_id)
            # Preserve manual admin decision if it was made after the last vision evaluation
            use_manual = s.detection_source == "manual" and s.status in ("EMPTY", "OCCUPIED")
            if use_manual and s.manual_override_at is not None and det and det.last_updated:
                try:
                    det_dt = datetime.fromisoformat(det.last_updated.replace("Z", "+00:00"))
                    man_dt = s.manual_override_at.replace(tzinfo=timezone.utc) if s.manual_override_at.tzinfo is None else s.manual_override_at
                    if det_dt > man_dt and det.status in ("EMPTY", "OCCUPIED", "UNCERTAIN"):
                        use_manual = False
                except Exception:
                    pass

            if use_manual:
                status_val = s.status
                source_val = "manual"
                conf_val = 1.0
                updated_val = _ensure_utc_iso(s.manual_override_at or s.updated_at)
            elif det and det.status in ("EMPTY", "OCCUPIED", "UNCERTAIN"):
                status_val = det.status
                source_val = "automatic"
                conf_val = det.confidence
                updated_val = det.last_updated
            else:
                status_val = s.status if s.status in ("EMPTY", "OCCUPIED", "UNCERTAIN") else "UNCERTAIN"
                source_val = s.detection_source or "automatic"
                conf_val = s.confidence
                updated_val = _ensure_utc_iso(s.updated_at)

            grid.append(
                {
                    "slot_id": s.slot_id,
                    "name": s.display_name or f"Space {s.slot_id}",
                    "status": status_val,
                    "booking_state": s.booking_state or "open",
                    "detection_source": source_val,
                    "confidence": conf_val,
                    "last_updated": updated_val,
                }
            )
        return grid

    def update_space_control(
        self,
        db: Session,
        slot_id: str,
        action: str,
        lot_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Update booking control state (open, stopped, reserved) for a parking space."""
        lot = self._get_primary_lot(db, lot_id)
        slot = (
            db.query(ParkingSlot)
            .filter(ParkingSlot.parking_lot_id == lot.id, ParkingSlot.slot_id == slot_id)
            .first()
        )
        if not slot:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Parking space '{slot_id}' not found.",
            )

        action_map = {
            "stop_bookings": "stopped",
            "resume_bookings": "open",
            "reserve": "reserved",
            "release": "open",
        }
        normalized_action = action.strip().lower()
        if normalized_action not in action_map:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid action. Must be stop_bookings, resume_bookings, reserve, or release.",
            )

        new_state = action_map[normalized_action]
        slot.booking_state = new_state
        slot.updated_at = utc_now()
        self.record_activity(
            db,
            activity_type=f"SPACE_{normalized_action.upper()}",
            description=f"Admin set space {slot_id} booking state to '{new_state}'.",
            actor="admin",
            lot_id=lot.id,
            related_slot_id=slot_id,
        )
        db.commit()
        payload = {"slot_id": slot.slot_id, "booking_state": new_state, "action": normalized_action}
        connection_manager.notify_admin_event_threadsafe("occupancy_updated", payload)
        return payload

    def delete_location_photo(self, db: Session, photo_id: str) -> Dict[str, Any]:
        rec = db.query(LocationPhoto).filter(LocationPhoto.id == photo_id).first()
        if not rec:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Photo not found.")
        try:
            p = Path(rec.file_path)
            if p.is_file():
                p.unlink()
        except Exception:
            pass
        lot_id = rec.parking_lot_id
        db.delete(rec)
        self.record_activity(
            db,
            activity_type="LOCATION_PHOTO_DELETED",
            description=f"Removed location photograph '{rec.filename}'.",
            actor="admin",
            lot_id=lot_id,
        )
        db.commit()
        return {"deleted": True, "id": photo_id}

    def sync_uncertain_notifications(
        self,
        db: Session,
        lot_id: str,
        slot_results: Dict[str, Dict[str, Any]],
    ) -> List[UncertaintyNotification]:
        """Create unresolved notifications for slots classified as UNCERTAIN (deduplicated per slot)."""
        created: List[UncertaintyNotification] = []
        for sid, data in slot_results.items():
            if data.get("status") != "UNCERTAIN":
                continue
            existing = (
                db.query(UncertaintyNotification)
                .filter(
                    UncertaintyNotification.parking_lot_id == lot_id,
                    UncertaintyNotification.slot_id == sid,
                    UncertaintyNotification.status == "UNRESOLVED",
                )
                .first()
            )
            if existing:
                continue

            notif = UncertaintyNotification(
                id=f"NOTIF_{uuid.uuid4().hex[:12].upper()}",
                parking_lot_id=lot_id,
                slot_id=sid,
                status="UNRESOLVED",
                confidence=data.get("confidence"),
                snapshot_ref="/api/admin/camera/frame",
                message=f"Space {sid} requires manual verification (UNCERTAIN detection).",
                created_at=utc_now(),
            )
            db.add(notif)
            created.append(notif)

        if created:
            db.commit()
            for n in created:
                connection_manager.notify_admin_event_threadsafe(
                    "uncertainty_notification",
                    {
                        "id": n.id,
                        "slot_id": n.slot_id,
                        "status": n.status,
                        "confidence": n.confidence,
                        "snapshot_ref": n.snapshot_ref,
                        "message": n.message,
                        "created_at": _ensure_utc_iso(n.created_at),
                    },
                )
        return created

    def list_notifications(
        self,
        db: Session,
        status_filter: Optional[str] = "UNRESOLVED",
        lot_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        lot = self._get_primary_lot(db, lot_id)
        query = db.query(UncertaintyNotification).filter(
            UncertaintyNotification.parking_lot_id == lot.id
        )
        if status_filter and status_filter.upper() != "ALL":
            query = query.filter(UncertaintyNotification.status == status_filter.upper())
        items = query.order_by(UncertaintyNotification.created_at.desc()).all()
        return [
            {
                "id": n.id,
                "parking_lot_id": n.parking_lot_id,
                "slot_id": n.slot_id,
                "status": n.status,
                "confidence": n.confidence,
                "snapshot_ref": n.snapshot_ref,
                "message": n.message,
                "resolution_decision": n.resolution_decision,
                "resolved_by": n.resolved_by,
                "created_at": _ensure_utc_iso(n.created_at),
                "resolved_at": _ensure_utc_iso(n.resolved_at),
            }
            for n in items
        ]

    def confirm_slot_status(
        self,
        db: Session,
        slot_id: str,
        decision: str,
        lot_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Manually mark a parking space as EMPTY or OCCUPIED, resolving open notifications."""
        lot = self._get_primary_lot(db, lot_id)
        normalized = decision.strip().upper()
        if normalized not in ("EMPTY", "OCCUPIED"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Decision must be 'EMPTY' or 'OCCUPIED'.",
            )

        slot = (
            db.query(ParkingSlot)
            .filter(ParkingSlot.parking_lot_id == lot.id, ParkingSlot.slot_id == slot_id)
            .first()
        )
        if not slot:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Parking space '{slot_id}' not found in lot '{lot.id}'.",
            )

        now = utc_now()
        slot.status = normalized
        slot.detection_source = "manual"
        slot.confidence = 1.0
        slot.manual_override_at = now
        slot.updated_at = now

        # Sync into VisionService memory so live availability matches immediately
        vision_service.ingest_external_detection(
            slot_results={
                slot_id: {
                    "slot_id": slot_id,
                    "status": normalized,
                    "change_score": 0.95 if normalized == "OCCUPIED" else 0.05,
                    "confidence": 1.0,
                    "reason": "Manual admin confirmation",
                    "last_updated": now.isoformat(),
                }
            },
            camera_id=lot.camera_id,
        )

        # Resolve any unresolved uncertainty notifications for this slot
        open_notifs = (
            db.query(UncertaintyNotification)
            .filter(
                UncertaintyNotification.parking_lot_id == lot.id,
                UncertaintyNotification.slot_id == slot_id,
                UncertaintyNotification.status == "UNRESOLVED",
            )
            .all()
        )
        for n in open_notifs:
            n.status = "RESOLVED"
            n.resolution_decision = normalized
            n.resolved_by = "admin"
            n.resolved_at = now

        act_type = "SLOT_MARKED_EMPTY" if normalized == "EMPTY" else "SLOT_MARKED_OCCUPIED"
        self.record_activity(
            db,
            activity_type=act_type,
            description=f"Admin manually marked space {slot_id} as {normalized}.",
            actor="admin",
            lot_id=lot.id,
            related_slot_id=slot_id,
        )
        if open_notifs:
            self.record_activity(
                db,
                activity_type="NOTIFICATION_RESOLVED",
                description=f"Resolved {len(open_notifs)} uncertainty notification(s) for {slot_id} as {normalized}.",
                actor="admin",
                lot_id=lot.id,
                related_slot_id=slot_id,
            )

        db.commit()

        result = {
            "slot_id": slot.slot_id,
            "status": slot.status,
            "detection_source": "manual",
            "resolved_notifications": len(open_notifs),
            "updated_at": _ensure_utc_iso(now),
        }
        connection_manager.notify_admin_event_threadsafe("occupancy_updated", result)
        if open_notifs:
            connection_manager.notify_admin_event_threadsafe(
                "notification_resolved",
                {"slot_id": slot_id, "decision": normalized, "resolved_count": len(open_notifs)},
            )
        connection_manager.notify_lot_changed_threadsafe(lot.id, availability_service)
        return result

    def handle_notification_action(
        self,
        db: Session,
        notification_id: str,
        action: str,
    ) -> Dict[str, Any]:
        notif = (
            db.query(UncertaintyNotification)
            .filter(UncertaintyNotification.id == notification_id)
            .first()
        )
        if not notif:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")

        act = action.strip().upper()
        if act in ("EMPTY", "OCCUPIED"):
            res = self.confirm_slot_status(db, notif.slot_id, act, lot_id=notif.parking_lot_id)
            return {"action": act, "notification_id": notification_id, "resolved": True, **res}
        elif act == "CHECK_CAMERA_FEED":
            cam = vision_service.get_camera_status()
            return {
                "action": "CHECK_CAMERA_FEED",
                "notification_id": notification_id,
                "slot_id": notif.slot_id,
                "resolved": False,
                "camera_connected": cam.connected,
                "frame_url": "/api/admin/camera/frame",
                "stream_url": "/api/admin/camera/stream",
            }
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Action must be 'EMPTY', 'OCCUPIED', or 'CHECK_CAMERA_FEED'.",
        )

    # ------------------------------------------------------------------
    # Dashboard 6 Real Metrics
    # ------------------------------------------------------------------

    def get_dashboard_summary(self, db: Session, lot_id: Optional[str] = None) -> Dict[str, Any]:
        lot = self._get_primary_lot(db, lot_id)
        grid = self.get_parking_grid(db, lot.id)

        total_spots = len(grid) if grid else lot.total_slots
        available_spots = sum(1 for g in grid if g["status"] == "EMPTY")
        occupied_spots = sum(1 for g in grid if g["status"] == "OCCUPIED")
        uncertain_spots = sum(1 for g in grid if g["status"] == "UNCERTAIN")

        active_sessions = (
            db.query(ParkingAccessRecord)
            .filter(
                ParkingAccessRecord.parking_lot_id == lot.id,
                ParkingAccessRecord.access_status == "ACTIVE",
            )
            .count()
        )

        # Today's revenue from actual SUCCESSFUL TransactionRecord rows
        today_start = datetime.combine(date.today(), time.min, tzinfo=timezone.utc).replace(tzinfo=None)
        rev_sum = (
            db.query(func.coalesce(func.sum(TransactionRecord.amount), 0))
            .filter(
                TransactionRecord.parking_lot_id == lot.id,
                TransactionRecord.payment_status == "SUCCESSFUL",
                TransactionRecord.created_at >= today_start,
            )
            .scalar()
        )
        todays_revenue = str(Decimal(str(rev_sum or 0)).quantize(Decimal("0.01")))

        cam = vision_service.get_camera_status()
        unresolved = self.list_notifications(db, status_filter="UNRESOLVED", lot_id=lot.id)
        recent = self.list_recent_activity(db, limit=10, offset=0, lot_id=lot.id)

        return {
            "lot": {
                "id": lot.id,
                "name": lot.name,
                "address": lot.address or lot.location or "",
                "google_maps_url": lot.google_maps_url or "",
                "is_registered": bool(lot.is_registered),
            },
            "metrics": {
                "total_parking_spots": total_spots,
                "available_spots": available_spots,
                "occupied_spots": occupied_spots,
                "uncertain_spots": uncertain_spots,
                "active_parking_sessions": active_sessions,
                "todays_revenue": todays_revenue,
                "currency": "INR",
            },
            "camera": {
                "camera_id": cam.camera_id,
                "connected": cam.connected,
                "worker_running": cam.worker_running,
                "last_frame_timestamp": cam.last_frame_timestamp,
                "frame_url": "/api/admin/camera/frame",
                "stream_url": "/api/admin/camera/stream",
                "error_message": cam.error_message,
            },
            "spaces": grid,
            "unresolved_notifications": unresolved,
            "recent_activity": recent["activities"],
        }

    # ------------------------------------------------------------------
    # Manage Parking Access
    # ------------------------------------------------------------------

    def list_access_records(
        self,
        db: Session,
        status_filter: Optional[str] = None,
        lot_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        lot = self._get_primary_lot(db, lot_id)
        query = db.query(ParkingAccessRecord).filter(ParkingAccessRecord.parking_lot_id == lot.id)
        if status_filter and status_filter.upper() != "ALL":
            query = query.filter(ParkingAccessRecord.access_status == status_filter.upper())
        items = query.order_by(ParkingAccessRecord.granted_at.desc()).all()
        return [
            {
                "id": r.id,
                "parking_lot_id": r.parking_lot_id,
                "slot_id": r.slot_id,
                "subject_name": r.subject_name,
                "subject_contact": r.subject_contact,
                "vehicle_plate": r.vehicle_plate,
                "access_status": r.access_status,
                "granted_by": r.granted_by,
                "granted_at": _ensure_utc_iso(r.granted_at),
                "revoked_at": _ensure_utc_iso(r.revoked_at),
                "notes": r.notes,
            }
            for r in items
        ]

    def grant_access(
        self,
        db: Session,
        subject_name: str,
        slot_id: Optional[str] = None,
        subject_contact: Optional[str] = None,
        vehicle_plate: Optional[str] = None,
        notes: Optional[str] = None,
        lot_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        lot = self._get_primary_lot(db, lot_id)
        if slot_id:
            slot = (
                db.query(ParkingSlot)
                .filter(ParkingSlot.parking_lot_id == lot.id, ParkingSlot.slot_id == slot_id)
                .first()
            )
            if not slot:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Parking space '{slot_id}' not found.",
                )

        rec = ParkingAccessRecord(
            id=f"ACC_{uuid.uuid4().hex[:10].upper()}",
            parking_lot_id=lot.id,
            slot_id=slot_id,
            subject_name=subject_name.strip(),
            subject_contact=subject_contact.strip() if subject_contact else None,
            vehicle_plate=vehicle_plate.strip().upper() if vehicle_plate else None,
            access_status="ACTIVE",
            granted_by="admin",
            granted_at=utc_now(),
            notes=notes,
        )
        db.add(rec)
        self.record_activity(
            db,
            activity_type="ACCESS_GRANTED",
            description=f"Granted parking access to '{rec.subject_name}'"
            + (f" ({rec.vehicle_plate})" if rec.vehicle_plate else "")
            + (f" for space {rec.slot_id}." if rec.slot_id else "."),
            actor="admin",
            lot_id=lot.id,
            related_slot_id=rec.slot_id,
        )
        db.commit()
        payload = {
            "id": rec.id,
            "parking_lot_id": rec.parking_lot_id,
            "slot_id": rec.slot_id,
            "subject_name": rec.subject_name,
            "subject_contact": rec.subject_contact,
            "vehicle_plate": rec.vehicle_plate,
            "access_status": rec.access_status,
            "granted_by": rec.granted_by,
            "granted_at": _ensure_utc_iso(rec.granted_at),
            "revoked_at": None,
            "notes": rec.notes,
        }
        connection_manager.notify_admin_event_threadsafe("access_updated", payload)
        return payload

    def revoke_access(self, db: Session, access_id: str) -> Dict[str, Any]:
        rec = db.query(ParkingAccessRecord).filter(ParkingAccessRecord.id == access_id).first()
        if not rec:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Access record not found.")
        if rec.access_status == "REVOKED":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Access is already revoked.")

        now = utc_now()
        rec.access_status = "REVOKED"
        rec.revoked_at = now
        self.record_activity(
            db,
            activity_type="ACCESS_REVOKED",
            description=f"Revoked parking access for '{rec.subject_name}' (ID: {rec.id}).",
            actor="admin",
            lot_id=rec.parking_lot_id,
            related_slot_id=rec.slot_id,
        )
        db.commit()
        payload = {
            "id": rec.id,
            "access_status": rec.access_status,
            "revoked_at": _ensure_utc_iso(now),
        }
        connection_manager.notify_admin_event_threadsafe("access_updated", payload)
        return payload

    # ------------------------------------------------------------------
    # Transaction History & Monthly Earnings (Decimal Precision)
    # ------------------------------------------------------------------

    def list_transactions(
        self,
        db: Session,
        page: int = 1,
        page_size: int = 20,
        sort_order: str = "desc",
        payment_status: Optional[str] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        search: Optional[str] = None,
        space_id: Optional[str] = None,
        month: Optional[str] = None,
        lot_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        lot = self._get_primary_lot(db, lot_id)
        query = db.query(TransactionRecord).filter(TransactionRecord.parking_lot_id == lot.id)

        if payment_status and payment_status.upper() != "ALL":
            mapped_status = "SUCCESSFUL" if payment_status.upper() == "PAID" else payment_status.upper()
            query = query.filter(TransactionRecord.payment_status == mapped_status)
        if space_id:
            query = query.filter(TransactionRecord.slot_id == space_id)
        if search:
            like = f"%{search.strip()}%"
            query = query.filter(
                (TransactionRecord.id.ilike(like))
                | (TransactionRecord.slot_id.ilike(like))
                | (TransactionRecord.vehicle_or_user_ref.ilike(like))
            )
        if month and "-" in month:
            try:
                y_str, m_str = month.split("-", 1)
                m_start = datetime(int(y_str), int(m_str), 1)
                m_end = datetime(int(y_str) + (1 if int(m_str) == 12 else 0), (1 if int(m_str) == 12 else int(m_str) + 1), 1)
                query = query.filter(TransactionRecord.created_at >= m_start, TransactionRecord.created_at < m_end)
            except Exception:
                pass
        if start_date:
            start_dt = datetime.combine(start_date, time.min)
            query = query.filter(TransactionRecord.created_at >= start_dt)
        if end_date:
            end_dt = datetime.combine(end_date, time.max)
            query = query.filter(TransactionRecord.created_at <= end_dt)

        total = query.count()
        order_fn = asc if sort_order.lower() == "asc" else desc
        offset = (page - 1) * page_size
        rows = (
            query.order_by(order_fn(TransactionRecord.created_at))
            .offset(offset)
            .limit(page_size)
            .all()
        )
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "transactions": [self._serialize_transaction(t) for t in rows],
        }

    def get_transaction_by_id(self, db: Session, transaction_id: str) -> Dict[str, Any]:
        txn = db.query(TransactionRecord).filter(TransactionRecord.id == transaction_id).first()
        if not txn:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found.")
        return self._serialize_transaction(txn)

    def _serialize_transaction(self, t: TransactionRecord) -> Dict[str, Any]:
        return {
            "id": t.id,
            "parking_lot_id": t.parking_lot_id,
            "slot_id": t.slot_id,
            "vehicle_or_user_ref": t.vehicle_or_user_ref,
            "entry_time": _ensure_utc_iso(t.entry_time),
            "exit_time": _ensure_utc_iso(t.exit_time),
            "duration_minutes": t.duration_minutes,
            "amount": str(Decimal(str(t.amount)).quantize(Decimal("0.01"))),
            "currency": t.currency,
            "payment_status": t.payment_status,
            "payment_method": t.payment_method,
            "created_at": _ensure_utc_iso(t.created_at),
        }

    def get_monthly_earnings(
        self,
        db: Session,
        year: Optional[int] = None,
        month: Optional[int] = None,
        month_str: Optional[str] = None,
        lot_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        lot = self._get_primary_lot(db, lot_id)
        now = utc_now()
        target_year = year or now.year
        target_month = month or now.month
        if month_str and "-" in month_str:
            try:
                y_s, m_s = month_str.split("-", 1)
                target_year = int(y_s)
                target_month = int(m_s)
            except Exception:
                pass

        month_start = datetime(target_year, target_month, 1)
        if target_month == 12:
            month_end = datetime(target_year + 1, 1, 1)
        else:
            month_end = datetime(target_year, target_month + 1, 1)

        all_month_txns = (
            db.query(TransactionRecord)
            .filter(
                TransactionRecord.parking_lot_id == lot.id,
                TransactionRecord.created_at >= month_start,
                TransactionRecord.created_at < month_end,
            )
            .all()
        )
        completed_txns = [t for t in all_month_txns if t.payment_status == "SUCCESSFUL"]

        total_earnings = sum((Decimal(str(t.amount)) for t in completed_txns), Decimal("0.00"))
        count = len(completed_txns)
        avg_value = (total_earnings / count).quantize(Decimal("0.01")) if count > 0 else Decimal("0.00")

        daily_map: Dict[str, Decimal] = {}
        for t in completed_txns:
            day_key = f"{t.created_at.day:02d}"
            daily_map[day_key] = daily_map.get(day_key, Decimal("0.00")) + Decimal(str(t.amount))
        daily_earnings = [
            {"day": d, "amount": float(amt.quantize(Decimal("0.01")))}
            for d, amt in sorted(daily_map.items())
        ]

        total_str = str(total_earnings.quantize(Decimal("0.01")))
        return {
            "year": target_year,
            "month": target_month,
            "currency": "INR",
            "total_earnings": float(total_earnings.quantize(Decimal("0.01"))),
            "total_earnings_this_month": total_str,
            "completed_transactions_this_month": count,
            "successful_payments": count,
            "bookings_count": len(all_month_txns),
            "average_transaction_value": str(avg_value),
            "daily_earnings": daily_earnings,
        }


admin_service = AdminService()

"""
vision.py - Camera Hardware and Computer Vision API Endpoints for Step 3.

Implements:
  - GET /api/camera/status
  - GET /api/vision/detections
  - POST /api/vision/start
  - POST /api/vision/stop
  - POST /api/vision/ingest (Support for standalone external visualizer feeding)
"""

import asyncio
from datetime import datetime, timezone
from typing import Any, Dict
from fastapi import APIRouter, HTTPException, status

from backend.app.db.session import SessionLocal
from backend.app.schemas.vision import (
    CameraStatusResponse,
    VisionControlResponse,
    VisionDetectionsResponse,
)
from backend.app.services.admin_service import admin_service
from backend.app.services.availability_service import availability_service
from backend.app.services.vision_service import vision_service
from backend.app.services.websocket_manager import connection_manager

router = APIRouter()


def _process_and_broadcast_ingest(payload: VisionDetectionsResponse) -> str:
    """Ingest external slot detections, sync uncertainty notifications, and trigger broadcasts."""
    slot_dicts = {slot.slot_id: slot.model_dump() for slot in payload.slots}
    vision_service.ingest_external_detection(
        slot_results=slot_dicts,
        camera_id=payload.camera_id,
        frame_resolution=payload.frame_resolution,
    )

    target_lot = payload.parking_lot_id or payload.lot_id or "LOT_001"
    # Sync UNCERTAIN slot notifications safely without crashing ingestion
    try:
        db = SessionLocal()
        try:
            admin_service.sync_uncertain_notifications(db, target_lot, slot_dicts)
        finally:
            db.close()
    except Exception:
        pass

    if connection_manager.has_connections(target_lot):
        asyncio.create_task(
            connection_manager.check_and_broadcast_lot(target_lot, availability_service)
        )
    connection_manager.notify_admin_event_threadsafe(
        "occupancy_updated",
        {"lot_id": target_lot, "slots": list(slot_dicts.values())},
    )
    return target_lot


@router.get(
    "/camera/status",
    response_model=CameraStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Camera Hardware and Streaming Status",
    description="Retrieve real-time camera connection status, hardware ID, actual resolution, and worker health.",
    tags=["Camera"],
)
def get_camera_status() -> CameraStatusResponse:
    """Retrieve the current camera hardware and worker streaming status."""
    return vision_service.get_camera_status()


@router.get(
    "/vision/detections",
    response_model=VisionDetectionsResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Latest Parking Occupancy Detections",
    description="Retrieve the latest occupancy classifications (EMPTY, OCCUPIED, UNCERTAIN) for all slots.",
    tags=["Vision"],
)
def get_vision_detections() -> VisionDetectionsResponse:
    """Retrieve current occupancy classifications, change scores, and slot metrics."""
    return vision_service.get_detections()


@router.post(
    "/vision/start",
    response_model=VisionControlResponse,
    status_code=status.HTTP_200_OK,
    summary="Start Background Vision Worker",
    description="Initializes camera capture and launches the background analysis thread.",
    tags=["Vision"],
)
async def start_vision_worker() -> VisionControlResponse:
    """Launch the background vision worker thread to capture and analyze frames."""
    success, msg = vision_service.start_worker()
    target_lot = "LOT_001"
    if connection_manager.has_connections(target_lot):
        asyncio.create_task(
            connection_manager.check_and_broadcast_lot(target_lot, availability_service)
        )
    return VisionControlResponse(
        status="success" if success else "error",
        success=success,
        message=msg,
        worker_running=vision_service.is_worker_running,
        camera_connected=vision_service.is_connected,
    )


@router.post(
    "/vision/stop",
    response_model=VisionControlResponse,
    status_code=status.HTTP_200_OK,
    summary="Stop Background Vision Worker",
    description="Gracefully stops the vision worker thread and releases the camera device handle.",
    tags=["Vision"],
)
async def stop_vision_worker() -> VisionControlResponse:
    """Stop the background vision worker thread and release hardware resources."""
    success, msg = vision_service.stop_worker()
    target_lot = "LOT_001"
    if connection_manager.has_connections(target_lot):
        await connection_manager.check_and_broadcast_lot(target_lot, availability_service)
    return VisionControlResponse(
        status="success" if success else "error",
        success=success,
        message=msg,
        worker_running=vision_service.is_worker_running,
        camera_connected=vision_service.is_connected,
    )


@router.post(
    "/vision/ingest",
    response_model=VisionControlResponse,
    status_code=status.HTTP_200_OK,
    summary="Ingest External Detections",
    description="Allows standalone visualizer or external pipeline to ingest detections without camera resource contention.",
    tags=["Vision"],
)
async def ingest_external_detections(payload: VisionDetectionsResponse) -> VisionControlResponse:
    """Ingest external detections from standalone vision process."""
    try:
        _process_and_broadcast_ingest(payload)
        return VisionControlResponse(
            status="success",
            success=True,
            message=f"Ingested detections for {len(payload.slots)} slots.",
            worker_running=vision_service.is_worker_running,
            camera_connected=vision_service.is_connected,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to ingest detection payload: {exc}",
        )


@router.post(
    "/detections",
    status_code=status.HTTP_201_CREATED,
    summary="Ingest Real-time Parking Detections",
    description="Primary endpoint for external/standalone vision client to ingest real-time slot occupancy data.",
    tags=["Vision Detection"],
)
async def ingest_detections(payload: VisionDetectionsResponse) -> Dict[str, Any]:
    """Ingest real-time parking detection results from the computer vision client."""
    try:
        target_lot = _process_and_broadcast_ingest(payload)
        return {
            "status": "success",
            "message": f"Detection ingested for lot {target_lot}",
            "parking_lot_id": target_lot,
            "total_slots": payload.total_slots,
            "available_percentage": payload.available_percentage,
            "received_at": datetime.now(timezone.utc).isoformat(),
        }
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to ingest detection payload: {exc}",
        )


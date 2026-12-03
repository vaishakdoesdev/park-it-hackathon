"""
websocket.py - WebSocket Endpoint for Real-Time Parking Availability (Step 6).

Implements:
  - WS /ws/parking/{lot_id}
"""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status

from backend.app.core.admin_auth import verify_admin_websocket
from backend.app.core.logging import logger
from backend.app.services.availability_service import availability_service
from backend.app.services.parking_service import parking_service
from backend.app.services.websocket_manager import connection_manager

router = APIRouter()


@router.websocket("/ws/parking/{lot_id}")
async def websocket_parking_endpoint(
    websocket: WebSocket,
    lot_id: str,
):
    """
    Live real-time parking availability stream for a specific facility.

    Flow:
      1. Validates requested lot_id exists.
      2. Accepts WebSocket connection.
      3. Transmits initial availability snapshot immediately.
      4. Listens for connection drops or client heartbeats while background engine
         pushes live updates on meaningful occupancy changes.
    """
    target_lot_id = lot_id
    if target_lot_id not in parking_service._lots_registry:
        if target_lot_id in ["loc_mys_01", "mys_01", "default"]:
            from backend.app.core.config import settings
            target_lot_id = settings.DEFAULT_LOT_ID

    # 1. Validate parking lot existence
    try:
        parking_service.get_lot(target_lot_id)
    except KeyError:
        logger.warning("Rejected WebSocket connection for unknown lot ID: '%s'", lot_id)
        await websocket.accept()
        await websocket.send_json(
            {
                "error": "not_found",
                "message": f"Parking lot '{lot_id}' was not found.",
                "lot_id": lot_id,
            }
        )
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    # 2. Register connection with ConnectionManager
    await connection_manager.connect(target_lot_id, websocket)

    try:
        # 3. Transmit initial availability snapshot immediately upon connection
        initial_snapshot = availability_service.calculate_availability(
            lot_id=target_lot_id,
            include_slots=True,
        )
        await websocket.send_json(initial_snapshot.model_dump(mode="json"))
        connection_manager.record_initial_signature(target_lot_id, initial_snapshot)

        # 4. Message reception loop (heartbeats, ping/pong, manual snapshot refresh)
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
            elif data == "refresh":
                snapshot = availability_service.calculate_availability(lot_id=target_lot_id, include_slots=True)
                await websocket.send_json(snapshot.model_dump(mode="json"))
    except WebSocketDisconnect:
        await connection_manager.disconnect(target_lot_id, websocket)
    except Exception as exc:
        logger.warning("WebSocket error for lot '%s': %s", lot_id, exc)
        await connection_manager.disconnect(target_lot_id, websocket)


@router.websocket("/ws/admin")
async def websocket_admin_endpoint(websocket: WebSocket):
    """Authenticated real-time WebSocket stream for the PARKIT Admin Dashboard."""
    session = verify_admin_websocket(websocket)
    if not session:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await connection_manager.connect_admin(websocket)
    try:
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        await connection_manager.disconnect_admin(websocket)
    except Exception as exc:
        logger.warning("Admin WebSocket error: %s", exc)
        await connection_manager.disconnect_admin(websocket)

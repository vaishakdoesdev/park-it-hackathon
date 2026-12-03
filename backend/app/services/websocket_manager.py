"""
websocket_manager.py - WebSocket Connection Manager and Change-Detection Engine (Step 6).

Responsibilities:
  - Maintain active WebSocket connections grouped by parking lot ID.
  - Register new frontend connections and prune disconnected clients.
  - Detect meaningful changes in occupancy and reliability states.
  - Broadcast updates to subscribed clients without unnecessary frame-rate spam.
  - Provide a background monitoring loop to detect timeout-based stale data transitions.
"""

import asyncio
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

from fastapi import WebSocket, WebSocketDisconnect

from backend.app.core.logging import logger
from backend.app.schemas.availability import LotAvailabilityResponse


class ConnectionManager:
    """
    Thread-safe WebSocket connection and real-time broadcast manager.
    """

    def __init__(self):
        # Maps lot_id -> set of active WebSockets
        self._connections: Dict[str, Set[WebSocket]] = {}
        # Authenticated admin dashboard WebSocket connections
        self._admin_connections: Set[WebSocket] = set()
        # Stores the last broadcast signature per lot_id to prevent redundant network traffic
        self._last_state_signature: Dict[str, Tuple] = {}
        # Internal lock for thread-safe mutation of active connections map
        self._lock = asyncio.Lock()
        # Active asyncio event loop handle for threadsafe callbacks
        self._event_loop: Optional[asyncio.AbstractEventLoop] = None

    def set_event_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        """Explicitly set the running asyncio event loop for threadsafe operations."""
        self._event_loop = loop

    def notify_lot_changed_threadsafe(self, lot_id: str, availability_svc: Any) -> None:
        """
        Thread-safe method called from background worker threads
        to schedule check_and_broadcast_lot on the running asyncio event loop.
        """
        if not self.has_connections(lot_id):
            return

        loop = self._event_loop
        if loop is not None and loop.is_running():
            try:
                asyncio.run_coroutine_threadsafe(
                    self.check_and_broadcast_lot(lot_id, availability_svc),
                    loop,
                )
            except Exception as exc:
                logger.error("Failed to schedule thread-safe broadcast for lot '%s': %s", lot_id, exc)

    async def connect(self, lot_id: str, websocket: WebSocket) -> None:
        """Register and accept an active client connection for a specific lot."""
        try:
            self._event_loop = asyncio.get_running_loop()
        except RuntimeError:
            pass

        await websocket.accept()
        async with self._lock:
            if lot_id not in self._connections:
                self._connections[lot_id] = set()
            self._connections[lot_id].add(websocket)

        logger.info(
            "WebSocket client connected to lot '%s'. Total subscribers for lot: %d",
            lot_id,
            len(self._connections[lot_id]),
        )

    async def disconnect(self, lot_id: str, websocket: WebSocket) -> None:
        """Safely unregister a disconnected WebSocket client."""
        async with self._lock:
            if lot_id in self._connections:
                self._connections[lot_id].discard(websocket)
                if not self._connections[lot_id]:
                    del self._connections[lot_id]

        logger.info(
            "WebSocket client disconnected from lot '%s'. Remaining subscribers: %d",
            lot_id,
            len(self._connections.get(lot_id, set())),
        )

    def has_connections(self, lot_id: Optional[str] = None) -> bool:
        """Check if any clients are currently listening to a lot or globally."""
        if lot_id:
            return bool(self._connections.get(lot_id))
        return any(bool(s) for s in self._connections.values())

    def get_subscriber_count(self, lot_id: str) -> int:
        """Return number of active connections for a parking lot."""
        return len(self._connections.get(lot_id, set()))

    def compute_signature(self, response: LotAvailabilityResponse) -> Tuple:
        """
        Generate a compact, hashable signature representing meaningful availability state:
        (availability_status, available_slots, occupied_slots, uncertain_slots, slot_statuses)
        """
        slot_states = tuple((s.slot_id, s.status, s.available) for s in response.slots)
        return (
            response.availability_status,
            response.available_slots,
            response.occupied_slots,
            response.uncertain_slots,
            slot_states,
        )

    def record_initial_signature(self, lot_id: str, snapshot: LotAvailabilityResponse) -> None:
        """Record the initial state signature upon first client connection."""
        self._last_state_signature[lot_id] = self.compute_signature(snapshot)

    async def broadcast_to_lot(self, lot_id: str, payload: dict) -> int:
        """
        Broadcast a JSON payload to all active clients subscribed to lot_id.
        Gracefully handles broken sockets without affecting other subscribers.
        """
        subscribers = list(self._connections.get(lot_id, set()))
        if not subscribers:
            return 0

        dead_sockets: List[WebSocket] = []
        sent_count = 0

        for ws in subscribers:
            try:
                await ws.send_json(payload)
                sent_count += 1
            except Exception as exc:
                logger.warning(
                    "Failed to deliver WebSocket message to client for lot '%s': %s",
                    lot_id,
                    exc,
                )
                dead_sockets.append(ws)

        if dead_sockets:
            async with self._lock:
                for dead in dead_sockets:
                    if lot_id in self._connections:
                        self._connections[lot_id].discard(dead)

        return sent_count

    async def check_and_broadcast_lot(self, lot_id: str, availability_svc: Any) -> bool:
        """
        Inspect current availability for lot_id. If a meaningful state change occurred
        since the last transmission, broadcast to all subscribed clients.

        Returns:
            True if an update was transmitted, False otherwise.
        """
        if not self.has_connections(lot_id):
            return False

        try:
            current_availability: LotAvailabilityResponse = (
                availability_svc.calculate_availability(lot_id, include_slots=True)
            )
            sig = self.compute_signature(current_availability)
            last_sig = self._last_state_signature.get(lot_id)

            if sig != last_sig:
                payload = current_availability.model_dump(mode="json")
                await self.broadcast_to_lot(lot_id, payload)
                self._last_state_signature[lot_id] = sig
                logger.debug(
                    "Broadcasted live availability update for lot '%s': %s (%d available)",
                    lot_id,
                    current_availability.availability_status,
                    current_availability.available_slots,
                )
                return True
        except Exception as exc:
            logger.error("Error evaluating WebSocket update for lot '%s': %s", lot_id, exc)

        return False

    async def background_broadcaster_loop(
        self,
        availability_svc: Any,
        interval: float = 0.5,
    ) -> None:
        """
        Periodic monitoring loop. Runs in background to catch time-based state transitions
        (e.g., LIVE -> UNKNOWN when camera stream stalls beyond freshness threshold)
        and notify connected frontend dashboards automatically.
        """
        logger.info("Started background WebSocket broadcaster loop (interval: %.1fs).", interval)
        while True:
            try:
                # Only iterate over lots that actually have active subscribers
                active_lots = list(self._connections.keys())
                for lot_id in active_lots:
                    await self.check_and_broadcast_lot(lot_id, availability_svc)
            except asyncio.CancelledError:
                logger.info("Background WebSocket broadcaster loop cancelled.")
                break
            except Exception as exc:
                logger.error("Unexpected error in WebSocket broadcaster loop: %s", exc)

            await asyncio.sleep(interval)

    # ------------------------------------------------------------------
    # Authenticated Admin WebSocket Channel (/ws/admin)
    # ------------------------------------------------------------------

    async def connect_admin(self, websocket: WebSocket) -> None:
        """Register an already-authenticated admin WebSocket connection."""
        try:
            self._event_loop = asyncio.get_running_loop()
        except RuntimeError:
            pass
        await websocket.accept()
        async with self._lock:
            self._admin_connections.add(websocket)
        logger.info("Admin WebSocket connected. Total admin subscribers: %d", len(self._admin_connections))

    async def disconnect_admin(self, websocket: WebSocket) -> None:
        """Unregister an admin WebSocket connection."""
        async with self._lock:
            self._admin_connections.discard(websocket)
        logger.info("Admin WebSocket disconnected. Remaining admin subscribers: %d", len(self._admin_connections))

    async def broadcast_admin_event(self, event_type: str, data: Dict[str, Any]) -> int:
        """Broadcast a structured real-time event to all authenticated admin clients."""
        async with self._lock:
            targets = list(self._admin_connections)
        if not targets:
            return 0

        envelope = {
            "event": event_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "data": data,
        }
        sent = 0
        dead: List[WebSocket] = []
        for ws in targets:
            try:
                await ws.send_json(envelope)
                sent += 1
            except Exception:
                dead.append(ws)
        if dead:
            async with self._lock:
                for ws in dead:
                    self._admin_connections.discard(ws)
        return sent

    def notify_admin_event_threadsafe(self, event_type: str, data: Dict[str, Any]) -> None:
        """Schedule an admin event broadcast from a synchronous/background thread."""
        if not self._admin_connections:
            return
        loop = self._event_loop
        if loop is not None and loop.is_running():
            try:
                asyncio.run_coroutine_threadsafe(self.broadcast_admin_event(event_type, data), loop)
            except Exception as exc:
                logger.error("Failed to schedule admin WS event '%s': %s", event_type, exc)


# Global singleton instance
connection_manager = ConnectionManager()

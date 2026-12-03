"""
parking_service.py - Parking Lot and Slot Management Service.

Provides parsing, validation, and retrieval for calibrated parking lot
and slot definitions from JSON configuration files.
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.schemas.parking import (
    ParkingLotBase,
    ParkingLotDetailResponse,
    ParkingSlotResponse,
)


class ParkingService:
    """
    Service responsible for loading, validating, and managing
    parking lots and slot geometries.
    """

    def __init__(self, default_slots_file: Optional[Union[str, Path]] = None):
        self.default_slots_file = Path(default_slots_file or settings.PARKING_SLOTS_FILE)
        
        # Architectural multi-lot registry mapping lot_id to its metadata & source file
        self._lots_registry: Dict[str, Dict[str, Any]] = {
            settings.DEFAULT_LOT_ID: {
                "id": settings.DEFAULT_LOT_ID,
                "name": settings.DEFAULT_LOT_NAME,
                "address": getattr(settings, "DEFAULT_LOT_ADDRESS", None),
                "latitude": getattr(settings, "DEFAULT_LOT_LATITUDE", None),
                "longitude": getattr(settings, "DEFAULT_LOT_LONGITUDE", None),
                "camera_id": settings.DEFAULT_CAMERA_ID,
                "slots_file": self.default_slots_file,
            }
        }

    def register_lot(
        self,
        lot_id: str,
        name: str,
        slots_file: Union[str, Path],
        camera_id: str = "CAM_01",
        address: Optional[str] = None,
        latitude: Optional[float] = None,
        longitude: Optional[float] = None,
    ) -> None:
        """Register an additional parking lot facility."""
        self._lots_registry[lot_id] = {
            "id": lot_id,
            "name": name,
            "address": address,
            "latitude": latitude,
            "longitude": longitude,
            "camera_id": camera_id,
            "slots_file": Path(slots_file),
        }
        logger.info("Registered parking lot facility: %s (%s)", lot_id, name)

    def load_lot_data(self, lot_id: str) -> ParkingLotDetailResponse:
        """
        Load and validate parking lot data from the configured JSON file.

        Raises:
            KeyError: If lot_id is not registered.
            FileNotFoundError: If the slots JSON file does not exist.
            ValueError: If the JSON is corrupted, incomplete, or fails validation.
        """
        lot_meta = self._lots_registry.get(lot_id)
        if not lot_meta:
            raise KeyError(f"Parking lot '{lot_id}' is not registered.")

        file_path: Path = lot_meta["slots_file"]
        if not file_path.is_file():
            raise FileNotFoundError(f"Parking slots file not found at '{file_path}'.")

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Corrupted or invalid JSON in '{file_path}': {exc.msg} (line {exc.lineno})")
        except Exception as exc:
            raise ValueError(f"Unable to read parking slots file '{file_path}': {exc}")

        if not isinstance(data, dict):
            raise ValueError(f"Invalid root JSON structure in '{file_path}'. Expected JSON object.")

        slots_raw = data.get("slots")
        if not isinstance(slots_raw, list):
            raise ValueError(f"Missing or invalid 'slots' list in '{file_path}'.")

        # Determine frame resolution for normalization
        frame_res = data.get("frame_resolution")
        frame_w, frame_h = 1280, 720
        if isinstance(frame_res, (list, tuple)) and len(frame_res) == 2:
            try:
                frame_w, frame_h = int(frame_res[0]), int(frame_res[1])
            except (ValueError, TypeError):
                pass

        updated_at = data.get("updated_at")

        # Validate slots and compute normalized points
        validated_slots: List[ParkingSlotResponse] = []
        seen_slot_ids = set()

        for idx, item in enumerate(slots_raw):
            if not isinstance(item, dict):
                raise ValueError(f"Slot item at index {idx} must be an object.")

            slot_id = item.get("id") or item.get("slot_id")
            if not slot_id or not isinstance(slot_id, str) or not slot_id.strip():
                raise ValueError(f"Slot at index {idx} has an empty or missing 'id'.")

            slot_id = slot_id.strip().upper()
            if slot_id in seen_slot_ids:
                raise ValueError(f"Duplicate slot ID detected: '{slot_id}'. Every slot must have a unique ID.")
            seen_slot_ids.add(slot_id)

            points_raw = item.get("points")
            if not isinstance(points_raw, (list, tuple)) or len(points_raw) != 4:
                raise ValueError(
                    f"Slot '{slot_id}' must have exactly 4 corner points, got "
                    f"{len(points_raw) if isinstance(points_raw, (list, tuple)) else 'none'}."
                )

            pts_clean: List[List[float]] = []
            pts_norm: List[List[float]] = []

            for pt_idx, pt in enumerate(points_raw):
                if not isinstance(pt, (list, tuple)) or len(pt) != 2:
                    raise ValueError(f"Slot '{slot_id}' point {pt_idx + 1} must be an [x, y] pair.")

                try:
                    px, py = float(pt[0]), float(pt[1])
                except (ValueError, TypeError):
                    raise ValueError(f"Slot '{slot_id}' point {pt_idx + 1} contains non-numeric coordinates: {pt}")

                if px < 0.0 or py < 0.0:
                    raise ValueError(f"Slot '{slot_id}' point {pt_idx + 1} coordinates cannot be negative: ({px}, {py})")

                # If points are already normalized (<= 1.0)
                if px <= 1.0 and py <= 1.0 and frame_res is None:
                    nx, ny = px, py
                else:
                    nx = round(px / float(frame_w), 4)
                    ny = round(py / float(frame_h), 4)

                if not (0.0 <= nx <= 1.0 and 0.0 <= ny <= 1.0):
                    raise ValueError(
                        f"Slot '{slot_id}' normalized point {pt_idx + 1} ({nx}, {ny}) is outside range [0.0, 1.0]."
                    )

                pts_clean.append([px, py])
                pts_norm.append([nx, ny])

            validated_slots.append(
                ParkingSlotResponse(
                    slot_id=slot_id,
                    lot_id=lot_id,
                    points=pts_clean,
                    normalized_points=pts_norm,
                    corner_count=4,
                )
            )

        return ParkingLotDetailResponse(
            id=lot_id,
            name=lot_meta["name"],
            address=lot_meta.get("address"),
            latitude=lot_meta.get("latitude"),
            longitude=lot_meta.get("longitude"),
            total_slots=len(validated_slots),
            camera_id=lot_meta.get("camera_id", "CAM_01"),
            frame_resolution=[frame_w, frame_h] if frame_res else None,
            updated_at=str(updated_at) if updated_at else None,
            slots=validated_slots,
        )

    def get_all_lots(self) -> List[ParkingLotBase]:
        """Return summary list of all registered parking lots."""
        lots_summary: List[ParkingLotBase] = []
        for lot_id in self._lots_registry.keys():
            try:
                detail = self.load_lot_data(lot_id)
                lots_summary.append(
                    ParkingLotBase(
                        id=detail.id,
                        name=detail.name,
                        address=detail.address,
                        latitude=detail.latitude,
                        longitude=detail.longitude,
                        total_slots=detail.total_slots,
                        camera_id=detail.camera_id,
                        frame_resolution=detail.frame_resolution,
                        updated_at=detail.updated_at,
                    )
                )
            except Exception as exc:
                logger.warning("Could not load details for lot '%s': %s", lot_id, exc)
                meta = self._lots_registry[lot_id]
                lots_summary.append(
                    ParkingLotBase(
                        id=lot_id,
                        name=meta["name"],
                        address=meta.get("address"),
                        latitude=meta.get("latitude"),
                        longitude=meta.get("longitude"),
                        total_slots=0,
                        camera_id=meta.get("camera_id", "CAM_01"),
                    )
                )
        return lots_summary

    def get_lot(self, lot_id: str) -> ParkingLotDetailResponse:
        """Get full details including slots for a specific lot."""
        if lot_id not in self._lots_registry:
            raise KeyError(f"Parking lot '{lot_id}' not found.")
        return self.load_lot_data(lot_id)

    def get_slots(self, lot_id: str) -> List[ParkingSlotResponse]:
        """Get all slots for a specific lot."""
        lot_detail = self.get_lot(lot_id)
        return lot_detail.slots

    def get_slot(self, lot_id: str, slot_id: str) -> ParkingSlotResponse:
        """Get details of an individual parking slot."""
        slots = self.get_slots(lot_id)
        target = slot_id.strip().upper()
        for s in slots:
            if s.slot_id.upper() == target:
                return s
        raise KeyError(f"Slot '{slot_id}' not found in parking lot '{lot_id}'.")


# Singleton instance initialized with default config
parking_service = ParkingService()

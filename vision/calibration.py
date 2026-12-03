"""
calibration.py - Parking slot calibration and management module for PARKIT.

Supports persistent calibration with 4 primary workflows:
  1. Continue with Existing Calibration (live view of configured slots)
  2. Add New Parking Slots (non-destructive, automatically assigns next available unique ID)
  3. Edit Existing Parking Slots (redefine corners while preserving original ID)
  4. Full Recalibration (clean reset with explicit confirmations)
"""

import copy
import json
import logging
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import cv2
import numpy as np

# Import camera helpers
try:
    from camera import Camera, load_config
    from aruco_calibrator import ArucoPerspectiveCorrector
except ImportError:
    from vision.camera import Camera, load_config
    from vision.aruco_calibrator import ArucoPerspectiveCorrector

# Configure module logger
logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
logger = logging.getLogger("parkit.calibration")

DEFAULT_SLOTS_PATH = Path(__file__).resolve().parent / "parking_slots.json"


# ---------------------------------------------------------------------------
# Data Management & Validation
# ---------------------------------------------------------------------------

def validate_slot(slot: Dict[str, Any], frame_shape: Optional[Tuple[int, int]] = None) -> Tuple[bool, str]:
    """
    Validate a single parking slot structure and coordinates.

    Requirements:
      - slot must have a non-empty string 'id'
      - slot must have 'points' list of exactly 4 [x, y] coordinate pairs
      - points must be non-negative integers
      - polygon must have non-zero positive area (not collinear or collapsed)
    """
    if not isinstance(slot, dict):
        return False, "Slot must be a dictionary."

    slot_id = slot.get("id")
    if not slot_id or not isinstance(slot_id, str) or not slot_id.strip():
        return False, "Slot 'id' must be a non-empty string."

    points = slot.get("points")
    if not isinstance(points, (list, tuple)) or len(points) != 4:
        return False, f"Slot '{slot_id}' must contain exactly 4 corner points (got {len(points) if isinstance(points, (list, tuple)) else 'none'})."

    pts_array = []
    for i, pt in enumerate(points):
        if not isinstance(pt, (list, tuple)) or len(pt) != 2:
            return False, f"Slot '{slot_id}' point {i+1} must be an [x, y] pair."
        try:
            x, y = int(round(pt[0])), int(round(pt[1]))
        except (ValueError, TypeError):
            return False, f"Slot '{slot_id}' point {i+1} coordinates must be numbers."

        if x < 0 or y < 0:
            return False, f"Slot '{slot_id}' point {i+1} coordinates cannot be negative: ({x}, {y})."

        if frame_shape is not None and len(frame_shape) >= 2:
            dim1, dim2 = frame_shape[0], frame_shape[1]
            # Standardize resolution dimensions:
            # Handles both (width, height) from frame_resolution (e.g. 1280, 720)
            # and (height, width) from frame.shape (e.g. 720, 1280).
            if dim1 > dim2:
                w, h = dim1, dim2
            else:
                h, w = dim1, dim2

            if x > w + 50 or y > h + 50:  # Allow small margin for edge snaps
                return False, f"Slot '{slot_id}' point {i+1} ({x}, {y}) exceeds frame resolution ({w}x{h})."

        pts_array.append([x, y])

    # Check for degenerate/collapsed polygon
    np_pts = np.array(pts_array, dtype=np.int32)
    area = cv2.contourArea(np_pts)
    if area < 50:
        return False, f"Slot '{slot_id}' polygon area is too small or degenerate (area={area:.1f})."

    return True, ""


def validate_all_slots(slots: List[Dict[str, Any]], frame_shape: Optional[Tuple[int, int]] = None) -> Tuple[bool, str]:
    """
    Validate a full collection of parking slots.
    Ensures all slots are valid and have unique IDs.
    """
    if not isinstance(slots, list):
        return False, "Slots must be provided as a list."

    seen_ids = set()
    for slot in slots:
        ok, msg = validate_slot(slot, frame_shape)
        if not ok:
            return False, msg

        slot_id = slot["id"]
        if slot_id in seen_ids:
            return False, f"Duplicate slot ID detected: '{slot_id}'."
        seen_ids.add(slot_id)

    return True, ""


def get_next_slot_id(existing_slots: List[Dict[str, Any]]) -> str:
    """
    Compute the next available unique slot ID (e.g. P1, P2, P3...).
    Inspects existing IDs and generates the smallest available positive index.
    """
    existing_ids = {s.get("id", "").strip().upper() for s in existing_slots if isinstance(s, dict)}

    # Scan for next unused P<n>
    idx = 1
    while True:
        candidate = f"P{idx}"
        if candidate not in existing_ids:
            return candidate
        idx += 1


def load_parking_slots(filepath: Optional[Union[str, Path]] = None) -> List[Dict[str, Any]]:
    """
    Load parking slot definitions from JSON file safely.
    Returns an empty list if the file does not exist or is invalid.
    """
    path = Path(filepath) if filepath else DEFAULT_SLOTS_PATH
    if not path.is_file():
        logger.info("No existing parking slots file found at '%s'.", path)
        return []

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        slots_raw = data.get("slots", data) if isinstance(data, dict) else data
        if not isinstance(slots_raw, list):
            logger.warning("Invalid JSON format in '%s'. Expected list of slots.", path)
            return []

        valid_slots = []
        for item in slots_raw:
            # Handle legacy/alternate formats if needed
            if isinstance(item, dict) and "id" in item and "points" in item:
                # Sanitize points to pure ints
                clean_points = [[int(round(p[0])), int(round(p[1]))] for p in item["points"] if len(p) == 2]
                if len(clean_points) == 4:
                    valid_slots.append({"id": str(item["id"]).strip().upper(), "points": clean_points})

        logger.info("Loaded %d parking slot(s) from '%s'.", len(valid_slots), path)
        return valid_slots

    except Exception as exc:
        logger.error("Failed to load parking slots from '%s': %s", path, exc)
        return []


def save_parking_slots(
    slots: List[Dict[str, Any]],
    filepath: Optional[Union[str, Path]] = None,
    frame_resolution: Optional[Tuple[int, int]] = None,
) -> bool:
    """
    Save parking slots to JSON using atomic write and automatic backup.
    Prevents corrupting existing files and validates all data before writing.
    """
    path = Path(filepath) if filepath else DEFAULT_SLOTS_PATH

    # Validate before saving
    ok, err = validate_all_slots(slots, frame_resolution)
    if not ok:
        logger.error("Validation failed. Cannot save parking slots: %s", err)
        return False

    # Format JSON payload
    payload = {
        "version": "1.0",
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "slot_count": len(slots),
        "frame_resolution": list(frame_resolution) if frame_resolution else [1280, 720],
        "slots": [
            {
                "id": str(s["id"]).strip().upper(),
                "points": [[int(p[0]), int(p[1])] for p in s["points"]],
            }
            for s in slots
        ],
    }

    tmp_path = path.with_suffix(".tmp")
    bak_path = path.with_suffix(".bak")

    try:
        # Create backup if original exists
        if path.is_file():
            try:
                import shutil
                shutil.copy2(path, bak_path)
            except Exception as e:
                logger.warning("Could not create backup file: %s", e)

        # Write to temporary file
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
            f.flush()
            os.fsync(f.fileno())

        # Atomic replacement
        os.replace(tmp_path, path)
        logger.info("Successfully saved %d slot(s) to '%s'.", len(slots), path)
        return True

    except Exception as exc:
        logger.error("Error saving parking slots to '%s': %s", path, exc)
        if tmp_path.is_file():
            tmp_path.unlink(missing_ok=True)
        return False


# ---------------------------------------------------------------------------
# Visualizer & Overlay Rendering
# ---------------------------------------------------------------------------

def draw_slot_overlays(
    frame: np.ndarray,
    slots: List[Dict[str, Any]],
    current_points: Optional[List[List[int]]] = None,
    current_slot_id: Optional[str] = None,
    highlight_slot_id: Optional[str] = None,
    mode_banner: str = "",
    status_msg: str = "",
) -> np.ndarray:
    """
    Renders existing slots, in-progress clicks, HUD instructions,
    and corner indicators onto a copy of the frame.
    """
    display = frame.copy()
    h, w = display.shape[:2]

    # Semi-transparent overlay layer for polygons
    overlay = display.copy()

    # 1. Draw confirmed/existing slots
    for slot in slots:
        slot_id = slot.get("id", "")
        pts = np.array(slot.get("points", []), dtype=np.int32)
        if len(pts) != 4:
            continue

        is_highlighted = (slot_id == highlight_slot_id)

        # Highlighted (editing) gets bright yellow/gold; existing gets green/cyan
        poly_color = (0, 215, 255) if is_highlighted else (0, 200, 0)
        border_color = (0, 255, 255) if is_highlighted else (0, 255, 0)
        thickness = 3 if is_highlighted else 2

        # Draw translucent polygon fill
        cv2.fillPoly(overlay, [pts], poly_color)

        # Draw polygon border
        cv2.polylines(display, [pts], isClosed=True, color=border_color, thickness=thickness)

        # Draw corner circles
        for pt in pts:
            cv2.circle(display, tuple(pt), 4, (0, 255, 255) if is_highlighted else (255, 255, 255), -1)

        # Draw slot ID label at centroid
        moments = cv2.moments(pts)
        if moments["m00"] > 0:
            cx = int(moments["m10"] / moments["m00"])
            cy = int(moments["m01"] / moments["m00"])
        else:
            cx, cy = int(pts[:, 0].mean()), int(pts[:, 1].mean())

        label = f"{slot_id} [EDITING]" if is_highlighted else slot_id
        # Text shadow for visibility
        cv2.putText(display, label, (cx - 20, cy + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(display, label, (cx - 20, cy + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2, cv2.LINE_AA)

    # Blend translucent fill (alpha = 0.25)
    cv2.addWeighted(overlay, 0.25, display, 0.75, 0, display)

    # 2. Draw current in-progress points and connecting lines
    if current_points:
        pts = [tuple(p) for p in current_points]

        # Draw lines connecting already-clicked points
        for i in range(len(pts) - 1):
            cv2.line(display, pts[i], pts[i + 1], (0, 140, 255), 2, cv2.LINE_AA)

        # Draw corner markers with click sequence numbers (1, 2, 3...)
        for i, pt in enumerate(pts):
            cv2.circle(display, pt, 6, (0, 0, 255), -1)
            cv2.circle(display, pt, 8, (255, 255, 255), 2)
            cv2.putText(display, str(i + 1), (pt[0] + 10, pt[1] - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 2)

    # 3. Top HUD Banner
    hud_bg = display[:80, :].copy()
    cv2.rectangle(display, (0, 0), (w, 80), (20, 20, 20), -1)
    cv2.addWeighted(display[:80, :], 0.85, hud_bg, 0.15, 0, display[:80, :])

    # Header text
    mode_str = f"PARKIT CALIBRATION - {mode_banner}" if mode_banner else "PARKIT CALIBRATION"
    cv2.putText(display, mode_str, (15, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 255, 255), 2, cv2.LINE_AA)

    # Status / instructions
    if status_msg:
        cv2.putText(display, status_msg, (15, 52), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (220, 220, 220), 1, cv2.LINE_AA)
    elif current_slot_id:
        click_count = len(current_points) if current_points else 0
        info_txt = f"Defining '{current_slot_id}': Click corner {click_count + 1}/4 | [U] Undo | [C] Cancel Slot | [S] Save | [Q] Exit"
        cv2.putText(display, info_txt, (15, 52), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (0, 255, 0), 1, cv2.LINE_AA)

    # Bottom helper bar
    bar_txt = f"Total Slots: {len(slots)} | [U] Undo | [S] Save Changes | [Q/ESC] Return to Menu"
    cv2.putText(display, bar_txt, (15, h - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1, cv2.LINE_AA)

    return display


# ---------------------------------------------------------------------------
# Interactive Calibration Engine
# ---------------------------------------------------------------------------

class CalibrationSession:
    """
    State machine for interactive OpenCV calibration.
    """

    def __init__(self, mode: str, slots: List[Dict[str, Any]], slot_to_edit: Optional[str] = None):
        self.mode = mode  # 'VIEW', 'ADD', 'EDIT', 'RECALIBRATE'
        self.slots: List[Dict[str, Any]] = copy.deepcopy(slots)
        self.slot_to_edit = slot_to_edit
        self.current_points: List[List[int]] = []
        self.status_msg = ""
        self.pending_confirmation = False
        self.confirmation_action = ""
        self.last_frame_shape: Optional[Tuple[int, int]] = None
        self.unsaved_changes = False

        if self.mode == "ADD":
            self.current_slot_id = get_next_slot_id(self.slots)
        elif self.mode == "EDIT":
            self.current_slot_id = self.slot_to_edit
        elif self.mode == "RECALIBRATE":
            self.slots = []
            self.current_slot_id = "P1"
        else:
            self.current_slot_id = None

    def on_click(self, x: int, y: int) -> None:
        """Handle mouse click event."""
        if self.pending_confirmation or self.mode == "VIEW":
            return

        self.current_points.append([int(x), int(y)])
        logger.info("Captured point %d/4 for slot '%s': (%d, %d)", len(self.current_points), self.current_slot_id, x, y)

        if len(self.current_points) == 4:
            # 4 points collected! Validate new polygon
            new_slot = {"id": self.current_slot_id, "points": self.current_points}
            ok, err = validate_slot(new_slot, self.last_frame_shape)

            if not ok:
                self.status_msg = f"Invalid points: {err}. Please re-click slot {self.current_slot_id}."
                logger.warning(self.status_msg)
                self.current_points = []
                return

            if self.mode == "EDIT":
                # Replace slot with same ID
                for i, s in enumerate(self.slots):
                    if s["id"] == self.current_slot_id:
                        self.slots[i] = new_slot
                        break
                self.unsaved_changes = True
                self.status_msg = f"Slot '{self.current_slot_id}' updated! Press [S] to Save or [U] to undo."
                self.current_points = []
            else:
                # Mode ADD or RECALIBRATE: Add to list and advance ID
                self.slots.append(new_slot)
                self.unsaved_changes = True
                logger.info("Added completed slot: %s", self.current_slot_id)
                self.current_points = []
                self.current_slot_id = get_next_slot_id(self.slots)
                self.status_msg = f"Slot added! Defining next slot '{self.current_slot_id}'... Press [S] when done."

    def undo(self) -> None:
        """Undo last clicked point, or last completed slot."""
        if self.pending_confirmation:
            return

        if self.current_points:
            popped = self.current_points.pop()
            self.status_msg = f"Undid point ({popped[0]}, {popped[1]})."
            logger.info(self.status_msg)
        elif self.slots and self.mode in ("ADD", "RECALIBRATE"):
            removed = self.slots.pop()
            self.unsaved_changes = True
            self.current_slot_id = removed["id"]
            self.status_msg = f"Removed slot '{removed['id']}'. Redefining '{self.current_slot_id}'."
            logger.info(self.status_msg)
        else:
            self.status_msg = "Nothing to undo."

    def clear_current(self) -> None:
        """Clear current in-progress points for active slot."""
        if self.current_points:
            self.current_points = []
            self.status_msg = f"Cleared points for slot '{self.current_slot_id}'. Click 4 new corners."


# ---------------------------------------------------------------------------
# Calibration Controller
# ---------------------------------------------------------------------------

def run_calibration_gui(
    mode: str,
    slots_file: Optional[Union[str, Path]] = None,
    slot_to_edit: Optional[str] = None,
) -> bool:
    """
    Launch the OpenCV GUI window for viewing, adding, editing, or recalibrating slots.

    Args:
        mode: One of 'VIEW', 'ADD', 'EDIT', 'RECALIBRATE'
        slots_file: Path to parking_slots.json
        slot_to_edit: Slot ID string when mode is 'EDIT'

    Returns:
        bool: True if calibration was saved/confirmed, False otherwise.
    """
    slots_path = Path(slots_file) if slots_file else DEFAULT_SLOTS_PATH
    existing_slots = load_parking_slots(slots_path)

    # Initialize camera using parkit Camera module (preserves DroidCam & camera setup)
    camera = Camera()
    if not camera.open():
        print("\n[ERROR] Unable to access camera stream for calibration.")
        print("Please ensure your camera or DroidCam is connected and config.json is set up.\n")
        return False

    session = CalibrationSession(mode=mode, slots=existing_slots, slot_to_edit=slot_to_edit)
    corrector = ArucoPerspectiveCorrector()
    window_name = f"PARKIT - Calibration ({mode})"
    cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)

    def mouse_callback(event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN:
            session.on_click(x, y)

    cv2.setMouseCallback(window_name, mouse_callback)

    saved_successfully = False
    print(f"\n>>> Running Calibration Mode: {mode}")
    if mode == "ADD":
        print("    Click 4 corners for each new parking slot.")
        print("    Keys: [U] Undo point | [C] Cancel slot | [S] Save | [Q/ESC] Return")
    elif mode == "EDIT":
        print(f"    Redefining slot '{slot_to_edit}'. Click 4 new corners.")
        print("    Keys: [U] Undo point | [S] Save changes | [Q/ESC] Cancel")
    elif mode == "RECALIBRATE":
        print("    Full Recalibration: Click 4 corners for each slot starting from P1.")
        print("    Keys: [U] Undo | [S] Save | [Q/ESC] Cancel")
    elif mode == "VIEW":
        print("    Displaying active calibration. Press [Q] or [ESC] to return to menu.")

    try:
        while True:
            ret, frame = camera.read()
            if not ret or frame is None:
                time.sleep(0.05)
                continue

            frame, _ = corrector.process_frame(frame)
            session.last_frame_shape = frame.shape

            # Prepare overlay
            frame_with_overlay = draw_slot_overlays(
                frame=frame,
                slots=session.slots,
                current_points=session.current_points,
                current_slot_id=session.current_slot_id,
                highlight_slot_id=slot_to_edit if mode == "EDIT" else None,
                mode_banner=mode,
                status_msg=session.status_msg,
            )

            cv2.imshow(window_name, frame_with_overlay)
            key = cv2.waitKey(1) & 0xFF

            # Handle Keyboard Input
            if key in (ord("q"), ord("Q"), 27):  # Q or ESC
                if session.unsaved_changes:
                    print("\n[WARNING] You have unsaved calibration changes.")
                    choice = input("Do you want to exit without saving? (y/n): ").strip().lower()
                    if choice == "y":
                        break
                    else:
                        continue
                else:
                    break

            elif key in (ord("u"), ord("U")):
                session.undo()

            elif key in (ord("c"), ord("C")):
                session.clear_current()

            elif key in (ord("s"), ord("S")):
                if mode == "VIEW":
                    session.status_msg = "View-only mode. No changes to save."
                    continue

                if session.current_points:
                    session.status_msg = f"Slot '{session.current_slot_id}' is incomplete (only {len(session.current_points)}/4 points). Finish or clear it first."
                    print(f"\n[WARNING] {session.status_msg}")
                    continue

                if not session.slots:
                    session.status_msg = "No parking slots defined! Nothing to save."
                    print(f"\n[WARNING] {session.status_msg}")
                    continue

                # Explicit confirmation prompt
                print("\n" + "=" * 60)
                print(f"  CONFIRMATION REQUIRED - Save {len(session.slots)} slot(s)?")
                for s in session.slots:
                    print(f"    - {s['id']}: 4 points defined")
                print("=" * 60)
                confirm = input("Are you sure you want to save this calibration? (y/n): ").strip().lower()

                if confirm == "y":
                    h, w = frame.shape[:2]
                    if save_parking_slots(session.slots, filepath=slots_path, frame_resolution=(w, h)):
                        session.status_msg = f"Successfully saved {len(session.slots)} slots! Press [Q] to return."
                        print(f"\n[SUCCESS] Saved {len(session.slots)} slots to '{slots_path}'.")
                        session.unsaved_changes = False
                        saved_successfully = True
                    else:
                        session.status_msg = "Failed to save calibration. Check console for error."
                else:
                    session.status_msg = "Save cancelled by user."
                    print("\n[INFO] Save cancelled.")

    finally:
        camera.release()
        cv2.destroyAllWindows()

    return saved_successfully


# ---------------------------------------------------------------------------
# Interactive Menu (Requirement 2)
# ---------------------------------------------------------------------------

def run_calibration_menu() -> None:
    """
    Main interactive menu interface:
      1. Continue with Existing Calibration
      2. Add New Parking Slots
      3. Edit Existing Parking Slots
      4. Full Recalibration
      5. Exit
    """
    slots_path = DEFAULT_SLOTS_PATH

    while True:
        existing_slots = load_parking_slots(slots_path)
        slot_ids = [s["id"] for s in existing_slots]

        print("\n" + "=" * 62)
        print("       PARKIT - Parking Slot Calibration Management")
        print("=" * 62)
        if existing_slots:
            print(f"  Current Calibration : {len(existing_slots)} slot(s) configured")
            print(f"  Slot IDs            : {', '.join(slot_ids)}")
        else:
            print("  Current Calibration : [NO CALIBRATION FOUND]")
        print("-" * 62)
        print("  1. Continue with Existing Calibration")
        print("  2. Add New Parking Slots")
        print("  3. Edit Existing Parking Slots")
        print("  4. Full Recalibration")
        print("  5. Live Occupancy Detection (EMPTY / OCCUPIED / UNCERTAIN)")
        print("  6. Exit")
        print("=" * 62)

        # If no calibration exists, notify and automatically launch fresh calibration
        if not existing_slots:
            print("\n[NOTICE] No existing calibration file found.")
            start_fresh = input("Start fresh calibration session now? (Y/n): ").strip().lower()
            if start_fresh in ("", "y", "yes"):
                run_calibration_gui(mode="ADD", slots_file=slots_path)
                continue
            else:
                print("Exiting...")
                break

        choice = input("Enter choice (1-6): ").strip()

        if choice == "1":
            print("\n>>> Launching Live View with Existing Calibration...")
            run_calibration_gui(mode="VIEW", slots_file=slots_path)

        elif choice == "2":
            next_id = get_next_slot_id(existing_slots)
            print(f"\n>>> Launching 'Add New Parking Slots' (Starting from {next_id})...")
            run_calibration_gui(mode="ADD", slots_file=slots_path)

        elif choice == "3":
            if not existing_slots:
                print("\n[WARNING] No slots available to edit.")
                continue

            print(f"\nConfigured slots: {', '.join(slot_ids)}")
            target_id = input("Enter slot ID to edit (e.g. P1) or press Enter to cancel: ").strip().upper()
            if not target_id:
                print("Edit cancelled.")
                continue

            if target_id not in slot_ids:
                print(f"[ERROR] Slot '{target_id}' does not exist.")
                continue

            print(f"\n>>> Launching 'Edit Slot' for {target_id}...")
            run_calibration_gui(mode="EDIT", slots_file=slots_path, slot_to_edit=target_id)

        elif choice == "4":
            print("\n" + "!" * 62)
            print("  WARNING: FULL RECALIBRATION")
            print("  This will erase all current parking slots upon confirmation.")
            print("!" * 62)
            confirm = input("Are you sure you want to perform full recalibration? (yes/no): ").strip().lower()
            if confirm in ("yes", "y"):
                print("\n>>> Launching Full Recalibration...")
                run_calibration_gui(mode="RECALIBRATE", slots_file=slots_path)
            else:
                print("\n[INFO] Recalibration cancelled.")

        elif choice == "5":
            print("\n>>> Launching Step 6: Live Occupancy Visualizer (EMPTY / OCCUPIED / UNCERTAIN)...")
            try:
                from visualizer import run_live_visualizer
            except ImportError:
                from vision.visualizer import run_live_visualizer
            run_live_visualizer()

        elif choice == "6":
            print("\nExiting PARKIT. Goodbye!\n")
            break

        else:
            print("\n[INVALID] Please enter an option between 1 and 6.")


if __name__ == "__main__":
    run_calibration_menu()

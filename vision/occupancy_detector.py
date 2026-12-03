"""
occupancy_detector.py - Traditional Computer Vision Parking Occupancy Detection.

Analyzes parking slots using traditional OpenCV techniques:
  - Polygon-based ROI extraction
  - Grayscale comparison and absolute differencing (cv2.absdiff)
  - Ambient illumination compensation
  - Thresholding & morphological noise filtering
  - Ratio of changed pixels within polygon mask
  - Three-state classification: EMPTY, OCCUPIED, UNCERTAIN
  - Multi-frame temporal smoothing to prevent flickering
  - Interactive reference capture and live visualization
"""

import copy
import json
import logging
import os
import time
from collections import deque
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import cv2
import numpy as np

# Import camera and calibration helpers
try:
    from camera import Camera, load_config as load_cam_config
    from parking_slots import DEFAULT_SLOTS_PATH, load_parking_slots
except ImportError:
    from vision.camera import Camera, load_config as load_cam_config
    from vision.parking_slots import DEFAULT_SLOTS_PATH, load_parking_slots

# Configure module logger
logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
logger = logging.getLogger("parkit.occupancy")

DEFAULT_OCCUPANCY_CONFIG_PATH = Path(__file__).resolve().parent / "occupancy_config.json"
DEFAULT_REFERENCES_DIR = Path(__file__).resolve().parent / "references"


# ---------------------------------------------------------------------------
# Occupancy Configuration Management
# ---------------------------------------------------------------------------

DEFAULT_CONFIG: Dict[str, Any] = {
    "diff_threshold": 25,
    "empty_threshold": 0.10,
    "occupied_threshold": 0.25,
    "blur_threshold": 25.0,
    "temporal_window_size": 10,
    "temporal_stability_ratio": 0.70,
    "ambient_light_compensation": True,
    "references_dir": "references",
}


def load_occupancy_config(config_path: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
    """Load occupancy detection thresholds and settings from JSON."""
    path = Path(config_path) if config_path else DEFAULT_OCCUPANCY_CONFIG_PATH
    config = copy.deepcopy(DEFAULT_CONFIG)

    if not path.is_file():
        logger.info("Occupancy config not found at '%s'. Creating default configuration.", path)
        save_occupancy_config(config, path)
        return config

    try:
        with open(path, "r", encoding="utf-8") as f:
            user_config = json.load(f)
            if isinstance(user_config, dict):
                config.update(user_config)
                logger.info("Loaded occupancy configuration from '%s'", path)
    except Exception as exc:
        logger.error("Failed to parse occupancy config '%s': %s. Using defaults.", path, exc)

    return config


def save_occupancy_config(config: Dict[str, Any], config_path: Optional[Union[str, Path]] = None) -> bool:
    """Save occupancy configuration to JSON file safely."""
    path = Path(config_path) if config_path else DEFAULT_OCCUPANCY_CONFIG_PATH
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2)
        return True
    except Exception as exc:
        logger.error("Failed to save occupancy config to '%s': %s", path, exc)
        return False


# ---------------------------------------------------------------------------
# Reference Image Management
# ---------------------------------------------------------------------------

def get_reference_dir(base_dir: Optional[Union[str, Path]] = None) -> Path:
    """Resolve directory path for saving reference images."""
    if base_dir:
        p = Path(base_dir)
        return p if p.is_absolute() else Path(__file__).resolve().parent / p
    return DEFAULT_REFERENCES_DIR


def get_reference_path(slot_id: str, ref_dir: Optional[Union[str, Path]] = None) -> Path:
    """Return file path for a slot's empty-state reference image."""
    d = get_reference_dir(ref_dir)
    return d / f"{slot_id.strip().upper()}.png"


def has_reference(slot_id: str, ref_dir: Optional[Union[str, Path]] = None) -> bool:
    """Check if an empty-state reference image exists on disk."""
    return get_reference_path(slot_id, ref_dir).is_file()


def load_reference_image(slot_id: str, ref_dir: Optional[Union[str, Path]] = None) -> Optional[np.ndarray]:
    """Load empty-state reference image as BGR numpy array."""
    path = get_reference_path(slot_id, ref_dir)
    if not path.is_file():
        return None
    img = cv2.imread(str(path))
    if img is None:
        logger.warning("Could not read reference image at '%s'", path)
        return None
    return img


def save_reference_image(
    slot_id: str,
    roi_image: np.ndarray,
    ref_dir: Optional[Union[str, Path]] = None,
    overwrite: bool = False,
) -> Tuple[bool, str]:
    """
    Save an empty reference image for the given slot.
    Refuses to overwrite if overwrite=False and the file already exists.
    """
    path = get_reference_path(slot_id, ref_dir)
    if path.is_file() and not overwrite:
        return False, f"Reference image for '{slot_id}' already exists. Confirmation required to overwrite."

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        success = cv2.imwrite(str(path), roi_image)
        if success:
            logger.info("Saved reference image for slot '%s' -> %s", slot_id, path)
            return True, f"Reference saved for '{slot_id}'."
        return False, "Failed to encode image with cv2.imwrite."
    except Exception as exc:
        return False, f"Error saving reference: {exc}"


# ---------------------------------------------------------------------------
# ROI & Polygon Extraction
# ---------------------------------------------------------------------------

def extract_slot_roi(
    frame: np.ndarray,
    points: List[List[int]],
) -> Tuple[Optional[np.ndarray], Optional[np.ndarray], Tuple[int, int]]:
    """
    Extract the bounding-box ROI and binary mask for a 4-point polygon.

    Args:
        frame: Source image (BGR)
        points: 4 corner points [[x, y], ...]

    Returns:
        roi: Sub-image cropped to polygon bounding box
        mask: Binary mask of same size as ROI (255 inside polygon, 0 outside)
        origin: (min_x, min_y) coordinate in the source frame
    """
    h_frame, w_frame = frame.shape[:2]
    np_pts = np.array(points, dtype=np.int32)

    min_x = max(0, int(np_pts[:, 0].min()))
    max_x = min(w_frame, int(np_pts[:, 0].max()))
    min_y = max(0, int(np_pts[:, 1].min()))
    max_y = min(h_frame, int(np_pts[:, 1].max()))

    if max_x <= min_x or max_y <= min_y:
        return None, None, (0, 0)

    roi = frame[min_y:max_y, min_x:max_x].copy()
    pts_relative = np_pts - [min_x, min_y]

    mask = np.zeros((max_y - min_y, max_x - min_x), dtype=np.uint8)
    cv2.fillPoly(mask, [pts_relative], 255)

    return roi, mask, (min_x, min_y)


# ---------------------------------------------------------------------------
# Traditional Computer Vision Occupancy Detection Algorithm
# ---------------------------------------------------------------------------

def compute_slot_occupancy(
    current_roi: np.ndarray,
    ref_roi: np.ndarray,
    mask: np.ndarray,
    config: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Compare current slot ROI against its empty-state reference using traditional CV.

    Pipeline:
      1. Blur check via Laplacian variance.
      2. Dimension alignment check.
      3. Grayscale conversion and Gaussian blur.
      4. Ambient light compensation (normalizes global illumination shifts).
      5. Absolute difference (cv2.absdiff).
      6. Thresholding to identify changed regions.
      7. Polygon masking (exclude pixels outside slot boundary).
      8. Morphological opening (noise reduction).
      9. Changed-pixel ratio calculation (change_score).
      10. Three-state classification: EMPTY, OCCUPIED, UNCERTAIN.
    """
    diff_thresh = int(config.get("diff_threshold", 35))
    empty_thresh = float(config.get("empty_threshold", 0.12))
    occ_thresh = float(config.get("occupied_threshold", 0.28))
    blur_thresh = float(config.get("blur_threshold", 30.0))
    ambient_comp = bool(config.get("ambient_light_compensation", True))

    result: Dict[str, Any] = {
        "state": "UNCERTAIN",
        "change_score": 0.0,
        "reason": "",
        "blur_score": 0.0,
        "details": {},
    }

    # 1. Blur detection
    cur_gray_full = cv2.cvtColor(current_roi, cv2.COLOR_BGR2GRAY) if current_roi.ndim == 3 else current_roi
    laplacian_var = float(cv2.Laplacian(cur_gray_full, cv2.CV_64F).var())
    result["blur_score"] = laplacian_var

    if laplacian_var < blur_thresh:
        result["state"] = "UNCERTAIN"
        result["reason"] = f"Image blurry or low contrast (sharpness={laplacian_var:.1f} < {blur_thresh})"
        return result

    # 2. Check dimension compatibility
    if current_roi.shape[:2] != ref_roi.shape[:2]:
        # Resize reference to match if slight mismatch
        ref_roi = cv2.resize(ref_roi, (current_roi.shape[1], current_roi.shape[0]))

    if mask.shape[:2] != current_roi.shape[:2]:
        mask = cv2.resize(mask, (current_roi.shape[1], current_roi.shape[0]), interpolation=cv2.INTER_NEAREST)

    # 3. Grayscale conversion & Gaussian smoothing
    ref_gray = cv2.cvtColor(ref_roi, cv2.COLOR_BGR2GRAY) if ref_roi.ndim == 3 else ref_roi
    cur_gray = cur_gray_full

    cur_blur = cv2.GaussianBlur(cur_gray, (5, 5), 0)
    ref_blur = cv2.GaussianBlur(ref_gray, (5, 5), 0)

    # 4. Ambient illumination compensation
    # Estimate global lighting change using the outer perimeter ring of the slot mask
    if ambient_comp:
        kernel_ring = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        eroded_mask = cv2.erode(mask, kernel_ring)
        border_mask = cv2.subtract(mask, eroded_mask)

        if np.count_nonzero(border_mask) > 20:
            cur_ambient = float(cv2.mean(cur_blur, mask=border_mask)[0])
            ref_ambient = float(cv2.mean(ref_blur, mask=border_mask)[0])
            diff_mean = cur_ambient - ref_ambient
        else:
            diff_mean = float(cv2.mean(cur_blur, mask=mask)[0]) - float(cv2.mean(ref_blur, mask=mask)[0])

        # Clamp lighting compensation to reasonable bounds (-60 to +60)
        diff_mean = max(-60.0, min(60.0, diff_mean))
        ref_adj = np.clip(ref_blur.astype(np.float32) + diff_mean, 0, 255).astype(np.uint8)
    else:
        diff_mean = 0.0
        ref_adj = ref_blur

    # 5. Absolute difference
    diff = cv2.absdiff(cur_blur, ref_adj)

    # 6. Thresholding
    _, thresh = cv2.threshold(diff, diff_thresh, 255, cv2.THRESH_BINARY)

    # 7. Apply polygon mask
    thresh_masked = cv2.bitwise_and(thresh, thresh, mask=mask)

    # 8. Morphological opening to suppress salt-and-pepper sensor noise
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    cleaned_diff = cv2.morphologyEx(thresh_masked, cv2.MORPH_OPEN, kernel)

    # 9. Changed pixel ratio
    total_slot_pixels = int(np.count_nonzero(mask))
    if total_slot_pixels == 0:
        result["state"] = "UNCERTAIN"
        result["reason"] = "Mask contains 0 pixels"
        return result

    changed_pixels = int(np.count_nonzero(cleaned_diff))
    change_score = changed_pixels / float(total_slot_pixels)
    result["change_score"] = change_score

    # 10. Three-state classification
    if change_score <= empty_thresh:
        result["state"] = "EMPTY"
        result["reason"] = f"Diff {change_score:.1%} <= empty thresh {empty_thresh:.1%}"
    elif change_score >= occ_thresh:
        result["state"] = "OCCUPIED"
        result["reason"] = f"Diff {change_score:.1%} >= occ thresh {occ_thresh:.1%}"
    else:
        result["state"] = "UNCERTAIN"
        result["reason"] = f"Diff {change_score:.1%} is between {empty_thresh:.1%} and {occ_thresh:.1%}"

    result["details"] = {
        "changed_pixels": changed_pixels,
        "total_pixels": total_slot_pixels,
        "diff_mean": float(diff_mean) if ambient_comp else 0.0,
    }

    return result


# ---------------------------------------------------------------------------
# Temporal Stability Filter (Requirement 5)
# ---------------------------------------------------------------------------

class TemporalSlotFilter:
    """
    Maintains a rolling window of detection states and scores for each slot.
    Requires consistent detection across multiple frames before transitioning.
    """

    def __init__(self, window_size: int = 10, stability_ratio: float = 0.70):
        self.window_size = max(3, window_size)
        self.stability_ratio = max(0.5, min(1.0, stability_ratio))
        self.histories: Dict[str, deque] = {}
        self.score_histories: Dict[str, deque] = {}
        self.last_stable_states: Dict[str, str] = {}

    def update(self, slot_id: str, raw_state: str, change_score: float) -> Tuple[str, float]:
        """
        Record a frame detection and return the temporally stabilized state and score.
        """
        if slot_id not in self.histories:
            self.histories[slot_id] = deque(maxlen=self.window_size)
            self.score_histories[slot_id] = deque(maxlen=self.window_size)
            self.last_stable_states[slot_id] = "UNCERTAIN"

        self.histories[slot_id].append(raw_state)
        self.score_histories[slot_id].append(change_score)

        history = self.histories[slot_id]
        scores = self.score_histories[slot_id]
        smoothed_score = float(np.mean(scores))

        # Count frequencies in recent window
        counts: Dict[str, int] = {"EMPTY": 0, "OCCUPIED": 0, "UNCERTAIN": 0}
        for s in history:
            counts[s] = counts.get(s, 0) + 1

        total = len(history)
        threshold = int(np.ceil(total * self.stability_ratio))

        # Check for stable state
        for state in ("EMPTY", "OCCUPIED"):
            if counts[state] >= threshold:
                self.last_stable_states[slot_id] = state
                return state, smoothed_score

        # If window is full of UNCERTAIN, or erratic fluctuations occur
        if counts["UNCERTAIN"] >= threshold:
            self.last_stable_states[slot_id] = "UNCERTAIN"
            return "UNCERTAIN", smoothed_score

        # Fluctuating / transitional -> return UNCERTAIN during transitions
        return "UNCERTAIN", smoothed_score

    def reset(self, slot_id: Optional[str] = None) -> None:
        """Reset history for a specific slot or all slots."""
        if slot_id:
            if slot_id in self.histories:
                self.histories[slot_id].clear()
                self.score_histories[slot_id].clear()
                self.last_stable_states[slot_id] = "UNCERTAIN"
        else:
            self.histories.clear()
            self.score_histories.clear()
            self.last_stable_states.clear()


# ---------------------------------------------------------------------------
# Live Visualization Renderer (Requirement 6)
# ---------------------------------------------------------------------------

STATE_COLORS = {
    "EMPTY": (0, 220, 0),       # Green
    "OCCUPIED": (0, 0, 230),    # Red
    "UNCERTAIN": (0, 220, 255),  # Yellow
}


def draw_occupancy_frame(
    frame: np.ndarray,
    slots: List[Dict[str, Any]],
    slot_results: Dict[str, Dict[str, Any]],
    selected_slot_id: Optional[str] = None,
    show_telemetry: bool = False,
    is_paused: bool = False,
    status_banner: str = "",
) -> np.ndarray:
    """
    Renders polygons, state colors, change score labels, telemetry,
    and control HUD onto a copy of the camera frame.
    """
    display = frame.copy()
    h, w = display.shape[:2]
    overlay = display.copy()

    counts = {"EMPTY": 0, "OCCUPIED": 0, "UNCERTAIN": 0}

    # 1. Draw slots with color coding
    for slot in slots:
        slot_id = slot.get("id", "")
        pts = np.array(slot.get("points", []), dtype=np.int32)
        if len(pts) != 4:
            continue

        res = slot_results.get(slot_id, {})
        state = res.get("state", "UNCERTAIN")
        score = res.get("change_score", 0.0)
        counts[state] = counts.get(state, 0) + 1

        color = STATE_COLORS.get(state, (0, 220, 255))
        is_selected = (slot_id == selected_slot_id)

        # Translucent fill
        cv2.fillPoly(overlay, [pts], color)

        # Border outline (thicker if selected)
        border_thick = 4 if is_selected else 2
        border_color = (255, 255, 255) if is_selected else color
        cv2.polylines(display, [pts], isClosed=True, color=border_color, thickness=border_thick)

        # Corner markers
        for pt in pts:
            cv2.circle(display, tuple(pt), 4, (255, 255, 255) if is_selected else color, -1)

        # Centroid calculation for text
        moments = cv2.moments(pts)
        if moments["m00"] > 0:
            cx = int(moments["m10"] / moments["m00"])
            cy = int(moments["m01"] / moments["m00"])
        else:
            cx, cy = int(pts[:, 0].mean()), int(pts[:, 1].mean())

        # Main label: ID + State
        label = f"{slot_id}: {state}"
        score_label = f"Diff: {score:.1%}"
        if is_selected:
            label += " [*]"

        # Draw text with dark background badge
        cv2.putText(display, label, (cx - 40, cy - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(display, label, (cx - 40, cy - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)

        cv2.putText(display, score_label, (cx - 40, cy + 18), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(display, score_label, (cx - 40, cy + 18), cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1, cv2.LINE_AA)

    # Blend polygon fills (alpha = 0.22)
    cv2.addWeighted(overlay, 0.22, display, 0.78, 0, display)

    # 2. Top Header HUD Bar
    hud_bg = display[:85, :].copy()
    cv2.rectangle(display, (0, 0), (w, 85), (20, 20, 20), -1)
    cv2.addWeighted(display[:85, :], 0.88, hud_bg, 0.12, 0, display[:85, :])

    # Header line: Summary counts
    status_str = f"PARKLINK OCCUPANCY  |  Total: {len(slots)}  "
    status_str += f"[EMPTY: {counts['EMPTY']}]  [OCCUPIED: {counts['OCCUPIED']}]  [UNCERTAIN: {counts['UNCERTAIN']}]"
    if is_paused:
        status_str += "  ** PAUSED **"

    cv2.putText(display, status_str, (15, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2, cv2.LINE_AA)

    # Controls help line
    sel_txt = f"Selected: '{selected_slot_id}'" if selected_slot_id else "No slot selected"
    ctrl_txt = f"{sel_txt} | [TAB/1-9] Select | [E] Capture Ref | [T] Telemetry | [P] Pause | [Q] Exit"
    cv2.putText(display, ctrl_txt, (15, 52), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 230, 255), 1, cv2.LINE_AA)

    # Notification / feedback banner line
    if status_banner:
        cv2.putText(display, status_banner, (15, 75), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (0, 255, 0), 1, cv2.LINE_AA)

    # 3. Telemetry Overlay (if T pressed)
    if show_telemetry:
        card_w, card_h = 360, 25 + len(slots) * 24
        cv2.rectangle(display, (w - card_w - 10, 95), (w - 10, 95 + card_h), (25, 25, 25), -1)
        cv2.rectangle(display, (w - card_w - 10, 95), (w - 10, 95 + card_h), (100, 100, 100), 1)

        cv2.putText(display, "TELEMETRY & CHANGE SCORES", (w - card_w, 115), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1, cv2.LINE_AA)
        y_off = 140
        for slot in slots:
            sid = slot.get("id", "")
            res = slot_results.get(sid, {})
            score = res.get("change_score", 0.0)
            state = res.get("state", "UNCERTAIN")
            color = STATE_COLORS.get(state, (0, 220, 255))
            txt = f"{sid}: {state:9s} Score: {score:5.1%}"
            cv2.putText(display, txt, (w - card_w, y_off), cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1, cv2.LINE_AA)
            y_off += 24

    return display


# ---------------------------------------------------------------------------
# Occupancy Monitoring Loop (Live Execution)
# ---------------------------------------------------------------------------

def run_occupancy_detector(
    camera: Optional[Camera] = None,
    slots_file: Optional[Union[str, Path]] = None,
    config_file: Optional[Union[str, Path]] = None,
) -> None:
    """
    Main live parking occupancy detection loop.
    Continuously captures camera frames, analyzes every calibrated slot,
    applies temporal filtering, and presents real-time color-coded HUD.
    """
    slots_path = Path(slots_file) if slots_file else DEFAULT_SLOTS_PATH
    slots = load_parking_slots(slots_path)

    if not slots:
        print("\n[CRITICAL] No parking slots found in 'parking_slots.json'.")
        print("Please run calibration first (python vision/main.py -> Option 2) before starting detection.\n")
        return

    # Load occupancy configuration
    config = load_occupancy_config(config_file)
    ref_dir = get_reference_dir(config.get("references_dir"))
    ref_dir.mkdir(parents=True, exist_ok=True)

    # Initialize Temporal Filter
    window_size = int(config.get("temporal_window_size", 10))
    stability_ratio = float(config.get("temporal_stability_ratio", 0.70))
    temporal_filter = TemporalSlotFilter(window_size=window_size, stability_ratio=stability_ratio)

    # Open camera (reuses existing DroidCam/USB setup)
    cam = camera if camera is not None else Camera()
    if not cam.is_opened() and not cam.open():
        print("\n[CRITICAL] Failed to open camera stream for occupancy detection.")
        return

    # Verify and check reference images for slots
    missing_refs = [s["id"] for s in slots if not has_reference(s["id"], ref_dir)]
    if missing_refs:
        print("\n" + "!" * 65)
        print(f"  [WARNING] Missing empty-state reference images for {len(missing_refs)} slot(s):")
        print(f"  Slot IDs : {', '.join(missing_refs)}")
        print("  These slots will report 'UNCERTAIN' until references are captured.")
        print("  To capture: Select a slot with [TAB] and press [E] while slot is empty.")
        print("!" * 65 + "\n")

    window_title = "PARKLINK - Live Occupancy Detection (OpenCV)"
    cv2.namedWindow(window_title, cv2.WINDOW_NORMAL)

    # State tracking variables
    slot_ids = [s["id"] for s in slots]
    selected_idx = 0
    show_telemetry = False
    is_paused = False
    status_banner = "Press [E] to capture reference for selected slot | [T] Toggle Scores"
    banner_timer = time.time() + 4.0

    last_results: Dict[str, Dict[str, Any]] = {}

    print("=" * 65)
    print("  PARKLINK Live Occupancy Detection Active")
    print("  Controls:")
    print("    [TAB] / [1-9] : Select parking slot")
    print("    [E]           : Capture empty-state reference for selected slot")
    print("    [T]           : Toggle telemetry / score card")
    print("    [P]           : Pause / Resume updates")
    print("    [Q] / [ESC]   : Exit")
    print("=" * 65)

    try:
        while True:
            ret, frame = cam.read()
            if not ret or frame is None:
                status_banner = "Camera disconnected or frame dropped..."
                time.sleep(0.05)
                continue

            h_frame, w_frame = frame.shape[:2]
            current_selected_id = slot_ids[selected_idx] if slot_ids else None

            # Clear temporary status banner after expiration
            if status_banner and time.time() > banner_timer:
                status_banner = ""

            # Only recompute occupancy if not paused
            if not is_paused:
                current_results: Dict[str, Dict[str, Any]] = {}

                for slot in slots:
                    sid = slot["id"]
                    pts = slot["points"]

                    # 1. Check if empty reference exists
                    if not has_reference(sid, ref_dir):
                        current_results[sid] = {
                            "state": "UNCERTAIN",
                            "change_score": 0.0,
                            "reason": "Missing reference image",
                        }
                        temporal_filter.update(sid, "UNCERTAIN", 0.0)
                        continue

                    # 2. Extract ROI and Mask
                    cur_roi, mask, origin = extract_slot_roi(frame, pts)
                    if cur_roi is None or mask is None:
                        current_results[sid] = {
                            "state": "UNCERTAIN",
                            "change_score": 0.0,
                            "reason": "Out of frame bounds",
                        }
                        temporal_filter.update(sid, "UNCERTAIN", 0.0)
                        continue

                    # 3. Load saved empty-state reference
                    ref_roi = load_reference_image(sid, ref_dir)
                    if ref_roi is None:
                        current_results[sid] = {
                            "state": "UNCERTAIN",
                            "change_score": 0.0,
                            "reason": "Corrupt reference image",
                        }
                        temporal_filter.update(sid, "UNCERTAIN", 0.0)
                        continue

                    # 4. Compute traditional CV difference
                    raw_res = compute_slot_occupancy(cur_roi, ref_roi, mask, config)

                    # 5. Apply multi-frame temporal smoothing
                    stable_state, smoothed_score = temporal_filter.update(
                        sid, raw_res["state"], raw_res["change_score"]
                    )

                    current_results[sid] = {
                        "state": stable_state,
                        "change_score": smoothed_score,
                        "raw_state": raw_res["state"],
                        "raw_score": raw_res["change_score"],
                        "reason": raw_res.get("reason", ""),
                    }

                last_results = current_results

            # Render visualization
            vis_frame = draw_occupancy_frame(
                frame=frame,
                slots=slots,
                slot_results=last_results,
                selected_slot_id=current_selected_id,
                show_telemetry=show_telemetry,
                is_paused=is_paused,
                status_banner=status_banner,
            )

            cv2.imshow(window_title, vis_frame)
            key = cv2.waitKey(1) & 0xFF

            # --- Key Controls ---
            if key in (ord("q"), ord("Q"), 27):  # Q or ESC
                print("\n[INFO] Exiting occupancy detection...")
                break

            elif key in (ord("p"), ord("P")):  # P: Pause
                is_paused = not is_paused
                status_banner = "Occupancy analysis PAUSED" if is_paused else "Occupancy analysis RESUMED"
                banner_timer = time.time() + 2.5
                logger.info(status_banner)

            elif key in (ord("t"), ord("T")):  # T: Toggle telemetry
                show_telemetry = not show_telemetry
                status_banner = f"Telemetry overlay: {'ON' if show_telemetry else 'OFF'}"
                banner_timer = time.time() + 2.0

            elif key == 9:  # TAB: Cycle selected slot
                if slot_ids:
                    selected_idx = (selected_idx + 1) % len(slot_ids)
                    status_banner = f"Selected slot: {slot_ids[selected_idx]}"
                    banner_timer = time.time() + 2.0

            elif ord("1") <= key <= ord("9"):  # Number key 1-9 to select slot directly
                target_num = key - ord("1")
                if target_num < len(slot_ids):
                    selected_idx = target_num
                    status_banner = f"Selected slot: {slot_ids[selected_idx]}"
                    banner_timer = time.time() + 2.0

            elif key in (ord("e"), ord("E")):  # E: Capture Reference
                if not current_selected_id:
                    status_banner = "No slot selected for reference capture."
                    banner_timer = time.time() + 2.5
                    continue

                target_slot = next((s for s in slots if s["id"] == current_selected_id), None)
                if target_slot is None:
                    continue

                # Confirm if overwriting existing reference
                if has_reference(current_selected_id, ref_dir):
                    print(f"\n[CONFIRMATION] Reference for slot '{current_selected_id}' already exists.")
                    confirm = input(f"Overwrite empty reference for '{current_selected_id}'? (y/n): ").strip().lower()
                    if confirm != "y":
                        status_banner = f"Capture cancelled for {current_selected_id}."
                        banner_timer = time.time() + 2.5
                        continue

                # Extract and save ROI
                roi, mask, _ = extract_slot_roi(frame, target_slot["points"])
                if roi is not None:
                    ok, msg = save_reference_image(current_selected_id, roi, ref_dir, overwrite=True)
                    if ok:
                        status_banner = f"SUCCESS: Captured empty reference for '{current_selected_id}'!"
                        logger.info(status_banner)
                        temporal_filter.reset(current_selected_id)
                    else:
                        status_banner = f"ERROR: {msg}"
                        logger.error(status_banner)
                    banner_timer = time.time() + 3.0

    finally:
        cam.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    run_occupancy_detector()

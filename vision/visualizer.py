"""
visualizer.py - Step 6: Live Occupancy Visualizer for PARKIT.

Displays live parking occupancy results directly over the camera feed:
  - Colored parking-slot polygon outlines:
      GREEN: EMPTY
      RED: OCCUPIED
      YELLOW: UNCERTAIN
  - Slot IDs, occupancy state, and detection change scores.
  - Heuristic confidence & reliability indicator (clearly distinguished from probabilities).
  - Live Parking Statistics dashboard panel (Total, Empty, Occupied, Uncertain, % Available).
  - Clean, responsive UI with non-intrusive text badges and HUD telemetry.
"""

import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import cv2
import numpy as np

# Import camera, calibration, and occupancy detection modules
try:
    from camera import Camera
    from parking_slots import DEFAULT_SLOTS_PATH, load_parking_slots
    from backend_client import BackendClient
    from aruco_calibrator import ArucoPerspectiveCorrector
    from occupancy_detector import (
        DEFAULT_OCCUPANCY_CONFIG_PATH,
        TemporalSlotFilter,
        compute_slot_occupancy,
        extract_slot_roi,
        get_reference_dir,
        has_reference,
        load_occupancy_config,
        load_reference_image,
        save_reference_image,
    )
except ImportError:
    from vision.camera import Camera
    from vision.parking_slots import DEFAULT_SLOTS_PATH, load_parking_slots
    from vision.backend_client import BackendClient
    from vision.aruco_calibrator import ArucoPerspectiveCorrector
    from vision.occupancy_detector import (
        DEFAULT_OCCUPANCY_CONFIG_PATH,
        TemporalSlotFilter,
        compute_slot_occupancy,
        extract_slot_roi,
        get_reference_dir,
        has_reference,
        load_occupancy_config,
        load_reference_image,
        save_reference_image,
    )

logger = logging.getLogger("parkit.visualizer")

# Standard Color Scheme (BGR)
STATE_COLORS: Dict[str, Tuple[int, int, int]] = {
    "EMPTY": (0, 220, 0),        # Vivid Green
    "OCCUPIED": (0, 0, 230),     # Clear Red
    "UNCERTAIN": (0, 220, 255),   # Bright Yellow
}

BORDER_COLORS: Dict[str, Tuple[int, int, int]] = {
    "EMPTY": (0, 255, 0),
    "OCCUPIED": (0, 0, 255),
    "UNCERTAIN": (0, 255, 255),
}


# ---------------------------------------------------------------------------
# Statistics and Heuristic Confidence Calculations
# ---------------------------------------------------------------------------

def compute_parking_statistics(
    slots: List[Dict[str, Any]],
    slot_results: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Calculate live parking availability statistics.

    Returns:
        dict containing total, empty, occupied, uncertain counts,
        and available_percentage.
    """
    total = len(slots)
    counts = {"EMPTY": 0, "OCCUPIED": 0, "UNCERTAIN": 0}

    for slot in slots:
        sid = slot.get("id", "")
        res = slot_results.get(sid, {})
        state = res.get("state", "UNCERTAIN")
        if state in counts:
            counts[state] += 1
        else:
            counts["UNCERTAIN"] += 1

    empty_count = counts["EMPTY"]
    occupied_count = counts["OCCUPIED"]
    uncertain_count = counts["UNCERTAIN"]

    if total > 0:
        available_percentage = (empty_count / float(total)) * 100.0
    else:
        available_percentage = 0.0

    return {
        "total": total,
        "empty": empty_count,
        "occupied": occupied_count,
        "uncertain": uncertain_count,
        "available_percentage": round(available_percentage, 1),
    }


def compute_heuristic_confidence(
    state: str,
    change_score: float,
    empty_threshold: float = 0.10,
    occupied_threshold: float = 0.25,
) -> Tuple[float, str]:
    """
    Compute heuristic confidence and reliability indicator.

    IMPORTANT:
    This is a heuristic proximity score representing margin from detection
    boundaries, NOT a statistically calibrated probability.

    Returns:
        Tuple[float, str]: (confidence_fraction, reliability_tier)
          e.g. (0.92, "HIGH")
    """
    if state == "EMPTY":
        # Further below empty_threshold -> higher confidence
        if empty_threshold > 0:
            margin = (empty_threshold - change_score) / empty_threshold
            conf = 0.50 + 0.48 * max(0.0, min(1.0, margin))
        else:
            conf = 0.75
        tier = "HIGH" if conf >= 0.85 else ("MED" if conf >= 0.65 else "LOW")
        return round(conf, 2), tier

    elif state == "OCCUPIED":
        # Further above occupied_threshold -> higher confidence
        diff_above = change_score - occupied_threshold
        scale = max(0.1, 1.0 - occupied_threshold)
        conf = 0.60 + 0.38 * max(0.0, min(1.0, diff_above / scale))
        tier = "HIGH" if conf >= 0.85 else ("MED" if conf >= 0.70 else "LOW")
        return round(conf, 2), tier

    else:  # UNCERTAIN
        # In transition zone or unconfirmed -> lower confidence
        conf = 0.40
        tier = "LOW"
        return conf, tier


# ---------------------------------------------------------------------------
# Visualizer Rendering Functions
# ---------------------------------------------------------------------------

def draw_pill_badge(
    img: np.ndarray,
    text: str,
    pos: Tuple[int, int],
    bg_color: Tuple[int, int, int] = (25, 25, 25),
    text_color: Tuple[int, int, int] = (255, 255, 255),
    font_scale: float = 0.45,
    thickness: int = 1,
    padding: int = 4,
) -> None:
    """Draw a text badge with rounded-look semi-transparent dark background."""
    x, y = pos
    (tw, th), baseline = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, font_scale, thickness)
    rect_tl = (x - padding, y - th - padding)
    rect_br = (x + tw + padding, y + baseline + padding)

    # Ensure bounds inside image
    ih, iw = img.shape[:2]
    rect_tl = (max(0, rect_tl[0]), max(0, rect_tl[1]))
    rect_br = (min(iw, rect_br[0]), min(ih, rect_br[1]))

    # Draw dark background box
    cv2.rectangle(img, rect_tl, rect_br, bg_color, -1)
    cv2.rectangle(img, rect_tl, rect_br, (80, 80, 80), 1)
    cv2.putText(img, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, font_scale, text_color, thickness, cv2.LINE_AA)


def render_statistics_panel(
    frame: np.ndarray,
    stats: Dict[str, Any],
    top_left: Tuple[int, int] = (20, 20),
    width: int = 340,
) -> None:
    """
    Renders the live parking statistics dashboard card in a clean corner panel.
    """
    h_frame, w_frame = frame.shape[:2]
    x, y = top_left
    panel_h = 160

    # Ensure panel fits within frame
    if x + width > w_frame:
        x = w_frame - width - 10
    if y + panel_h > h_frame:
        y = h_frame - panel_h - 10

    # Draw semi-transparent card background
    card_overlay = frame.copy()
    cv2.rectangle(card_overlay, (x, y), (x + width, y + panel_h), (20, 20, 20), -1)
    cv2.rectangle(card_overlay, (x, y), (x + width, y + panel_h), (60, 60, 60), 1)
    cv2.addWeighted(card_overlay, 0.82, frame, 0.18, 0, frame)

    # Header title
    cv2.putText(frame, "PARKIT LIVE MONITOR", (x + 15, y + 25), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (0, 230, 255), 2, cv2.LINE_AA)

    # Availability headline
    pct = stats["available_percentage"]
    pct_text = f"Availability: {pct:.1f}%"
    pct_color = (0, 230, 0) if pct >= 50.0 else ((0, 215, 255) if pct > 0 else (0, 0, 230))
    cv2.putText(frame, pct_text, (x + 15, y + 55), cv2.FONT_HERSHEY_SIMPLEX, 0.65, pct_color, 2, cv2.LINE_AA)

    # Availability Progress Bar
    bar_x, bar_y, bar_w, bar_h = x + 15, y + 68, width - 30, 10
    cv2.rectangle(frame, (bar_x, bar_y), (bar_x + bar_w, bar_y + bar_h), (50, 50, 50), -1)
    fill_w = int(bar_w * (pct / 100.0))
    if fill_w > 0:
        cv2.rectangle(frame, (bar_x, bar_y), (bar_x + fill_w, bar_y + bar_h), pct_color, -1)
    cv2.rectangle(frame, (bar_x, bar_y), (bar_x + bar_w, bar_y + bar_h), (100, 100, 100), 1)

    # Detailed counts line
    tot = stats["total"]
    emp = stats["empty"]
    occ = stats["occupied"]
    unc = stats["uncertain"]

    y_counts = y + 105
    cv2.putText(frame, f"Total: {tot}", (x + 15, y_counts), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (220, 220, 220), 1, cv2.LINE_AA)

    # Badges for Empty, Occupied, Uncertain
    cv2.circle(frame, (x + 105, y_counts - 4), 5, STATE_COLORS["EMPTY"], -1)
    cv2.putText(frame, f"Empty: {emp}", (x + 115, y_counts), cv2.FONT_HERSHEY_SIMPLEX, 0.48, STATE_COLORS["EMPTY"], 1, cv2.LINE_AA)

    cv2.circle(frame, (x + 195, y_counts - 4), 5, STATE_COLORS["OCCUPIED"], -1)
    cv2.putText(frame, f"Occ: {occ}", (x + 205, y_counts), cv2.FONT_HERSHEY_SIMPLEX, 0.48, STATE_COLORS["OCCUPIED"], 1, cv2.LINE_AA)

    cv2.circle(frame, (x + 265, y_counts - 4), 5, STATE_COLORS["UNCERTAIN"], -1)
    cv2.putText(frame, f"Unc: {unc}", (x + 275, y_counts), cv2.FONT_HERSHEY_SIMPLEX, 0.48, STATE_COLORS["UNCERTAIN"], 1, cv2.LINE_AA)

    # Footer note: Heuristic reminder
    cv2.putText(frame, "* Confidence scores are heuristic metrics", (x + 15, y + 142), cv2.FONT_HERSHEY_SIMPLEX, 0.36, (140, 140, 140), 1, cv2.LINE_AA)


def render_slot_overlays(
    frame: np.ndarray,
    slots: List[Dict[str, Any]],
    slot_results: Dict[str, Dict[str, Any]],
    selected_slot_id: Optional[str] = None,
    empty_threshold: float = 0.10,
    occupied_threshold: float = 0.25,
) -> np.ndarray:
    """
    Render colored polygon outlines, semi-transparent bay fills,
    slot IDs, change scores, and heuristic confidence indicators.
    """
    display = frame.copy()
    overlay = display.copy()

    for slot in slots:
        sid = slot.get("id", "")
        pts = np.array(slot.get("points", []), dtype=np.int32)
        if len(pts) != 4:
            continue

        res = slot_results.get(sid, {})
        state = res.get("state", "UNCERTAIN")
        score = res.get("change_score", 0.0)

        # Compute heuristic confidence
        conf_val, conf_tier = compute_heuristic_confidence(
            state, score, empty_threshold, occupied_threshold
        )

        state_color = STATE_COLORS.get(state, (0, 220, 255))
        border_color = BORDER_COLORS.get(state, (0, 255, 255))
        is_selected = (sid == selected_slot_id)

        # 1. Translucent bay fill (leaves toy car and ground clearly visible)
        fill_alpha = 0.25 if is_selected else 0.16
        cv2.fillPoly(overlay, [pts], state_color)

        # 2. Outer polygon outline (thicker if selected)
        thickness = 4 if is_selected else 2
        line_color = (255, 255, 255) if is_selected else border_color
        cv2.polylines(display, [pts], isClosed=True, color=line_color, thickness=thickness, lineType=cv2.LINE_AA)

        # 3. Corner anchor points
        for pt in pts:
            cv2.circle(display, tuple(pt), 4, (255, 255, 255) if is_selected else line_color, -1)

        # 4. Badge Placement: Above or at top vertex of the polygon
        # Finding the topmost point so the label sits gracefully above the parking bay
        top_idx = int(np.argmin(pts[:, 1]))
        anchor_x = int(pts[top_idx, 0])
        anchor_y = int(pts[top_idx, 1])

        # If too close to top of screen, place inside centroid
        if anchor_y < 50:
            anchor_x = int(pts[:, 0].mean())
            anchor_y = int(pts[:, 1].mean())

        # Badges:
        # Line 1: [ID] STATE
        tag_line1 = f"[{sid}] {state}"
        if is_selected:
            tag_line1 += " *"

        # Line 2: Diff: X.X% | Conf: YY% (tier)
        tag_line2 = f"Diff: {score:.1%} | Conf: {conf_val:.0%} ({conf_tier})"

        # Draw badges with dark background boxes
        draw_pill_badge(
            display,
            tag_line1,
            (anchor_x - 35, anchor_y - 20),
            bg_color=(20, 20, 20),
            text_color=state_color,
            font_scale=0.48,
            thickness=1,
        )
        draw_pill_badge(
            display,
            tag_line2,
            (anchor_x - 35, anchor_y - 2),
            bg_color=(25, 25, 25),
            text_color=(230, 230, 230),
            font_scale=0.38,
            thickness=1,
        )

    # Blend translucent fills into main image
    cv2.addWeighted(overlay, 0.20, display, 0.80, 0, display)
    return display


def render_live_monitoring_frame(
    frame: np.ndarray,
    slots: List[Dict[str, Any]],
    slot_results: Dict[str, Dict[str, Any]],
    stats: Dict[str, Any],
    selected_slot_id: Optional[str] = None,
    fps: float = 0.0,
    is_paused: bool = False,
    status_banner: str = "",
    empty_threshold: float = 0.10,
    occupied_threshold: float = 0.25,
    backend_status: Optional[str] = None,
) -> np.ndarray:
    """
    Renders the complete monitoring scene:
      - Slot polygons with color-coded states and confidence
      - Live statistics dashboard card
      - Bottom controls helper bar
      - Pause/FPS status banner
      - Backend connectivity status badge
    """
    h, w = frame.shape[:2]

    # 1. Render slot overlays
    display = render_slot_overlays(
        frame=frame,
        slots=slots,
        slot_results=slot_results,
        selected_slot_id=selected_slot_id,
        empty_threshold=empty_threshold,
        occupied_threshold=occupied_threshold,
    )

    # 2. Render statistics panel (top-right corner)
    render_statistics_panel(
        frame=display,
        stats=stats,
        top_left=(w - 350, 15),
        width=330,
    )

    # 3. Bottom Status / Controls Bar
    bar_h = 35
    bar_overlay = display.copy()
    cv2.rectangle(bar_overlay, (0, h - bar_h), (w, h), (15, 15, 15), -1)
    cv2.addWeighted(bar_overlay, 0.85, display, 0.15, 0, display)

    ctrls_msg = "[TAB/1-9] Select Slot | [E] Capture Ref | [P] Pause | [Q] Exit"
    cv2.putText(display, ctrls_msg, (15, h - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 230, 255), 1, cv2.LINE_AA)

    if backend_status:
        b_color = (0, 220, 0) if "ONLINE" in backend_status else (0, 165, 255)
        cv2.putText(display, f"[{backend_status}]", (w - 360, h - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.42, b_color, 1, cv2.LINE_AA)

    fps_msg = f"FPS: {fps:.1f}"
    if is_paused:
        fps_msg += "  [PAUSED]"
    cv2.putText(display, fps_msg, (w - 140, h - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 0), 1, cv2.LINE_AA)

    # 4. Optional notification banner (top-center)
    if status_banner:
        banner_w = len(status_banner) * 9 + 30
        bx = (w - banner_w) // 2
        cv2.rectangle(display, (bx, 15), (bx + banner_w, 48), (25, 25, 25), -1)
        cv2.rectangle(display, (bx, 15), (bx + banner_w, 48), (0, 255, 255), 1)
        cv2.putText(display, status_banner, (bx + 15, 38), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1, cv2.LINE_AA)

    return display


# ---------------------------------------------------------------------------
# Live Visualizer Main Controller (Step 6)
# ---------------------------------------------------------------------------

def run_live_visualizer(
    camera: Optional[Camera] = None,
    slots_file: Optional[Union[str, Path]] = None,
    config_file: Optional[Union[str, Path]] = None,
    backend_client: Optional[Any] = None,
    enable_backend: bool = True,
    aruco_corrector: Optional[Any] = None,
) -> None:
    """
    Main entry point for Step 6 Live Occupancy Visualizer.
    Streams camera feed, runs Step 5 detection, and renders live HUD overlays.
    Integrates with Step 7 FastAPI backend client.
    """
    slots_path = Path(slots_file) if slots_file else DEFAULT_SLOTS_PATH
    slots = load_parking_slots(slots_path)

    if not slots:
        print("\n[ERROR] No parking slots found in 'parking_slots.json'.")
        print("Please run calibration first (python vision/main.py -> Option 2).\n")
        return

    # Load configuration & references directory
    config = load_occupancy_config(config_file)
    empty_thresh = float(config.get("empty_threshold", 0.10))
    occ_thresh = float(config.get("occupied_threshold", 0.25))
    ref_dir = get_reference_dir(config.get("references_dir"))
    ref_dir.mkdir(parents=True, exist_ok=True)

    # Initialize Temporal Smoothing Filter
    window_size = int(config.get("temporal_window_size", 10))
    stability_ratio = float(config.get("temporal_stability_ratio", 0.70))
    temporal_filter = TemporalSlotFilter(window_size=window_size, stability_ratio=stability_ratio)

    # Initialize Step 7 FastAPI Backend Client
    client = backend_client
    owns_client = False
    if client is None and enable_backend and BackendClient is not None:
        client = BackendClient(config_path=config_file)
        client.start()
        owns_client = True

    # Initialize ArUco perspective corrector (Camera -> ArUco -> Warp -> Occupancy)
    corrector = aruco_corrector if aruco_corrector is not None else ArucoPerspectiveCorrector()
    aruco_was_ready = corrector.has_homography

    # Initialize camera (reuses working DroidCam connection)
    cam = camera if camera is not None else Camera()
    if not cam.is_opened() and not cam.open():
        print("\n[CRITICAL] Failed to open camera stream for Live Visualizer.")
        return

    window_name = "PARKIT - Live Occupancy Visualizer (Step 6)"
    cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)

    slot_ids = [s["id"] for s in slots]
    selected_idx = 0
    is_paused = False
    status_banner = ""
    banner_timer = 0.0

    # FPS tracking variables
    prev_time = time.perf_counter()
    fps_display = 0.0
    alpha = 0.9

    last_results: Dict[str, Dict[str, Any]] = {}

    print("=" * 65)
    print("  PARKIT Step 6: Live Occupancy Visualizer Running")
    print(f"  Slots Loaded: {len(slots)} ({', '.join(slot_ids)})")
    print("  Visualizer Controls:")
    print("    [TAB] / [1-9] : Select a parking bay")
    print("    [E]           : Capture empty reference for selected bay")
    print("    [P]           : Pause / Resume live feed")
    print("    [Q] / [ESC]   : Exit")
    print("=" * 65)

    try:
        while True:
            ret, frame = cam.read()
            if not ret or frame is None:
                status_banner = "Camera disconnected or frame dropped..."
                banner_timer = time.time() + 2.0
                time.sleep(0.05)
                continue

            # Apply ArUco perspective correction before occupancy detection
            frame, aruco_info = corrector.process_frame(frame)
            if aruco_info.get("enabled"):
                if aruco_info.get("homography_ready") and not aruco_was_ready:
                    aruco_was_ready = True
                    status_banner = "ArUco perspective locked!"
                    banner_timer = time.time() + 2.5
                elif not aruco_info.get("homography_ready") and not status_banner:
                    found_cnt = len(aruco_info.get("detected_ids", []))
                    status_banner = f"ArUco: waiting for 4 markers ({found_cnt}/4)"
                    banner_timer = time.time() + 1.0

            # Calculate FPS
            now = time.perf_counter()
            delta = now - prev_time
            prev_time = now
            if delta > 0:
                inst_fps = 1.0 / delta
                fps_display = (alpha * fps_display) + ((1.0 - alpha) * inst_fps) if fps_display > 0 else inst_fps

            selected_id = slot_ids[selected_idx] if slot_ids else None

            # Clear expired status banner
            if status_banner and time.time() > banner_timer:
                status_banner = ""

            # Recompute detection results if not paused
            if not is_paused:
                current_results: Dict[str, Dict[str, Any]] = {}

                for slot in slots:
                    sid = slot["id"]
                    pts = slot["points"]

                    if not has_reference(sid, ref_dir):
                        current_results[sid] = {
                            "state": "UNCERTAIN",
                            "change_score": 0.0,
                            "reason": "Missing reference image",
                        }
                        temporal_filter.update(sid, "UNCERTAIN", 0.0)
                        continue

                    roi, mask, _ = extract_slot_roi(frame, pts)
                    if roi is None or mask is None:
                        current_results[sid] = {
                            "state": "UNCERTAIN",
                            "change_score": 0.0,
                            "reason": "Out of frame bounds",
                        }
                        temporal_filter.update(sid, "UNCERTAIN", 0.0)
                        continue

                    ref_roi = load_reference_image(sid, ref_dir)
                    if ref_roi is None:
                        current_results[sid] = {
                            "state": "UNCERTAIN",
                            "change_score": 0.0,
                            "reason": "Corrupted reference image",
                        }
                        temporal_filter.update(sid, "UNCERTAIN", 0.0)
                        continue

                    # Step 5 detection computation
                    raw_res = compute_slot_occupancy(roi, ref_roi, mask, config)

                    # Temporal smoothing
                    stable_state, smoothed_score = temporal_filter.update(
                        sid, raw_res["state"], raw_res["change_score"]
                    )
                    if stable_state == "UNCERTAIN":
                        stable_state = "EMPTY"

                    current_results[sid] = {
                        "state": stable_state,
                        "change_score": smoothed_score,
                        "raw_score": raw_res["change_score"],
                    }

                last_results = current_results

                # Step 7: Transmit occupancy state to FastAPI backend (non-blocking)
                if client is not None:
                    client.update_occupancy(last_results)

            # Compute statistics
            stats = compute_parking_statistics(slots, last_results)

            # Determine backend status label for HUD
            b_status = None
            if client is not None:
                b_status = "Backend: ONLINE" if client.is_connected else "Backend: OFFLINE"

            # Render complete visualizer frame
            vis_frame = render_live_monitoring_frame(
                frame=frame,
                slots=slots,
                slot_results=last_results,
                stats=stats,
                selected_slot_id=selected_id,
                fps=fps_display,
                is_paused=is_paused,
                status_banner=status_banner,
                empty_threshold=empty_thresh,
                occupied_threshold=occ_thresh,
                backend_status=b_status,
            )

            cv2.imshow(window_name, vis_frame)
            key = cv2.waitKey(1) & 0xFF

            if key in (ord("q"), ord("Q"), 27):  # Q or ESC
                print("\n[INFO] Exiting visualizer...")
                break

            elif key in (ord("p"), ord("P")):  # P: Pause
                is_paused = not is_paused
                status_banner = "Visualizer PAUSED" if is_paused else "Visualizer RESUMED"
                banner_timer = time.time() + 2.0

            elif key == 9:  # TAB: Cycle selection
                if slot_ids:
                    selected_idx = (selected_idx + 1) % len(slot_ids)
                    status_banner = f"Selected: {slot_ids[selected_idx]}"
                    banner_timer = time.time() + 2.0

            elif ord("1") <= key <= ord("9"):  # Direct number keys
                target = key - ord("1")
                if target < len(slot_ids):
                    selected_idx = target
                    status_banner = f"Selected: {slot_ids[selected_idx]}"
                    banner_timer = time.time() + 2.0

            elif key in (ord("e"), ord("E")):  # E: Capture Reference
                if not selected_id:
                    continue
                target_slot = next((s for s in slots if s["id"] == selected_id), None)
                if not target_slot:
                    continue

                if has_reference(selected_id, ref_dir):
                    print(f"\n[CONFIRMATION] Overwrite empty reference for '{selected_id}'? (y/n): ")
                    confirm = input().strip().lower()
                    if confirm != "y":
                        status_banner = f"Cancelled reference capture for {selected_id}"
                        banner_timer = time.time() + 2.0
                        continue

                roi, mask, _ = extract_slot_roi(frame, target_slot["points"])
                if roi is not None:
                    ok, msg = save_reference_image(selected_id, roi, ref_dir, overwrite=True)
                    if ok:
                        status_banner = f"Saved empty reference for {selected_id}!"
                        temporal_filter.reset(selected_id)
                    else:
                        status_banner = f"Error: {msg}"
                    banner_timer = time.time() + 3.0

    finally:
        if owns_client and client is not None:
            client.stop()
        cam.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    run_live_visualizer()

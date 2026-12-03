"""
main.py - Entry point for parkit Computer Vision Preview (Step 1).

Opens the configured camera, displays the live video feed with an FPS overlay,
and cleanly releases resources when the user presses 'Q'.
"""

import sys
import time
from pathlib import Path

import cv2

# Import camera helpers from camera module (supports running from root or vision directory)
try:
    from camera import Camera, load_config
    from calibration import run_calibration_menu
except ImportError:
    from vision.camera import Camera, load_config
    from vision.calibration import run_calibration_menu


def run_preview() -> int:
    """
    Run the camera preview loop.

    Returns:
        int: Exit status code (0 for success, non-zero for error).
    """
    config = load_config()
    window_title = config.get("window_title", "parkit - Camera Preview")

    camera = Camera()
    if not camera.open():
        print(
            "\n[CRITICAL] Unable to open camera. Please verify your configuration in 'config.json' "
            "and check that no other application is using the camera.\n"
        )
        return 1

    print("=" * 60)
    print("  parkit - Live Camera Preview Active")
    print(f"  Window Title : {window_title}")
    print("  Controls     : Press 'Q' or 'ESC' to exit")
    print("=" * 60)

    # Variables for FPS calculation
    prev_time = time.perf_counter()
    fps_display = 0.0
    alpha = 0.9  # Smoothing factor for FPS moving average

    try:
        cv2.namedWindow(window_title, cv2.WINDOW_NORMAL)

        while True:
            success, frame = camera.read()
            if not success or frame is None:
                print("[WARNING] Frame dropped or camera disconnected.")
                # Give a short pause before retrying
                time.sleep(0.05)
                continue

            # Calculate FPS
            curr_time = time.perf_counter()
            delta = curr_time - prev_time
            prev_time = curr_time

            if delta > 0:
                instantaneous_fps = 1.0 / delta
                fps_display = (alpha * fps_display) + ((1.0 - alpha) * instantaneous_fps) if fps_display > 0 else instantaneous_fps

            # Draw HUD Overlay: FPS badge & instructions
            fps_text = f"FPS: {fps_display:.1f}"
            hint_text = "Press 'Q' to quit"

            # Draw semi-transparent header bar or text directly
            cv2.putText(
                frame,
                fps_text,
                (20, 35),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (0, 255, 0),
                2,
                cv2.LINE_AA,
            )
            cv2.putText(
                frame,
                hint_text,
                (20, 65),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (200, 200, 200),
                1,
                cv2.LINE_AA,
            )

            # Display frame in OpenCV window
            cv2.imshow(window_title, frame)

            # Check key press ('q', 'Q', or Esc to quit)
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), ord("Q"), 27):
                print("\n[INFO] Exit key pressed. Closing preview...")
                break

    except KeyboardInterrupt:
        print("\n[INFO] Interrupted by user (Ctrl+C). Closing preview...")
    finally:
        # Proper resource cleanup
        camera.release()
        cv2.destroyAllWindows()
        print("[INFO] Cleanup complete. parkit preview stopped cleanly.")

    return 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] in ("--preview", "-p"):
        sys.exit(run_preview())
    elif len(sys.argv) > 1 and sys.argv[1] in ("--detect", "-d", "--visualizer", "-v", "--occupancy"):
        try:
            from visualizer import run_live_visualizer
        except ImportError:
            from vision.visualizer import run_live_visualizer
        run_live_visualizer()
    elif len(sys.argv) > 1 and sys.argv[1] in ("--server", "-s", "--backend"):
        import uvicorn
        root = Path(__file__).resolve().parent.parent
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))
        print("\nStarting PARKLINK FastAPI Backend Server on http://127.0.0.1:8000 ...")
        uvicorn.run("backend.server:app", host="127.0.0.1", port=8000, reload=False)
    else:
        # Launch PARKLINK Calibration & Occupancy Management menu
        run_calibration_menu()

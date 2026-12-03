# parkit — Vision Module (Step 1: Setup & Camera Preview)

This directory contains the computer vision foundation for **parkit**, a smart parking management system.

In Step 1, this module initializes camera capture, displays a live preview with a real-time FPS overlay, and provides clean shutdown controls.

---

## Directory Structure

```text
vision/
├── main.py            # Entry point: runs live video feed & FPS overlay
├── camera.py          # Camera initialization, frame reading, and cleanup
├── config.json        # Centralized configuration (source, resolution, stream URL)
├── requirements.txt   # Required Python dependencies (OpenCV, NumPy)
└── README.md          # Setup and execution guide
```

---

## 1. Prerequisites

- **Python 3.10+** (Python 3.12+ recommended)
- A connected USB/built-in webcam **or** a smartphone running a video streaming app (e.g., *IP Webcam* on Android or *EpocCam* / *DroidCam* on iOS/Android).

---

## 2. Installation & Environment Setup

Open PowerShell or Command Prompt in the `parkit` root directory:

```powershell
# 1. Navigate to the project root
cd D:\parkit

# 2. (Optional but recommended) Create and activate a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. Install required dependencies
pip install -r vision/requirements.txt
```

---

## 3. Configuration (`config.json`)

All camera settings are centralized in `vision/config.json`:

```json
{
  "camera_source": 0,
  "stream_url": null,
  "frame_width": 1280,
  "frame_height": 720,
  "window_title": "parkit - Camera Preview"
}
```

### Options:
- **`camera_source`**: Local camera index:
  - `0`: Integrated laptop webcam.
  - `1`: Many modern laptops (e.g. ASUS / Dell / Lenovo) have an IR camera for Windows Hello at index `1`.
  - `2` (or higher): DroidCam virtual webcam (when DroidCam Windows client is connected and started).
- **`stream_url`**: Smartphone network stream URL (takes priority over `camera_source` when provided):
  - **DroidCam (Wi-Fi)**: `"http://<phone_ip>:4747/video"` or `"http://<phone_ip>:4747/mjpegfeed"`
  - **DroidCam (USB)**: `"http://127.0.0.1:4747/video"` (requires ADB port forwarding: `adb forward tcp:4747 tcp:4747`)
  - **IP Webcam App**: `"http://<phone_ip>:8080/video"`
- **`frame_width`** / **`frame_height`**: Requested capture resolution in pixels.
- **`window_title`**: OpenCV display window title.

---

## 4. Connecting DroidCam (2 Methods)

### Method A: Direct Stream URL (Recommended — Fastest & Most Reliable)
1. Open the DroidCam app on your smartphone.
2. Note the **WiFi IP** and **Port** displayed on the phone screen (e.g., `192.168.1.45` and `4747`).
3. In [`vision/config.json`](file:///D:/parkit/vision/config.json), update `stream_url`:
   ```json
   {
     "camera_source": 0,
     "stream_url": "http://192.168.1.45:4747/video",
     "frame_width": 1280,
     "frame_height": 720,
     "window_title": "parkit - Camera Preview"
   }
   ```
4. Run `python vision/main.py`.

### Method B: DroidCam Windows Client (Virtual Webcam)
1. Open the **DroidCam Client** app on your Windows PC.
2. Enter your Phone IP / select USB, and click **Start**.
3. Run `python vision/camera.py` in your terminal to see which camera index DroidCam was assigned (usually `2` because `0` and `1` are the laptop's built-in webcams).
4. Set `"camera_source": 2` and `"stream_url": null` in [`vision/config.json`](file:///D:/parkit/vision/config.json).
5. Run `python vision/main.py`.

---

## 4. Calibration Management & Running

You can launch the **PARKLINK Calibration Management Menu** using:

```powershell
# From project root
python vision/main.py

# Or directly run the calibration module
python vision/calibration.py
```

### Start Menu Options:
1. **Continue with Existing Calibration**: Displays the live video stream with all configured parking-slot polygons, slot IDs, and corner markers overlaid.
2. **Add New Parking Slots**: Loads existing slots and lets you define additional slots without overwriting existing ones. Automatically assigns the next unique ID (`P1`, `P2`, `P3`, etc.).
3. **Edit Existing Parking Slots**: Select a slot by ID (e.g. `P2`), view its current coordinates highlighted, and redefine its 4 corners while preserving its ID.
4. **Full Recalibration**: Prompts for confirmation to erase existing slots and recalibrate all parking spaces from scratch.
5. **Live Occupancy Detection (EMPTY / OCCUPIED / UNCERTAIN)**: Continuously classifies all parking bays in real-time.
6. **Exit**: Cleanly exits the program.

*(Command line shortcuts: `python vision/main.py --detect` launches occupancy detection directly, and `python vision/main.py --preview` launches raw camera preview).*

### Interactive Calibration Controls (Mouse & Keyboard):
- **Left Mouse Click**: Click 4 corners (points 1 to 4) around each parking slot bay.
- **`U`**: Undo the last clicked point (or undo the last completed slot if no points are currently clicked).
- **`C`**: Cancel/clear current in-progress corner points for the active slot.
- **`S`**: Save calibration (prompts for confirmation `[y/n]` before writing).
- **`Q`** or **`ESC`**: Return to the menu (prompts if there are unsaved changes).

---

## 5. Live Occupancy Detection (Step 5)

Run occupancy detection directly via:

```powershell
# Directly launch detection
python vision/occupancy_detector.py

# Or via main flag
python vision/main.py --detect
```

### Detection States & Colors:
- **`EMPTY` (Green)**: The current slot region matches its saved empty reference image (change score $\le 10\%$).
- **`OCCUPIED` (Red)**: A vehicle or foreign object occupies the parking bay (change score $\ge 25\%$).
- **`UNCERTAIN` (Yellow)**: The change score falls in the transitional zone ($10\% < \text{score} < 25\%$), the image is blurry, illumination is severely distorted, or the empty reference is missing.

### Occupancy Keyboard Controls:
| Key | Action |
| :---: | :--- |
| **`TAB`** or **`1`-`9`** | Select a parking slot to inspect or capture |
| **`E`** | **Capture empty reference** for the currently selected slot (prompts if overwriting) |
| **`T`** | Toggle detailed telemetry overlay (real-time change scores and states) |
| **`P`** | Pause / resume live occupancy analysis |
| **`Q`** / **`ESC`** | Exit detection and cleanly close all windows |

---

## 6. Occupancy Configuration (`occupancy_config.json`)

Thresholds are kept completely separate from calibration data:

```json
{
  "diff_threshold": 25,
  "empty_threshold": 0.10,
  "occupied_threshold": 0.25,
  "blur_threshold": 25.0,
  "temporal_window_size": 10,
  "temporal_stability_ratio": 0.70,
  "ambient_light_compensation": true,
  "references_dir": "references"
}
```

- **`diff_threshold`**: Pixel intensity difference threshold for `cv2.absdiff` (0-255).
- **`empty_threshold`**: Maximum fraction of changed pixels inside the polygon to be classified as `EMPTY`.
- **`occupied_threshold`**: Minimum fraction of changed pixels inside the polygon to be classified as `OCCUPIED`.
- **`blur_threshold`**: Minimum Laplacian variance; frames below this variance are flagged as `UNCERTAIN` (blurry).
- **`temporal_window_size`**: Number of consecutive frames analyzed for temporal smoothing (default 10).
- **`temporal_stability_ratio`**: Required agreement ratio (default 70%) to switch states without flickering.
- **`ambient_light_compensation`**: Compensates for global room lighting changes using boundary perimeter statistics.

---

## 7. JSON Data Management (`parking_slots.json`)

All calibration data is stored in `vision/parking_slots.json`:
- **Validation**: Requires exactly 4 valid, non-negative corner points per slot, positive polygon area, and unique IDs.
- **Safe Writing**: Saves are atomic (writes to `.tmp` first, creates a `.bak` backup copy of the previous state, and renames) to prevent data corruption.

---

## 8. Step 7: FastAPI Backend Integration & Live Visualizer

PARKLINK Step 7 connects the computer vision system with a FastAPI backend server in real-time.

### Running the Complete PARKLINK System

#### Step 1: Start the FastAPI Backend Server
In a terminal, run:
```powershell
# From project root
python vision/main.py --server
# Or directly via uvicorn:
# uvicorn backend.server:app --host 127.0.0.1 --port 8000
```
- API Docs: `http://127.0.0.1:8000/docs`
- Health Probe: `http://127.0.0.1:8000/api/system/health`

#### Step 2: Start the Live Visualizer & Computer Vision Ingestion
In a separate terminal, run:
```powershell
python vision/main.py --visualizer
```
The visualizer will:
1. Connect to your DroidCam / camera feed with near-zero latency.
2. Continuously run Step 5 occupancy classification on all calibrated slots.
3. Automatically connect to the FastAPI backend (`http://127.0.0.1:8000`).
4. Asynchronously transmit structured JSON updates on state changes and periodic heartbeats without blocking the video stream.
5. Display live occupancy telemetry, available percentage, and a `[Backend: ONLINE]` status badge directly on the OpenCV HUD.

### Structured JSON Payload

The computer vision module automatically validates and transmits:
```json
{
  "parking_lot_id": "LOT_001",
  "camera_id": "CAM_01",
  "timestamp": "2026-11-06T17:29:52.961000+05:30",
  "total_slots": 2,
  "empty_slots": 1,
  "occupied_slots": 1,
  "uncertain_slots": 0,
  "available_percentage": 50.0,
  "slots": [
    {
      "slot_id": "P1",
      "status": "OCCUPIED",
      "change_score": 0.852,
      "confidence": 0.94
    },
    {
      "slot_id": "P2",
      "status": "EMPTY",
      "change_score": 0.021,
      "confidence": 0.98
    }
  ]
}
```

### Backend Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/system/health` | Health status and active parking lot count |
| `POST` | `/api/detections` | Ingest real-time detection payload with schema validation |
| `GET` | `/api/locations/{location_id}/status` | Latest live occupancy status for web/mobile dashboards |
| `GET` | `/api/locations/{location_id}/history` | Historical occupancy logs for analytics |
| `GET` | `/api/slots/{slot_id}` | Detailed occupancy status of a specific parking slot |

### Running the Automated Test Suite

Run the complete 40-test suite covering calibration, threaded camera capture, occupancy detection, live visualization, and end-to-end FastAPI integration:

```powershell
python -m unittest discover -s vision/tests -v
```

---

## 9. Troubleshooting & Error Solutions

| Issue | Cause | Solution |
| :--- | :--- | :--- |
| **`Failed to open camera source '0'`** | Another app is using the webcam, or index is incorrect. | Close apps like Zoom, Teams, or Windows Camera app. In `config.json`, try changing `"camera_source": 1`. |
| **Windows Permission Denied** | Windows privacy settings blocking camera. | Go to **Windows Settings > Privacy & security > Camera**, and toggle **"Let desktop apps access your camera"** to **On**. |
| **Smartphone stream fails to connect** | Phone and PC are on different networks, or URL is wrong. | Ensure phone and PC are connected to the same Wi-Fi network. Check phone IP address and test the URL in a browser first. |
| **Low FPS / laggy feed** | High resolution requested on high latency network. | Lower `"frame_width"` and `"frame_height"` to `640` and `480` in `config.json`. |

# PARKLINK — Smart Miniature Parking Management System

**PARKLINK** is an intelligent, camera-driven smart parking platform designed for real-time bay occupancy detection, live telemetry streaming, and automated contactless payments. Using high-resolution computer vision (OpenCV) coupled with an asynchronous FastAPI backend, SQLite database persistence, and native WebSocket feeds, PARKLINK delivers live bay occupancy status directly to responsive web dashboards and facilitates test-mode Stripe Checkout passes.

---

## 1. Project Overview

PARKLINK bridges physical camera hardware with modern cloud and web interfaces:
- **Vision Layer**: Captures live video (e.g. via USB DroidCam / IP camera), evaluates calibrated polygon bays (`P1`, `P2`), and classifies occupancy into `EMPTY`, `OCCUPIED`, or `UNCERTAIN` states.
- **Availability Engine**: Converts raw computer vision detections into aggregate metrics (available slots, occupied slots, occupancy rate) while tracking stream freshness and reliability (`LIVE` vs. `UNKNOWN`).
- **Real-Time Streaming**: Native WebSockets broadcast occupancy changes and heartbeats to connected clients without frame spam.
- **Database & History**: Stores parking facilities, calibrated slot polygons, chronological occupancy logs, camera sensor health, and payment transactions.
- **Stripe Payments (TEST MODE ONLY)**: Securely handles pre-paid parking pass checkouts with HMAC webhook verification and database-backed idempotency.
- **Zero External Map Dependencies**: Completely independent of Google Maps API and external map services.

---

## 2. Technology Stack

- **Backend**: Python 3.10+ (Python 3.12+ recommended), FastAPI, Uvicorn (ASGI)
- **Computer Vision**: OpenCV (cv2), NumPy, JSON Polygon Calibration
- **Database**: SQLite 3, SQLAlchemy ORM (parameter-bound, zero raw SQL injection vectors)
- **Real-Time**: Native WebSocket protocol (`/ws/parking/{lot_id}`)
- **Payments**: Official Stripe Python SDK (`stripe`), Stripe Checkout, Stripe Webhooks (HMAC SHA-256)
- **Frontend**: HTML5, Vanilla JavaScript (ES6+ async/await), CSS3 Grid & Flexbox, SVG bay grid
- **Testing**: Python standard library `unittest`, FastAPI `TestClient`

---

## 3. Architecture Overview

```
                        +----------------------------------+
                        | Smartphone / Webcam / DroidCam   |
                        +-----------------+----------------+
                                          | USB / RTSP Stream
                                          v
+---------------------------------------------------------------------------------+
| PARKLINK Vision Layer                                                          |
|  - Camera Capture Thread (vision/camera.py)                                    |
|  - Slot Calibration & Reference Management (vision/calibration.py)              |
|  - Occupancy Evaluator & Difference Classifier (vision/occupancy.py)            |
+---------------------------------+-----------------------------------------------+
                                  | Ingest / Internal Call
                                  v
+---------------------------------------------------------------------------------+
| FastAPI Core & Application Services                                            |
|  - VisionService: Worker lifecycle, camera connection, detection aggregation   |
|  - AvailabilityService: Live counts, percentage math, freshness watchdog        |
|  - HistoryService: Periodic & change-driven SQLite time-series snapshots        |
|  - WebSocketManager: Instant snapshot delivery & state-change broadcasts        |
|  - PaymentService: Test-mode Stripe Checkout, webhook verification, idempotency |
+------------------+------------------------------+-------------------------------+
                   |                              |
                   v                              v
      +------------------------+      +-------------------------+
      | SQLite DB (parklink.db)|      | Stripe Gateway (TEST)   |
      | - parking_lots         |      | - Checkout Sessions     |
      | - parking_slots        |      | - Webhooks (HMAC-SHA256)|
      | - availability_history |      +-------------------------+
      | - camera_devices       |
      | - payments             |
      | - processed_webhooks   |
      +------------------------+
                   |
                   v
+---------------------------------------------------------------------------------+
| Live Web Dashboard (frontend/index.html, app.js, styles.css)                   |
|  - WebSocket Client (/ws/parking/LOT_001)                                      |
|  - Dynamic SVG / CSS Parking Bay Visualizer (P1, P2)                           |
|  - Live KPIs (Available, Occupied, Occupancy %, Stream Health)                 |
|  - Stripe Test Pass Checkout Modal & Verified Return Status Banners            |
|  - Real-Time Activity Event Stream                                             |
+---------------------------------------------------------------------------------+
```

---

## 4. Directory Structure

```text
D:\parkit/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   └── v1/
│   │   │       ├── api.py                  # API router aggregator
│   │   │       └── endpoints/
│   │   │           ├── availability.py     # Availability metrics endpoints
│   │   │           ├── database.py         # DB health & historical logs
│   │   │           ├── health.py           # Health check endpoint
│   │   │           ├── parking.py          # Lot & slot management
│   │   │           ├── payments.py         # Stripe checkout & webhooks
│   │   │           ├── vision.py           # Camera & vision controls
│   │   │           └── websocket.py        # WebSocket streaming endpoint
│   │   ├── core/
│   │   │   ├── config.py                   # Pydantic Settings & env parser
│   │   │   ├── errors.py                   # Centralized JSON error formatters
│   │   │   └── logging.py                  # Structured application logging
│   │   ├── db/
│   │   │   ├── base.py                     # Base model aggregator
│   │   │   ├── init_db.py                  # DB schema initializer & seeder
│   │   │   ├── models.py                   # SQLAlchemy ORM entities
│   │   │   └── session.py                  # Database engine & session maker
│   │   ├── schemas/                        # Pydantic request/response models
│   │   ├── services/                       # Singleton domain services
│   │   └── main.py                         # FastAPI application factory
│   ├── tests/                              # Backend unit & integration tests
│   ├── .env                                # Local active environment variables
│   ├── .env.example                        # Safe template for environment variables
│   ├── main.py                             # Root backend startup entry point
│   └── requirements.txt                    # Backend dependencies
├── frontend/
│   ├── index.html                          # Dashboard layout & markup
│   ├── styles.css                          # Modern responsive dark-mode styling
│   └── app.js                              # WebSocket client & dashboard controller
├── vision/
│   ├── camera.py                           # OpenCV capture thread
│   ├── calibration.py                      # Polygon calibration management
│   ├── occupancy.py                        # Color/difference occupancy evaluator
│   ├── visualizer.py                       # Debug monitoring frame renderer
│   ├── parking_slots.json                  # Calibrated polygons for P1 & P2
│   ├── config.json                         # Camera configuration (DroidCam URL)
│   └── tests/                              # Computer vision test suite
├── .gitignore                              # Git exclusion rules (keys, DBs, cache)
├── parklink.db                             # SQLite database file
└── README.md                               # This documentation file
```

---

## 5. Installation Instructions

### Prerequisites
- Python 3.10 or higher.
- A USB cable or local Wi-Fi connection if using a smartphone camera (DroidCam).

### Step-by-Step Setup
1. Clone or open the repository root `D:\parkit`.
2. Activate your Python virtual environment:
   ```powershell
   # Windows PowerShell
   .\venv\Scripts\Activate.ps1
   ```
3. Install backend and vision dependencies:
   ```powershell
   pip install -r backend/requirements.txt
   ```

---

## 6. Environment Configuration

Configuration is managed via `backend/.env`. A safe template is provided in `backend/.env.example`.

```env
# PARKLINK Backend Environment Variables
PROJECT_NAME="PARKLINK Smart Parking Backend"
VERSION="0.1.0"
DEBUG=False
ENVIRONMENT="development"

# Server Host & Port
HOST="127.0.0.1"
PORT=8000

# CORS Configuration
BACKEND_CORS_ORIGINS=["*"]

# Database Connection
DATABASE_URL="sqlite:///./parklink.db"

# Parking Slot Data Source
PARKING_SLOTS_FILE="../vision/parking_slots.json"
DEFAULT_LOT_ID="LOT_001"
DEFAULT_LOT_NAME="Main Miniature Parking Facility"
DEFAULT_CAMERA_ID="CAM_01"

# Stripe Test Mode Keys (TEST MODE ONLY - never use live keys)
STRIPE_SECRET_KEY="sk_test_..."
STRIPE_PUBLISHABLE_KEY="pk_test_..."
STRIPE_WEBHOOK_SECRET="whsec_..."
STRIPE_CURRENCY="usd"
STRIPE_SUCCESS_URL="http://127.0.0.1:8000/dashboard?payment_status=success&session_id={CHECKOUT_SESSION_ID}"
STRIPE_CANCEL_URL="http://127.0.0.1:8000/dashboard?payment_status=cancelled"
```

---

## 7. Starting the Application

### Option A: Using the Backend Entry Script
From the project root `D:\parkit`:
```powershell
python backend/main.py
```

### Option B: Using Uvicorn Directly
```powershell
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

Once started:
- **Interactive API Documentation (Swagger)**: `http://127.0.0.1:8000/docs`
- **Alternative ReDoc**: `http://127.0.0.1:8000/redoc`
- **Live Web Dashboard**: `http://127.0.0.1:8000/dashboard`
- **Real-Time WebSocket Feed**: `ws://127.0.0.1:8000/ws/parking/LOT_001`

---

## 8. Camera Setup & Vision Pipeline

PARKLINK is pre-configured to stream from a smartphone camera or webcam via OpenCV.

### DroidCam Setup:
1. Connect smartphone to PC via USB.
2. Enable USB Debugging or open the DroidCam app on your phone.
3. Start the DroidCam Windows client or verify the video device index/RTSP URL in `vision/config.json`.
4. Calibrated parking bays (`P1`, `P2`) are persisted in `vision/parking_slots.json`.

### Starting & Stopping Camera Processing via API:
- **Start Capture & Analysis**: `POST /api/vision/start`
- **Inspect Live Detections**: `GET /api/vision/detections`
- **Check Hardware Status**: `GET /api/camera/status`
- **Stop Worker**: `POST /api/vision/stop`

---

## 9. Stripe TEST MODE & Webhook Instructions

### Test Mode Exclusivity
PARKLINK operates **strictly in Stripe TEST MODE**. Any secret key starting with `sk_live_` is immediately rejected with an HTTP 400 error.

### Local Webhook Forwarding with Stripe CLI:
To forward real Stripe test webhooks to your local PARKLINK instance:
1. Download and install the [Stripe CLI](https://stripe.com/docs/stripe-cli).
2. Authenticate:
   ```powershell
   stripe login
   ```
3. Start forwarding webhooks:
   ```powershell
   stripe listen --forward-to localhost:8000/api/payments/webhook
   ```
4. Copy the webhook signing secret output by the command (e.g. `whsec_...`) and update `STRIPE_WEBHOOK_SECRET` in `backend/.env`.

### Test Card Numbers:
- **Success Test Card**: `4242 4242 4242 4242`
  - Expiry: Any future date (e.g. `12/34`)
  - CVC: Any 3 digits (e.g. `123`)
  - Postal Code: Any 5 digits (e.g. `90210`)
- **Card Declined Test Card**: `4000 0000 0000 0002`

---

## 10. API Endpoints Reference

### Health & Root
- `GET /api/health` — Service health and uptime status.
- `GET /` — Root discovery metadata.

### Parking Facility & Slots
- `GET /api/parking-lots` — List facilities with slot counts.
- `GET /api/parking-lots/{lot_id}` — Detailed facility information with calibrated slots.
- `GET /api/parking-lots/{lot_id}/slots` — List all slots in facility.
- `GET /api/parking-lots/{lot_id}/slots/{slot_id}` — Polygon coordinates for specific slot.

### Live Availability Engine
- `GET /api/parking-lots/{lot_id}/availability` — Live counts, status breakdown, and occupancy percentages.
- `GET /api/parking-lots/{lot_id}/availability/summary` — Minimal summary for signage displays.
- `GET /api/parking-lots/{lot_id}/history` — Historical occupancy snapshots.

### Camera & Computer Vision
- `GET /api/camera/status` — Camera connection, resolution, and hardware health.
- `GET /api/vision/detections` — Latest slot classifications (`EMPTY`, `OCCUPIED`, `UNCERTAIN`).
- `POST /api/vision/start` — Launch background camera capture thread.
- `POST /api/vision/stop` — Gracefully stop camera capture.

### Stripe Test Payments (Step 8)
- `GET /api/payments/config` — Public publishable key and currency.
- `POST /api/payments/create-checkout-session` — Generate Checkout session and initial `PENDING` record.
- `GET /api/payments/{payment_id}` — Retrieve payment details with customer authorization checks.
- `GET /api/payments/session/{session_id}` — Retrieve payment session and auto-sync with Stripe.
- `POST /api/payments/session/{session_id}/cancel` — Cancel a pending payment session.
- `POST /api/payments/webhook` — HMAC-verified Stripe webhook processor.

### WebSockets
- `WS /ws/parking/{lot_id}` — Real-time telemetry feed with immediate snapshot delivery.

---

## 11. Regression Testing

Run all automated test suites across the backend and computer vision modules:

```powershell
# Backend suite (87 tests)
python -m unittest discover -s backend/tests -v

# Vision pipeline suite (40 tests)
python -m unittest discover -s vision/tests -v
```

**Total Verified**: **127 passing tests**, 0 failures.

---

## 12. Troubleshooting Common Issues

1. **Dashboard displays "CONNECTING / OFFLINE"**:
   - Ensure the backend is running on `http://127.0.0.1:8000`.
   - Check if camera capture has been initialized (`POST /api/vision/start`).
2. **Camera connection fails**:
   - Check `vision/config.json` to ensure the RTSP stream URL or video device index is accessible.
   - For USB DroidCam, ensure the phone is connected and the DroidCam app is running.
3. **Stripe Checkout creation error**:
   - Verify `STRIPE_SECRET_KEY` in `backend/.env` starts with `sk_test_`.
   - Confirm your internet connection can reach `api.stripe.com`.
4. **Webhook delivery errors**:
   - Check that `STRIPE_WEBHOOK_SECRET` matches the secret printed by `stripe listen`.
   - Ensure the Stripe CLI is running and forwarding to `localhost:8000/api/payments/webhook`.

---

## 13. Hackathon Demonstration Checklist

- [x] Backend starts cleanly on port 8000 with zero warnings.
- [x] Database schemas initialize idempotently (`parklink.db`).
- [x] Live dashboard renders at `http://127.0.0.1:8000/dashboard`.
- [x] Real-time WebSocket connects immediately with status badge `LIVE`.
- [x] Slot visualizer displays slots `P1` and `P2` matching live physical states.
- [x] Stripe Test Payment pass checkout redirects to Stripe Checkout.
- [x] Test card `4242 4242 4242 4242` completes payment and returns to dashboard with green verified receipt banner.
- [x] Webhook processing updates transaction to `COMPLETED` idempotently without duplicates.
- [x] Zero Google Maps dependencies or external map API keys required.
- [x] All 127 automated regression tests pass.

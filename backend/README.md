# PARKLINK — Backend Service (Steps 1 to 9 - Hackathon Demo Ready)

This directory contains the modular **FastAPI** backend service for the **PARKLINK** smart parking management system, including real-time WebSocket communication and live web dashboard.

> **Note on Step 7 (Google Maps Removal)**:
> In accordance with project architecture requirements, all Google Maps API dependencies, Google Cloud credentials, and third-party map keys have been completely removed. The system is 100% self-contained and operates without external map services or billing configuration. Location and discovery functionality are managed independently by the frontend team.

---

## Tech Stack

- **Python 3.10+** (Python 3.12+ recommended)
- **FastAPI**: High-performance, modern Python web framework.
- **Uvicorn**: Lightning-fast ASGI web server.
- **Pydantic & Pydantic-Settings**: Data validation and settings management from `.env`.
- **SQLAlchemy & SQLite**: Database ORM and persistent storage foundation (models to be added in Step 2).

---

## Directory Structure

```text
backend/
├── app/
│   ├── __init__.py
│   ├── main.py                     # FastAPI application factory, CORS, exception handlers
│   ├── api/
│   │   ├── __init__.py
│   │   └── v1/
│   │       ├── __init__.py
│   │       ├── api.py              # v1 API Router aggregator
│   │       └── endpoints/
│   │           ├── __init__.py
│   │           └── health.py       # Health check endpoint (/api/health)
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py               # Pydantic BaseSettings loading from .env
│   │   ├── logging.py              # Centralized structured logging setup
│   │   └── errors.py               # Centralized exception handlers (404, 422, 500)
│   └── db/
│       └── __init__.py             # Database session/model placeholder for Step 2
├── tests/
│   ├── __init__.py
│   └── test_backend_foundation.py  # Unit tests for backend foundation
├── .env                            # Active environment configuration
├── .env.example                    # Environment variable template
├── requirements.txt                # Backend dependencies
├── README.md                       # Setup and execution guide
└── main.py                         # Root entry point to start the server
```

---

## 1. Installation

From the project root (`D:\parkit`), ensure your virtual environment is active and install the backend requirements:

```powershell
pip install -r backend/requirements.txt
```

---

## 2. Environment Configuration (`.env`)

Configuration is managed through `backend/.env`. A template is provided in `backend/.env.example`:

```env
# PARKLINK Backend Environment Variables
PROJECT_NAME="PARKLINK Smart Parking Backend"
VERSION="0.1.0"
DEBUG=True
ENVIRONMENT="development"

# Server Host & Port
HOST="127.0.0.1"
PORT=8000

# CORS Origins (JSON list or comma-separated strings)
BACKEND_CORS_ORIGINS=["*"]

# Database Connection (SQLite foundation for Step 2)
DATABASE_URL="sqlite:///./parklink.db"
```

---

## 3. Starting the Backend Server

You can run the server using either the entry point script or Uvicorn directly:

### Option A: Using the Entry Point Script
```powershell
# From project root
python backend/main.py
```

### Option B: Using Uvicorn Directly
```powershell
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

---

## 4. API Endpoints

### Health Check: `GET /api/health`
Performs runtime service health check.

**Sample Request:**
```powershell
curl http://127.0.0.1:8000/api/health
```

**Sample Response (HTTP 200 OK):**
```json
{
  "status": "healthy",
  "service": "parklink-backend",
  "version": "0.1.0",
  "environment": "development",
  "timestamp": "2026-11-06T13:28:48.371000Z"
}
```

*(Also mirrored at `/api/v1/health`).*

### Parking Lot Management (Step 2)

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/parking-lots` | List all configured parking lots and summaries. |
| `GET` | `/api/parking-lots/{lot_id}` | Retrieve details and calibrated slots of a specific parking lot. |
| `GET` | `/api/parking-lots/{lot_id}/slots` | Retrieve all calibrated parking slots for a specific lot. |
| `GET` | `/api/parking-lots/{lot_id}/slots/{slot_id}` | Retrieve geometry and details for an individual slot (e.g. `P1`). |

**Sample Slot Response (`GET /api/parking-lots/LOT_001/slots/P1`):**
```json
{
  "slot_id": "P1",
  "lot_id": "LOT_001",
  "points": [
    [295.0, 164.0],
    [298.0, 444.0],
    [509.0, 437.0],
    [510.0, 160.0]
  ],
  "normalized_points": [
    [0.2305, 0.2278],
    [0.2328, 0.6167],
    [0.3977, 0.6069],
    [0.3984, 0.2222]
  ],
  "corner_count": 4
}
```

### Live Camera & Vision Processing (Step 3)

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/camera/status` | Live camera hardware connection status, live resolution, and worker health. |
| `GET` | `/api/vision/detections` | Latest occupancy detections for all calibrated slots (`EMPTY`, `OCCUPIED`, `UNCERTAIN`). |
| `POST` | `/api/vision/start` | Launch background vision worker thread to stream and analyze frames. |
| `POST` | `/api/vision/stop` | Gracefully stop vision worker thread and release camera device. |
| `POST` | `/api/vision/ingest` | Ingest detections from standalone OpenCV visualizer process without hardware contention. |

**Sample Camera Status Response (`GET /api/camera/status`):**
```json
{
  "connected": false,
  "camera_id": "CAM_01",
  "actual_resolution": null,
  "last_frame_timestamp": null,
  "error_message": "Vision worker stopped or camera stream unavailable",
  "worker_running": false
}
```

**Sample Vision Detections Response (`GET /api/vision/detections`):**
```json
{
  "lot_id": "LOT_001",
  "parking_lot_id": "LOT_001",
  "camera_id": "CAM_01",
  "frame_resolution": [1280, 720],
  "timestamp": "2026-11-06T14:22:28.123456Z",
  "camera_connected": true,
  "total_slots": 2,
  "empty_slots": 1,
  "occupied_slots": 1,
  "uncertain_slots": 0,
  "available_percentage": 50.0,
  "slots": [
    {
      "slot_id": "P1",
      "status": "OCCUPIED",
      "change_score": 0.824,
      "confidence": 0.96,
      "reason": "Mean diff: 54.2, Edge diff: 0.38",
      "last_updated": "2026-11-06T14:22:28.123456Z"
    },
    {
      "slot_id": "P2",
      "status": "EMPTY",
      "change_score": 0.042,
      "confidence": 0.98,
      "reason": "Change score below empty threshold (0.12)",
      "last_updated": "2026-11-06T14:22:28.123456Z"
    }
  ]
}
```

### Parking Availability Engine (Step 4)

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/parking-lots/{lot_id}/availability` | Real-time availability breakdown, percentages, data reliability (`LIVE`/`UNKNOWN`), and individual slot statuses. |
| `GET` | `/api/parking-lots/{lot_id}/availability/summary` | High-level summary availability statistics without per-slot geometries. |

**Sample Full Availability Response (`GET /api/parking-lots/LOT_001/availability`):**
```json
{
  "lot_id": "LOT_001",
  "parking_lot_id": "LOT_001",
  "availability_status": "LIVE",
  "total_slots": 2,
  "available_slots": 1,
  "occupied_slots": 1,
  "uncertain_slots": 0,
  "availability_percentage": 50.0,
  "occupancy_percentage": 50.0,
  "last_updated": "2026-11-06T15:00:00Z",
  "camera_connected": true,
  "worker_running": true,
  "slots": [
    {
      "slot_id": "P1",
      "status": "EMPTY",
      "available": true,
      "change_score": 0.02,
      "confidence": 0.98,
      "last_updated": "2026-11-06T15:00:00Z"
    },
    {
      "slot_id": "P2",
      "status": "OCCUPIED",
      "available": false,
      "change_score": 0.85,
      "confidence": 0.95,
      "last_updated": "2026-11-06T15:00:00Z"
    }
  ]
}
```

**Sample Summary Response (`GET /api/parking-lots/LOT_001/availability/summary`):**
```json
{
  "lot_id": "LOT_001",
  "parking_lot_id": "LOT_001",
  "availability_status": "LIVE",
  "total_slots": 2,
  "available_slots": 1,
  "occupied_slots": 1,
  "uncertain_slots": 0,
  "availability_percentage": 50.0,
  "occupancy_percentage": 50.0,
  "last_updated": "2026-11-06T15:00:00Z",
  "camera_connected": true,
  "worker_running": true
}
```

### Persistent Database Storage & Historical Availability (Step 5)

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/database/health` | Inspects database connection, dialect engine, and table schema migration state. |
| `GET` | `/api/parking-lots/{lot_id}/history` | Paginated chronological observation records with optional slot and date range filters. |
| `GET` | `/api/parking-lots/{lot_id}/history/summary` | Aggregated historical metrics (total snapshots, empty/occupied counts, availability rate). |
| `GET` | `/api/parking-lots/{lot_id}/slots/db` | Parking slot records as stored in persistent relational database storage. |

**Sample Database Health Response (`GET /api/database/health`):**
```json
{
  "status": "healthy",
  "database_type": "sqlite",
  "connection": true,
  "tables_initialized": true,
  "migration_status": "up-to-date",
  "database_target": "sqlite:///./parklink.db"
}
```

**Sample Historical Availability Response (`GET /api/parking-lots/LOT_001/history?limit=2`):**
```json
{
  "lot_id": "LOT_001",
  "total": 14,
  "skip": 0,
  "limit": 2,
  "items": [
    {
      "id": 14,
      "parking_lot_id": "LOT_001",
      "slot_id": "P1",
      "status": "EMPTY",
      "confidence": 0.98,
      "change_score": 0.02,
      "recorded_at": "2026-11-06T15:10:00Z"
    },
    {
      "id": 13,
      "parking_lot_id": "LOT_001",
      "slot_id": "P2",
      "status": "OCCUPIED",
      "confidence": 0.95,
      "change_score": 0.85,
      "recorded_at": "2026-11-06T15:10:00Z"
    }
  ]
}
```

**Sample Historical Summary Response (`GET /api/parking-lots/LOT_001/history/summary`):**
```json
{
  "lot_id": "LOT_001",
  "slot_id": null,
  "total_snapshots": 14,
  "empty_observations": 8,
  "occupied_observations": 6,
  "uncertain_observations": 0,
  "historical_availability_percentage": 57.14,
  "start_date": null,
  "end_date": null
}
```

### Interactive API Documentation:
- **Swagger UI**: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **ReDoc**: [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc)
- **OpenAPI Schema**: [http://127.0.0.1:8000/openapi.json](http://127.0.0.1:8000/openapi.json)

---

## 5. Centralized Error Handling

All uncaught exceptions and HTTP errors return uniform JSON responses:

### 404 Not Found:
```json
{
  "success": false,
  "error": {
    "code": 404,
    "message": "Not Found"
  }
}
```

### 422 Validation Error:
```json
{
  "success": false,
  "error": {
    "code": 422,
    "message": "Request validation failed.",
    "details": [
      {
        "location": "body -> field_name",
        "message": "Field required",
        "type": "missing"
      }
    ]
  }
}
```

---

## 6. Step 6: Real-Time Updates & WebSocket Dashboard

PARKLINK includes native WebSocket streaming that broadcasts live occupancy updates to web dashboards without frame-rate spam or manual polling.

### WebSocket Endpoint
- **URL**: `ws://127.0.0.1:8000/ws/parking/{lot_id}`
- **Protocol**: JSON payload with immediate initial snapshot upon handshake.
- **Change Detection**: Employs a state signature `(availability_status, available_slots, occupied_slots, uncertain_slots, slot_states)` to broadcast only when occupancy changes or when stream health transitions between `LIVE` and `UNKNOWN`.
- **Heartbeat**: Accepts `"ping"` text frames from connected clients and replies with `"pong"`.

### Live Web Dashboard
- **URL**: `http://127.0.0.1:8000/dashboard`
- **Static Assets**: Mounted under `/static/` (`index.html`, `styles.css`, `app.js`).
- **Features**: Live KPI cards, dynamic SVG slot grid (green for EMPTY, red for OCCUPIED, amber for UNCERTAIN), stream health pills, reconnect banner with exponential backoff, and scrollable activity event stream.

---

## 7. Step 7: Removal of Google Maps Dependency

All Google Maps JavaScript API loading scripts, browser API key requirements (`GOOGLE_MAPS_API_KEY`), and Google Cloud billing dependencies have been completely removed from PARKLINK.

- **Zero External Dependencies**: The backend requires no external map credentials, credit card accounts, or third-party cloud services.
- **Frontend Independence**: Location discovery is handled separately by the frontend team, preserving the clean separation of concerns.
- **Core Pipeline Intact**: The live camera pipeline (DroidCam/OpenCV), parking lot & slot management, persistent database models, real-time availability engine, and WebSocket streaming continue to operate with 100% fidelity.

---

## 8. Step 8: Stripe Test Payment Integration

PARKLINK integrates **Stripe Checkout** in **TEST MODE ONLY** for secure parking pass and slot reservation payments.

### Security & Test Mode Principles
- **Test Mode Exclusivity**: Rejects any live Stripe key (`sk_live_...`) with an HTTP 400 error. Only `sk_test_...` and `pk_test_...` keys are permitted.
- **Credential Protection**: `STRIPE_SECRET_KEY` and `STRIPE_WEBHOOK_SECRET` are kept strictly in backend environment variables and are never transmitted to the frontend or checked into version control.
- **Graceful Unconfigured Fallback**: If Stripe credentials are not provided, the application continues to start and operate safely, returning a clear error response to client payment requests.

### Configuration (`backend/.env`)
```env
# Stripe Payment Integration (TEST MODE ONLY)
STRIPE_SECRET_KEY="sk_test_..."
STRIPE_PUBLISHABLE_KEY="pk_test_..."
STRIPE_WEBHOOK_SECRET="whsec_..."
STRIPE_CURRENCY="usd"
STRIPE_SUCCESS_URL="http://127.0.0.1:8000/dashboard?payment_status=success&session_id={CHECKOUT_SESSION_ID}"
STRIPE_CANCEL_URL="http://127.0.0.1:8000/dashboard?payment_status=cancelled"
```

### Payment API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/payments/config` | Exposes publishable key and currency safely to frontend clients. |
| `POST` | `/api/payments/create-checkout-session` | Initiates a Stripe Checkout Session and persists an initial `PENDING` record. |
| `GET` | `/api/payments/session/{session_id}` | Polls payment verification and auto-syncs with Stripe. |
| `GET` | `/api/payments/{payment_id}` | Retrieves payment details with customer authorization checks. |
| `POST` | `/api/payments/session/{session_id}/cancel` | Explicitly cancels a pending payment session. |
| `POST` | `/api/payments/webhook` | Handles Stripe webhook events (`checkout.session.completed`, etc.) with HMAC signature verification. |

*(Also available under `/api/v1/payments/...`).*

### Webhook Forwarding with Stripe CLI
To test Stripe webhooks locally during development:
1. Install the [Stripe CLI](https://stripe.com/docs/stripe-cli).
2. Authenticate:
   ```powershell
   stripe login
   ```
3. Forward webhook events to the PARKLINK endpoint:
   ```powershell
   stripe listen --forward-to localhost:8000/api/payments/webhook
   ```
4. Copy the webhook signing secret printed by the CLI (`whsec_...`) into `backend/.env` as `STRIPE_WEBHOOK_SECRET`.

### Testing Checkout
- **Test Card**: Use Stripe's official test card number `4242 4242 4242 4242`.
- **Expiry**: Any future date (e.g., `12/34`).
- **CVC**: Any 3 digits (e.g., `123`).
- **Postal Code**: Any 5 digits (e.g., `90210`).

---

## 9. Running Tests

To run all unit and integration tests across the backend and vision suites:

```powershell
# Backend suite (87 tests)
python -m unittest discover -s backend/tests -v

# Vision pipeline suite (40 tests)
python -m unittest discover -s vision/tests -v
```

Total baseline: **127 tests passed**, 0 failures.

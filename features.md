# PARKit / PARKLINK — Features

## 1. Driver App (Web & PWA)

### Account, Sign-In & Onboarding
- **Email & Password Authentication**: Sign in, register a new account, and recover forgotten passwords.
- **Google Sign-In**: One-tap authentication using a Google account.
- **Cascading Location Selection**: Choose your operating country, state/union territory, district, and city locality with searchable autocomplete.
- **Guided Driver Onboarding**: Step-by-step setup for your driver profile (name and mobile number) and primary vehicle registration.

### Finding & Exploring Parking
- **Personalized Driver Dashboard**: Greeting, active operating locality badge, quick destination search, and nearby parking hub cards.
- **GPS Location Detection**: Automatically detect your current coordinates to find parking nearby.
- **Interactive Parking Map**: Live map centered on your operating city showing registered parking hubs.
- **Smart Destination & Locality Search**: Search hubs by destination or locality name with helpful suggestions when no matches are found.
- **Grid & Map View Toggle**: Switch seamlessly between a card grid and an interactive map view while exploring parking.
- **Real-Time Availability & Pricing**: View live vacant spot counts, distance, and hourly rates for each parking hub.

### Live Parking Hub Details
- **Interactive Parking Slot Grid**: Visual layout of individual bays showing real-time status:
  - **Empty**: Available for immediate parking.
  - **Occupied**: Currently in use by a vehicle.
  - **Uncertain**: Temporarily obstructed or calibrating (excluded from available counts).
- **Live Camera Telemetry**: View camera connection status, detection confidence score, resolution, and last detection timestamp.
- **Stale Data Warnings**: Automatic alerts when camera telemetry has not updated recently.
- **Turn-by-Turn Directions**: One-click link to open directions to the parking hub in Google Maps.

### Booking, Checkout & Payments
- **Flexible Booking Checkout**: Select a registered vehicle, choose a parking duration (1 to 8 hours), and review an itemized fare breakdown in INR.
- **Multiple Payment Options**: Supports UPI, Google Pay, PhonePe, Paytm, debit/credit cards, and Net Banking.
- **Stripe Checkout (Test Mode)**: Interactive test payment flow supporting card and UPI test scenarios.
- **Payment Verification & Receipts**: Verified payment confirmation before issuing a parking pass voucher or failure receipt.
- **Payment History & Saved Methods**: View saved payment methods and download/review past invoices.

### Vehicles, Sessions & History
- **Vehicle Management**: Add, edit, and remove vehicles with license plate validation and primary vehicle designation.
- **Active & Past Sessions**: Track ongoing parking sessions and view detailed session summaries.
- **Parking History**: Browse past parking records in card or table view, filterable by status (All, Completed, Active, Cancelled) with INR receipts.

### Personalization, Support & Demo Mode
- **Theme Customization**: Switch between Light Mode, Dark/Night Mode, and System Default with instant live preview before saving.
- **Notification & Privacy Controls**: Granular toggles for parking updates, camera alerts, payment receipts, stale-data warnings, and privacy preferences.
- **Profile Management**: View and update personal driver details.
- **Help & Support**: Built-in support page for driver assistance.
- **5-Profile Mysore Demo Mode**: Switch between five pre-configured driver profiles with sample vehicles, hubs, sessions, and payments, plus one-click demo data reset.
- **Progressive Web App (PWA)**: Installable web app with offline caching support.

---

## 2. Owner / Operator Portal

### Owner Login & Facility Setup
- **Owner Authentication**: Dedicated login flow for parking facility owners and operators.
- **Guided Initial Facility Setup**: Step-by-step setup to register and activate your first parking location right after signing in.
- **Multi-Facility Switcher**: Switch between multiple registered parking locations from the top navigation bar.
- **Add New Parking Locations**: Add additional parking facilities at any time from inside the portal.

### Live Operations & Bay Management
- **Real-Time Operations Overview**: Live summary of total spaces, available bays, occupied bays, bays needing attention, and recent payment activity.
- **Parking Bays Management**: Inspect every individual parking bay's live status (Available, Parked, Needs Check).
- **Manual Slot Status Override**: Manually override any parking bay's status directly from the overview or bays page.
- **Camera Connection Status**: Live indicator showing whether the facility's camera feed is online or offline.

### Health, Payments & Settings
- **System & Camera Health Monitoring**: Track camera and system health metrics in real time.
- **Searchable Payment Activity Log**: Browse all customer payments with search and status filtering (All, Succeeded, Failed).
- **Facility & Rate Configuration**: Update hourly parking rates, operating hours, and total parking capacity.
- **Owner Profile & Alert Preferences**: Manage owner contact details, password updates, and toggles for payment, parking, and camera alerts.

---

## 3. Computer Vision & Camera System

### Camera Input & Preview
- **Flexible Camera Support**: Works with built-in/USB webcams, DroidCam (over Wi-Fi or USB), and IP Webcam network streams.
- **Live Video Preview**: Displays the real-time camera feed with a live frames-per-second (FPS) overlay.

### Interactive Bay Calibration
- **Add Parking Bays**: Draw new 4-corner polygon parking spaces directly on the live camera feed with automatic sequential IDs.
- **Edit Existing Bays**: Select any existing bay by ID and redefine its corner coordinates without affecting other bays.
- **Full Recalibration**: Reset and recalibrate all parking bays from scratch when camera angles change.
- **Persistent Bay Layouts**: Saves calibrated bay coordinates for reuse across sessions.

### Real-Time Occupancy Detection
- **Polygon Region Analysis**: Evaluates only the calibrated area inside each parking bay.
- **Ambient Light Compensation & Blur Detection**: Adjusts for lighting changes and detects blurry frames to avoid false readings.
- **Three-State Bay Classification**: Classifies each bay as Empty, Occupied, or Uncertain.
- **Temporal Smoothing**: Confirms status changes across multiple consecutive frames to prevent flickering.
- **Live Visual Overlay**: Renders color-coded bay outlines, status labels, and detection metrics on the video feed.

### Automatic Backend Sync
- **Non-Blocking Updates**: Sends occupancy updates in the background without slowing down video capture.
- **Change-Driven & Heartbeat Sync**: Pushes updates immediately when a bay changes state, plus periodic heartbeats.
- **Automatic Recovery**: Handles backend disconnections gracefully and resumes syncing automatically when reconnected.

---

## 4. Backend & Real-Time Platform

### Live Availability & Real-Time Streaming
- **Live Availability Calculation**: Aggregates bay detections into real-time available counts, occupied counts, and occupancy percentages per facility.
- **Stream Freshness Watchdog**: Tracks how recent the latest camera detection is to flag live versus stale streams.
- **Real-Time WebSocket Broadcasts**: Sends an instant availability snapshot on connection and pushes live updates whenever bay occupancy changes, with ping/pong heartbeats.

### Data & History Persistence
- **Facility & Bay Storage**: Persists parking lots, calibrated bay definitions, and camera device records.
- **Chronological Availability History**: Records time-series occupancy snapshots and summaries for historical tracking.
- **Webhook Deduplication**: Tracks processed payment webhooks to prevent duplicate transaction handling.

### Secure Payment Processing
- **Stripe Checkout Integration**: Creates test-mode checkout sessions and supports session verification and cancellation.
- **Cryptographic Webhook Verification**: Validates incoming Stripe webhooks using HMAC-SHA256 signatures.
- **Idempotent Payment Recording**: Ensures each payment transaction is recorded accurately without duplicates.

### System & Health Monitoring
- **Account & Vehicle APIs**: Supports Google OAuth token verification, user session history, payment receipts, and vehicle management.
- **Location & Discovery APIs**: Provides facility listings, nearby geofenced search, bay statuses, and camera telemetry.
- **Operator Control APIs**: Supports manual bay status overrides and camera recalibration triggers.
- **Health Checks**: Dedicated endpoints for monitoring overall API, system, and database health.

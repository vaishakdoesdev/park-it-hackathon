# PRAKit Backend Notes (Payments & Push Notifications)

This frontend prototype runs without a backend using local demo state. The following capabilities require a backend before production launch:

## 1. Real Stripe UPI Payments (Checkout Sessions & Webhooks)
- **Never put a Stripe secret key (`sk_live_...` or `sk_test_...`) in the frontend.**
- **Never trust a client-side return URL or `VITE_STRIPE_PAYMENT_LINK` redirect as proof of payment.** In demo mode, returning from a Stripe test Payment Link marks the booking **`Unverified`**.
- For real UPI payments via Stripe, implement a FastAPI (or Node) backend that:
  1. Creates a **Stripe Checkout Session with UPI** (`payment_method_types: ['upi']`, `currency: 'inr'`) via `POST /api/payments/create-checkout-session` using the server-side `STRIPE_SECRET_KEY`, computing the exact tariff + GST server-side.
  2. Returns the hosted `session.url` / `session.id` to the frontend.
  3. Listens for Stripe **Webhooks** (`POST /api/payments/webhook`), verifies the `Stripe-Signature` header with `STRIPE_WEBHOOK_SECRET`, and marks the booking & payment `COMPLETED` only on a verified `checkout.session.completed` / `payment_intent.succeeded` event.
  4. Exposes `GET /api/payments/verify-session/{sessionId}` so the result page queries verified backend state.

## 2. Web Push Notifications While the App Is Closed
- In-app notifications (booking confirmation, payment result, and 10-minute expiry alerts while the app is open) work locally via the browser Notification API / Service Worker.
- Sending notifications when the PWA is **fully closed** requires:
  1. VAPID key pair (`VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY`) stored on the backend.
  2. `POST /api/push/subscribe` to store each user's `PushSubscription` JSON.
  3. Server-side scheduled jobs calling `pywebpush` on booking confirmation and 10 minutes before session expiry.

/**
 * ownerApi.js - API & WebSocket client for the PARKit Owner Portal.
 *
 * When IS_DISCONNECTED is true (standalone frontend mode), all calls are
 * handled locally in-memory without touching the backend or WebSockets.
 * Set VITE_DISCONNECT_BACKEND=false in .env to reconnect to the FastAPI backend.
 */

const BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');
const WS_BASE_URL = BASE_URL.replace(/^http/, 'ws');
export const IS_DISCONNECTED = import.meta.env.VITE_DISCONNECT_BACKEND !== 'false';

// --- Standalone In-Memory Store (used only when backend is disconnected) ---
const standaloneState = {
  spaces: [
    { id: 'P1', row: 'A', status: 'EMPTY', booking_state: 'open', confidence: 0.96, updated_at: new Date().toISOString() },
    { id: 'P2', row: 'A', status: 'OCCUPIED', booking_state: 'booked', confidence: 0.94, updated_at: new Date().toISOString() },
    { id: 'P3', row: 'A', status: 'UNCERTAIN', booking_state: 'open', confidence: 0.58, updated_at: new Date().toISOString(), review_reason: "Camera can't confirm if this space is occupied." },
    { id: 'P4', row: 'B', status: 'EMPTY', booking_state: 'open', confidence: 0.98, updated_at: new Date().toISOString() },
    { id: 'P5', row: 'B', status: 'EMPTY', booking_state: 'reserved', confidence: 0.95, updated_at: new Date().toISOString() },
    { id: 'P6', row: 'B', status: 'OCCUPIED', booking_state: 'stopped', confidence: 0.91, updated_at: new Date().toISOString() },
  ],
  transactions: [
    {
      booking_id: 'PK1024',
      driver_name: 'Aarav Sharma',
      driver_email: 'aarav.sharma@example.com',
      space_id: 'P2',
      booking_date: '2026-12-03',
      start_time: '10:00',
      end_time: '12:00',
      duration: '2 hours',
      amount: 120,
      payment_status: 'PAID',
      booking_status: 'CHECKED_IN',
      check_in_status: 'Checked In',
      created_at: '09:42',
      paid_at: '09:43',
      checked_in_at: '10:04',
    },
    {
      booking_id: 'PK1023',
      driver_name: 'Priya Nair',
      driver_email: 'priya.nair@example.com',
      space_id: 'P1',
      booking_date: '2026-12-03',
      start_time: '08:00',
      end_time: '10:00',
      duration: '2 hours',
      amount: 120,
      payment_status: 'PAID',
      booking_status: 'COMPLETED',
      check_in_status: 'Checked In',
      created_at: '07:50',
      paid_at: '07:51',
      checked_in_at: '08:03',
      completed_at: '09:58',
    },
    {
      booking_id: 'PK1022',
      driver_name: 'Rohan Kulkarni',
      driver_email: 'rohan.k@example.com',
      space_id: 'P4',
      booking_date: '2026-12-02',
      start_time: '14:00',
      end_time: '17:00',
      duration: '3 hours',
      amount: 180,
      payment_status: 'PAID',
      booking_status: 'COMPLETED',
      check_in_status: 'Checked In',
      created_at: '13:30',
      paid_at: '13:31',
      checked_in_at: '14:02',
      completed_at: '16:55',
    },
    {
      booking_id: 'PK1021',
      driver_name: 'Meera Iyer',
      driver_email: 'meera.iyer@example.com',
      space_id: 'P3',
      booking_date: '2026-12-02',
      start_time: '11:00',
      end_time: '12:00',
      duration: '1 hour',
      amount: 60,
      payment_status: 'FAILED',
      booking_status: 'CANCELLED',
      check_in_status: 'Not checked in',
      created_at: '10:48',
    },
    {
      booking_id: 'PK1020',
      driver_name: 'Vikram Rao',
      driver_email: 'vikram.rao@example.com',
      space_id: 'P1',
      booking_date: '2026-12-01',
      start_time: '16:00',
      end_time: '19:00',
      duration: '3 hours',
      amount: 180,
      payment_status: 'PAID',
      booking_status: 'COMPLETED',
      check_in_status: 'Checked In',
      created_at: '15:40',
      paid_at: '15:41',
      checked_in_at: '16:05',
      completed_at: '18:57',
    },
  ],
};

function getAuthHeaders() {
  const token = localStorage.getItem('parkit_owner_token');
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function request(path, options = {}) {
  const res = await fetch(`${BASE_URL}${path}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders(),
      ...(options.headers || {}),
    },
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      message = data.detail || data.message || message;
    } catch {
      // ignore non-JSON error body
    }
    const err = new Error(message);
    err.status = res.status;
    throw err;
  }

  if (res.status === 204) return null;
  return res.json();
}

export const ownerApi = {
  baseUrl: BASE_URL,
  isDisconnected: IS_DISCONNECTED,

  // 1. Owner Authentication
  async login(email, password) {
    if (IS_DISCONNECTED) {
      return {
        access_token: 'standalone-preview-token',
        owner: {
          name: email.split('@')[0].replace(/[._]/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase()),
          email,
        },
        facilities: [
          { id: 'LOT_001', name: 'West Lot' },
        ],
      };
    }
    return request('/api/owner/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
  },

  // 2. Facility & Dashboard Data
  async getParkingLots() {
    if (IS_DISCONNECTED) return [{ id: 'LOT_001', name: 'West Lot' }];
    return request('/api/parking-lots');
  },

  async getLotDetails(lotId) {
    if (IS_DISCONNECTED) return { id: lotId, name: 'West Lot', slots: standaloneState.spaces };
    return request(`/api/parking-lots/${encodeURIComponent(lotId)}`);
  },

  async getOwnerDashboard(lotId) {
    if (IS_DISCONNECTED) {
      return {
        lot_id: lotId,
        frame_resolution: [1280, 720],
        spaces: standaloneState.spaces,
        active_bookings: standaloneState.spaces.filter((s) => s.booking_state === 'booked').length,
        camera: {
          connected: false,
          camera_id: 'CAM_01',
          name: 'Camera 01 (Backend disconnected)',
          last_updated: new Date().toISOString(),
        },
        recent_activity: [
          { id: 'act-1', text: 'Driver checked in at P2', kind: 'info', time: new Date().toISOString() },
          { id: 'act-2', text: 'P3 needs review', kind: 'warning', time: new Date().toISOString() },
          { id: 'act-3', text: 'Payment received ₹120', kind: 'success', time: new Date().toISOString() },
        ],
      };
    }

    try {
      return await request(`/api/owner/dashboard?lot_id=${encodeURIComponent(lotId)}`);
    } catch (err) {
      if (err.status === 404) {
        const [availability, camera, detections, lotDetails] = await Promise.all([
          request(`/api/parking-lots/${encodeURIComponent(lotId)}/availability`),
          request('/api/camera/status').catch(() => ({ connected: false, status: 'OFFLINE' })),
          request('/api/vision/detections').catch(() => ({ slots: [] })),
          request(`/api/parking-lots/${encodeURIComponent(lotId)}`).catch(() => ({ slots: [] })),
        ]);
        return { availability, camera, detections, lotDetails, _adapted: true };
      }
      throw err;
    }
  },

  async getOwnerSpaces(lotId) {
    if (IS_DISCONNECTED) return { slots: standaloneState.spaces };
    try {
      return await request(`/api/owner/spaces?lot_id=${encodeURIComponent(lotId)}`);
    } catch (err) {
      if (err.status === 404) {
        return request(`/api/parking-lots/${encodeURIComponent(lotId)}/availability`);
      }
      throw err;
    }
  },

  // 3. Camera Stream & Status
  getCameraStreamUrl(lotId, cameraId = 'CAM_01') {
    if (IS_DISCONNECTED) return '';
    const customStream = import.meta.env.VITE_CAMERA_STREAM_URL;
    if (customStream) return customStream;
    return `${BASE_URL}/api/owner/camera/stream?lot_id=${encodeURIComponent(lotId)}&camera_id=${encodeURIComponent(cameraId)}`;
  },

  async getCameraStatus() {
    if (IS_DISCONNECTED) return { connected: false, camera_id: 'CAM_01' };
    return request('/api/camera/status');
  },

  async startVisionWorker() {
    if (IS_DISCONNECTED) return { success: false };
    return request('/api/vision/start', { method: 'POST' });
  },

  // 4. Parking Space Controls (Stop/Resume Bookings, Reserve/Release)
  async updateSpaceControl(lotId, spaceId, action) {
    if (IS_DISCONNECTED) {
      standaloneState.spaces = standaloneState.spaces.map((s) => {
        if (s.id !== spaceId) return s;
        if (action === 'stop_bookings') return { ...s, booking_state: 'stopped' };
        if (action === 'resume_bookings') return { ...s, booking_state: 'open' };
        if (action === 'reserve') return { ...s, booking_state: 'reserved' };
        if (action === 'release') return { ...s, booking_state: 'open' };
        return s;
      });
      return { ok: true, space_id: spaceId, action };
    }

    try {
      return await request(`/api/owner/spaces/${encodeURIComponent(spaceId)}/controls`, {
        method: 'PATCH',
        body: JSON.stringify({ lot_id: lotId, action }),
      });
    } catch (err) {
      if (err.status === 404) {
        return request(`/api/slots/${encodeURIComponent(spaceId)}/override`, {
          method: 'POST',
          body: JSON.stringify({ lot_id: lotId, action }),
        });
      }
      throw err;
    }
  },

  // 5. Uncertain Space Review Workflow
  async submitSpaceReview(lotId, spaceId, decision) {
    if (IS_DISCONNECTED) {
      standaloneState.spaces = standaloneState.spaces.map((s) => {
        if (s.id !== spaceId) return s;
        if (decision === 'APPROVE_AVAILABLE') return { ...s, status: 'EMPTY', updated_at: new Date().toISOString() };
        if (decision === 'MARK_OCCUPIED') return { ...s, status: 'OCCUPIED', updated_at: new Date().toISOString() };
        return { ...s, status: 'UNCERTAIN', updated_at: new Date().toISOString() };
      });
      return { ok: true, space_id: spaceId, decision };
    }

    return request(`/api/owner/reviews/${encodeURIComponent(spaceId)}`, {
      method: 'POST',
      body: JSON.stringify({ lot_id: lotId, decision }),
    });
  },

  // 6. Transaction History & Monthly Earnings
  async getTransactions(lotId, filters = {}) {
    if (IS_DISCONNECTED) {
      let list = [...standaloneState.transactions];
      if (filters.search) {
        const q = filters.search.toLowerCase();
        list = list.filter(
          (t) =>
            t.booking_id.toLowerCase().includes(q) ||
            t.driver_name.toLowerCase().includes(q) ||
            t.space_id.toLowerCase().includes(q)
        );
      }
      if (filters.paymentStatus) {
        list = list.filter((t) => t.payment_status === filters.paymentStatus);
      }
      if (filters.bookingStatus) {
        list = list.filter((t) => t.booking_status === filters.bookingStatus);
      }
      if (filters.spaceId) {
        list = list.filter((t) => t.space_id === filters.spaceId);
      }
      if (filters.dateFrom) {
        list = list.filter((t) => t.booking_date >= filters.dateFrom);
      }
      return { transactions: list };
    }

    const params = new URLSearchParams();
    if (lotId) params.set('lot_id', lotId);
    if (filters.search) params.set('search', filters.search);
    if (filters.dateFrom) params.set('date_from', filters.dateFrom);
    if (filters.dateTo) params.set('date_to', filters.dateTo);
    if (filters.paymentStatus) params.set('payment_status', filters.paymentStatus);
    if (filters.bookingStatus) params.set('booking_status', filters.bookingStatus);
    if (filters.spaceId) params.set('space_id', filters.spaceId);
    if (filters.month) params.set('month', filters.month);

    return request(`/api/owner/transactions?${params.toString()}`);
  },

  async getMonthlyEarnings(lotId, month) {
    if (IS_DISCONNECTED) {
      const paid = standaloneState.transactions.filter((t) => t.payment_status === 'PAID');
      const total = paid.reduce((sum, t) => sum + (t.amount || 0), 0);
      return {
        total_earnings: total,
        currency: 'INR',
        bookings_count: standaloneState.transactions.length,
        successful_payments: paid.length,
        daily_earnings: [
          { day: '01', amount: 180 },
          { day: '02', amount: 240 },
          { day: '03', amount: 240 },
        ],
      };
    }

    const params = new URLSearchParams();
    if (lotId) params.set('lot_id', lotId);
    if (month) params.set('month', month);
    return request(`/api/owner/earnings/monthly?${params.toString()}`);
  },

  // 7. Real-Time WebSocket Connection
  connectWebSocket(lotId, { onOpen, onMessage, onClose, onError }) {
    if (IS_DISCONNECTED) {
      // Simulate clean connected state without opening a network socket
      const timer = setTimeout(() => onOpen?.(), 50);
      return {
        close: () => clearTimeout(timer),
      };
    }

    const wsUrl = `${WS_BASE_URL}/ws/parking/${encodeURIComponent(lotId)}`;
    const ws = new WebSocket(wsUrl);

    ws.onopen = () => onOpen?.();
    ws.onmessage = (event) => {
      try {
        const payload = JSON.parse(event.data);
        onMessage?.(payload);
      } catch {
        // ignore malformed frames
      }
    };
    ws.onerror = (err) => onError?.(err);
    ws.onclose = (ev) => onClose?.(ev);

    return ws;
  },
};

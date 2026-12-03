/**
 * ownerApi.js - Centralized API & WebSocket Client for PARKIT Admin Portal.
 *
 * Uses VITE_API_BASE_URL from environment variables and HTTP-only session
 * cookies (credentials: 'include') for Tailscale & local compatibility.
 */

const RAW_BASE = import.meta.env.VITE_API_BASE_URL || (typeof window !== 'undefined' ? window.location.origin : '');
const BASE_URL = RAW_BASE.replace(/\/$/, '');
const WS_BASE_URL = BASE_URL.replace(/^http/, 'ws');

async function request(path, options = {}) {
  const isFormData = options.body instanceof FormData;
  const headers = isFormData
    ? { ...(options.headers || {}) }
    : { 'Content-Type': 'application/json', ...(options.headers || {}) };

  const res = await fetch(`${BASE_URL}${path}`, {
    ...options,
    credentials: 'include',
    headers,
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      message = data.detail || data.message || data.error?.message || message;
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

  // 1. Admin Authentication (HTTP-only Session Cookie)
  async login(username, password) {
    return request('/api/admin/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    });
  },

  async logout() {
    return request('/api/admin/logout', { method: 'POST' });
  },

  async getSession() {
    return request('/api/admin/session');
  },

  // 2. First-Time Registration & Location Details
  async getRegistrationStatus() {
    return request('/api/admin/registration/status');
  },

  async registerLocation({ name, address, googleMapsUrl, totalSpots }) {
    return request('/api/admin/registration', {
      method: 'POST',
      body: JSON.stringify({
        name,
        address,
        google_maps_url: googleMapsUrl,
        total_slots: totalSpots,
      }),
    });
  },

  async getLocationDetails(lotId) {
    const q = lotId ? `?lot_id=${encodeURIComponent(lotId)}` : '';
    return request(`/api/admin/location${q}`);
  },

  async updateLocationDetails({ name, address, googleMapsUrl, totalSpots }, lotId) {
    const q = lotId ? `?lot_id=${encodeURIComponent(lotId)}` : '';
    return request(`/api/admin/location${q}`, {
      method: 'PUT',
      body: JSON.stringify({
        name,
        address,
        google_maps_url: googleMapsUrl,
        total_slots: totalSpots,
      }),
    });
  },

  async uploadLocationPhotos(files, lotId) {
    const formData = new FormData();
    files.forEach((f) => formData.append('files', f));
    const q = lotId ? `?lot_id=${encodeURIComponent(lotId)}` : '';
    return request(`/api/admin/location/photos${q}`, {
      method: 'POST',
      body: formData,
    });
  },

  async deleteLocationPhoto(photoId) {
    return request(`/api/admin/location/photos/${encodeURIComponent(photoId)}`, {
      method: 'DELETE',
    });
  },

  getPhotoUrl(photoPathOrUrl) {
    if (!photoPathOrUrl) return '';
    if (photoPathOrUrl.startsWith('http') || photoPathOrUrl.startsWith('data:')) {
      return photoPathOrUrl;
    }
    return `${BASE_URL}${photoPathOrUrl}`;
  },

  // 3. Dashboard, Spaces & Camera Feed
  async getDashboard(lotId) {
    const q = lotId ? `?lot_id=${encodeURIComponent(lotId)}` : '';
    return request(`/api/admin/dashboard${q}`);
  },

  async getSpaces(lotId) {
    const q = lotId ? `?lot_id=${encodeURIComponent(lotId)}` : '';
    return request(`/api/admin/spaces${q}`);
  },

  getCameraStreamUrl() {
    return `${BASE_URL}/api/admin/camera/stream`;
  },

  getCameraFrameUrl() {
    return `${BASE_URL}/api/admin/camera/frame`;
  },

  async startCamera() {
    return request('/api/admin/camera/start', { method: 'POST' });
  },

  // 4. Space Controls & Manual Confirmation
  async updateSpaceControl(lotId, spaceId, action) {
    const q = lotId ? `?lot_id=${encodeURIComponent(lotId)}` : '';
    return request(`/api/admin/spaces/${encodeURIComponent(spaceId)}/controls${q}`, {
      method: 'PATCH',
      body: JSON.stringify({ action }),
    });
  },

  async confirmSpaceStatus(lotId, spaceId, decision) {
    const q = lotId ? `?lot_id=${encodeURIComponent(lotId)}` : '';
    return request(`/api/admin/spaces/${encodeURIComponent(spaceId)}/confirm${q}`, {
      method: 'POST',
      body: JSON.stringify({ decision }),
    });
  },

  // 5. Uncertainty Notifications
  async getNotifications(status = 'UNRESOLVED', lotId) {
    const params = new URLSearchParams({ status });
    if (lotId) params.set('lot_id', lotId);
    return request(`/api/admin/notifications?${params.toString()}`);
  },

  async actOnNotification(notificationId, action) {
    return request(`/api/admin/notifications/${encodeURIComponent(notificationId)}/action`, {
      method: 'POST',
      body: JSON.stringify({ action }),
    });
  },

  // 6. Parking Access
  async getAccessRecords(status = 'ALL', lotId) {
    const params = new URLSearchParams({ status });
    if (lotId) params.set('lot_id', lotId);
    return request(`/api/admin/access?${params.toString()}`);
  },

  async grantAccess(payload, lotId) {
    const q = lotId ? `?lot_id=${encodeURIComponent(lotId)}` : '';
    return request(`/api/admin/access/grant${q}`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  async revokeAccess(accessId) {
    return request(`/api/admin/access/${encodeURIComponent(accessId)}/revoke`, {
      method: 'POST',
    });
  },

  // 7. Transactions, Earnings & Activity
  async getTransactions(lotId, filters = {}) {
    const params = new URLSearchParams();
    if (lotId) params.set('lot_id', lotId);
    if (filters.page) params.set('page', String(filters.page));
    if (filters.pageSize) params.set('page_size', String(filters.pageSize));
    if (filters.sortOrder) params.set('sort_order', filters.sortOrder);
    if (filters.search) params.set('search', filters.search);
    if (filters.dateFrom) params.set('date_from', filters.dateFrom);
    if (filters.dateTo) params.set('date_to', filters.dateTo);
    if (filters.paymentStatus) params.set('payment_status', filters.paymentStatus);
    if (filters.spaceId) params.set('space_id', filters.spaceId);
    if (filters.month) params.set('month', filters.month);
    return request(`/api/admin/transactions?${params.toString()}`);
  },

  async getMonthlyEarnings(lotId, month) {
    const params = new URLSearchParams();
    if (lotId) params.set('lot_id', lotId);
    if (month) params.set('month', month);
    return request(`/api/admin/earnings/monthly?${params.toString()}`);
  },

  async getRecentActivity(limit = 20, offset = 0, lotId) {
    const params = new URLSearchParams({ limit: String(limit), offset: String(offset) });
    if (lotId) params.set('lot_id', lotId);
    return request(`/api/admin/activity?${params.toString()}`);
  },

  // 8. Authenticated Admin WebSocket
  connectAdminWebSocket({ onOpen, onMessage, onClose, onError }) {
    const wsUrl = `${WS_BASE_URL}/ws/admin`;
    const ws = new WebSocket(wsUrl);

    ws.onopen = () => onOpen?.();
    ws.onmessage = (event) => {
      try {
        const payload = JSON.parse(event.data);
        onMessage?.(payload);
      } catch {
        // ignore non-JSON frames (e.g., pong)
      }
    };
    ws.onerror = (err) => onError?.(err);
    ws.onclose = (ev) => onClose?.(ev);
    return ws;
  },
};

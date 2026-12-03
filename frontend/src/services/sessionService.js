import apiClient from './api';
import { DEMO_SESSIONS } from './mockData';

const USER_SESSIONS_KEY = 'parkit_user_sessions';

function getStoredSessions() {
  try {
    const raw = localStorage.getItem(USER_SESSIONS_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed)) return parsed;
    }
  } catch (e) {
    // ignore corrupted storage
  }
  return [];
}

function saveStoredSessions(sessions) {
  try {
    localStorage.setItem(USER_SESSIONS_KEY, JSON.stringify(sessions));
  } catch (e) {
    console.error('Failed to save sessions to localStorage', e);
  }
}

export const sessionService = {
  async getActiveSession() {
    if (typeof navigator !== 'undefined' && !navigator.onLine) {
      const sessions = getStoredSessions();
      const active = sessions.find((s) => s.status === 'ACTIVE');
      return { data: active || null, isLive: false, isOffline: true };
    }
    try {
      const response = await apiClient.get('/api/users/me/sessions/active');
      return { data: response.data, isLive: true };
    } catch (err) {
      const isSample = localStorage.getItem('parkit_sample_mode') === 'true';
      const sessions = getStoredSessions();
      let active = sessions.find((s) => s.status === 'ACTIVE');
      if (!active && isSample) {
        active = DEMO_SESSIONS.find((s) => s.status === 'ACTIVE');
      }
      return { data: active || null, isLive: false, isSample };
    }
  },

  async getUserSessions() {
    if (typeof navigator !== 'undefined' && !navigator.onLine) {
      const stored = getStoredSessions();
      return { data: stored, isLive: false, isOffline: true };
    }
    try {
      const response = await apiClient.get('/api/users/me/sessions');
      return { data: response.data, isLive: true };
    } catch (err) {
      const isSample = localStorage.getItem('parkit_sample_mode') === 'true';
      const stored = getStoredSessions();
      if (stored.length > 0) {
        return { data: stored, isLive: false, isSample };
      }
      if (isSample) {
        saveStoredSessions(DEMO_SESSIONS);
        return { data: DEMO_SESSIONS, isLive: false, isSample: true };
      }
      return { data: [], isLive: false, isSample: false };
    }
  },

  async getSessionById(sessionId) {
    if (typeof navigator !== 'undefined' && !navigator.onLine) {
      const sessions = getStoredSessions();
      const found = sessions.find((s) => s.id === sessionId || s.bookingId === sessionId);
      return { data: found || null, isLive: false, isOffline: true };
    }
    try {
      const response = await apiClient.get(`/api/sessions/${sessionId}`);
      return { data: response.data, isLive: true };
    } catch (err) {
      const isSample = localStorage.getItem('parkit_sample_mode') === 'true';
      const sessions = getStoredSessions();
      let found = sessions.find((s) => s.id === sessionId || s.bookingId === sessionId);
      if (!found && isSample) {
        found = DEMO_SESSIONS.find((s) => s.id === sessionId || s.bookingId === sessionId);
      }
      return { data: found || null, isLive: false, isSample };
    }
  },

  async recordSession(sessionData) {
    const sessions = getStoredSessions();
    if (sessionData?.transactionId || sessionData?.bookingId) {
      const existing = sessions.find(
        (s) =>
          (sessionData.transactionId && s.transactionId === sessionData.transactionId) ||
          (sessionData.bookingId && s.bookingId === sessionData.bookingId)
      );
      if (existing) return existing;
    }
    const cleanData = { ...sessionData };
    delete cleanData.vehiclePlate;
    delete cleanData.vehicleModel;
    delete cleanData.vehicleType;
    delete cleanData.cardNumber;
    delete cleanData.cardLast4;

    const bookingId =
      cleanData.bookingId ||
      'BK-' + Date.now().toString(36).toUpperCase().slice(-6);

    const newSession = {
      ...cleanData,
      id: cleanData.id || 'sess_' + Date.now().toString(36),
      bookingId,
      paymentMethod: cleanData.paymentMethod || 'UPI (test)',
      entryTime: cleanData.entryTime || new Date().toISOString(),
      status: cleanData.status || 'ACTIVE',
    };
    const updated = [newSession, ...sessions];
    saveStoredSessions(updated);
    return newSession;
  },

  async extendSession(sessionId, extraMinutes, extraAmount, transactionId) {
    const sessions = getStoredSessions();
    let target = sessions.find((s) => s.id === sessionId || s.bookingId === sessionId);
    if (!target) {
      target = DEMO_SESSIONS.find((s) => s.id === sessionId || s.bookingId === sessionId);
    }
    if (!target) return null;

    const currentEnd = target.endTime
      ? new Date(target.endTime)
      : new Date(new Date(target.entryTime || Date.now()).getTime() + (target.durationMinutes || 60) * 60000);
    const baseMs = Math.max(currentEnd.getTime(), Date.now());
    const newEndTime = new Date(baseMs + extraMinutes * 60000).toISOString();

    const updatedSession = {
      ...target,
      durationMinutes: (target.durationMinutes || 0) + extraMinutes,
      amountPaid: Math.round(((target.amountPaid || target.estimatedAmount || 0) + extraAmount) * 100) / 100,
      endTime: newEndTime,
      transactionId: transactionId || target.transactionId,
    };

    const existsInStored = sessions.some((s) => s.id === updatedSession.id);
    const nextList = existsInStored
      ? sessions.map((s) => (s.id === updatedSession.id ? updatedSession : s))
      : [updatedSession, ...sessions];
    saveStoredSessions(nextList);
    return updatedSession;
  },
};

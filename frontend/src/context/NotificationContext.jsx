import { createContext, useContext, useState, useEffect, useRef, useCallback } from 'react';
import { LOGO_PATH } from '../utils/constants';

const NotificationContext = createContext();

export function NotificationProvider({ children }) {
  const [toasts, setToasts] = useState([]);
  const [permission, setPermission] = useState(() =>
    typeof window !== 'undefined' && 'Notification' in window
      ? Notification.permission
      : 'unsupported'
  );
  const expiryTimersRef = useRef(new Map());
  const notifiedExpiryIdsRef = useRef(new Set());

  const [notifications, setNotifications] = useState([
    {
      id: 'notif_1',
      title: 'Camera Calibration Completed',
      message: 'Downtown Hub Camera #2 recalibrated successfully.',
      time: '10m ago',
      read: false,
      type: 'info',
    },
    {
      id: 'notif_2',
      title: 'Parking Stale Warning',
      message: 'Bayside Plaza camera has not sent updates for >90s.',
      time: '25m ago',
      read: false,
      type: 'warning',
    },
    {
      id: 'notif_3',
      title: 'Receipt Available',
      message: 'Payment for 2h session at Saraswathipuram Lot is confirmed.',
      time: '1h ago',
      read: true,
      type: 'success',
    },
  ]);

  const removeToast = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const addToast = useCallback(
    (message, type = 'info', duration = 4000) => {
      const id = Date.now() + Math.random();
      setToasts((prev) => [...prev, { id, message, type }]);
      setTimeout(() => {
        removeToast(id);
      }, duration);
    },
    [removeToast]
  );

  // Must be triggered from a user action (click) — never on mount
  const requestBrowserPermission = useCallback(async () => {
    if (typeof window === 'undefined' || !('Notification' in window)) {
      setPermission('unsupported');
      addToast('Browser notifications are not supported on this device.', 'warning');
      return 'unsupported';
    }
    try {
      const result = await Notification.requestPermission();
      setPermission(result);
      if (result === 'granted') {
        addToast('Notifications enabled for booking, payment, and expiry alerts.', 'success');
      } else if (result === 'denied') {
        addToast('Notification permission denied in browser settings.', 'warning');
      }
      return result;
    } catch {
      return permission;
    }
  }, [addToast, permission]);

  const showSystemNotification = useCallback(async (title, body) => {
    if (typeof window === 'undefined' || !('Notification' in window)) return;
    if (Notification.permission !== 'granted') return;

    try {
      if ('serviceWorker' in navigator) {
        const reg = await navigator.serviceWorker.getRegistration();
        if (reg && reg.showNotification) {
          await reg.showNotification(title, {
            body,
            icon: '/icons/icon-192.png',
            badge: '/icons/icon-192.png',
          });
          return;
        }
      }
      new Notification(title, { body, icon: LOGO_PATH });
    } catch {
      // Ignore browser notification errors in restricted contexts
    }
  }, []);

  const notifyEvent = useCallback(
    ({ title, body, type = 'info', toastMessage }) => {
      const entry = {
        id: 'notif_' + Date.now() + '_' + Math.random().toString(36).slice(2, 6),
        title,
        message: body,
        time: 'Just now',
        read: false,
        type,
      };
      setNotifications((prev) => [entry, ...prev]);
      addToast(toastMessage || `${title}: ${body}`, type === 'error' ? 'error' : type);
      showSystemNotification(title, body);
    },
    [addToast, showSystemNotification]
  );

  const scheduleExpiryReminder = useCallback(
    (session) => {
      if (!session || session.status !== 'ACTIVE' || !session.entryTime || !session.durationMinutes) {
        return;
      }
      const key = session.bookingId || session.id;
      if (!key || notifiedExpiryIdsRef.current.has(key)) return;

      if (expiryTimersRef.current.has(key)) {
        clearTimeout(expiryTimersRef.current.get(key));
      }

      const endMs = new Date(session.entryTime).getTime() + session.durationMinutes * 60 * 1000;
      const warnLeadMs = 10 * 60 * 1000; // 10 minutes before expiry
      const triggerAtMs = endMs - warnLeadMs;
      const delayMs = triggerAtMs - Date.now();

      if (endMs <= Date.now()) return; // already expired

      const fireAlert = () => {
        if (notifiedExpiryIdsRef.current.has(key)) return;
        notifiedExpiryIdsRef.current.add(key);
        notifyEvent({
          title: 'Parking About to Expire',
          body: `Booking ${key} at ${session.locationName || 'your parking hub'} expires in under 10 minutes.`,
          type: 'warning',
        });
      };

      if (delayMs <= 0) {
        fireAlert();
      } else {
        const timerId = setTimeout(fireAlert, delayMs);
        expiryTimersRef.current.set(key, timerId);
      }
    },
    [notifyEvent]
  );

  useEffect(() => {
    return () => {
      expiryTimersRef.current.forEach((timerId) => clearTimeout(timerId));
      expiryTimersRef.current.clear();
    };
  }, []);

  const markAllAsRead = () => {
    setNotifications((prev) => prev.map((n) => ({ ...n, read: true })));
  };

  const clearNotifications = () => {
    setNotifications([]);
  };

  const unreadCount = notifications.filter((n) => !n.read).length;

  return (
    <NotificationContext.Provider
      value={{
        toasts,
        notifications,
        unreadCount,
        permission,
        requestBrowserPermission,
        notifyEvent,
        scheduleExpiryReminder,
        addToast,
        removeToast,
        markAllAsRead,
        clearNotifications,
      }}
    >
      {children}

      {/* Floating Toast Container */}
      <div className="fixed bottom-20 md:bottom-6 right-4 z-[120] flex flex-col gap-2 max-w-sm pointer-events-none">
        {toasts.map((toast) => (
          <div
            key={toast.id}
            className={`pointer-events-auto px-4 py-3 rounded-2xl shadow-xl border text-sm flex items-center justify-between gap-3 animate-fade-in ${
              toast.type === 'success'
                ? 'bg-emerald-950/95 border-emerald-700/60 text-emerald-100'
                : toast.type === 'error'
                ? 'bg-red-950/95 border-red-700/60 text-red-100'
                : toast.type === 'warning'
                ? 'bg-amber-950/95 border-amber-700/60 text-amber-100'
                : 'bg-[#1769D2] border-[#1456A0] text-white'
            }`}
          >
            <span>{toast.message}</span>
            <button
              type="button"
              onClick={() => removeToast(toast.id)}
              className="text-xs opacity-60 hover:opacity-100 ml-2 cursor-pointer"
            >
              ✕
            </button>
          </div>
        ))}
      </div>
    </NotificationContext.Provider>
  );
}

export function useNotification() {
  const context = useContext(NotificationContext);
  if (!context) {
    throw new Error('useNotification must be used within a NotificationProvider');
  }
  return context;
}

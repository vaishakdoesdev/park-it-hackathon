import React, { createContext, useContext, useState, useEffect, useCallback, useRef } from 'react';
import { ownerApi } from '../services/ownerApi';

const OwnerContext = createContext(null);

function normalizeSpace(raw) {
  const id = raw.slot_id || raw.space_id || raw.id;
  const rawOccupancy = (raw.physical_occupancy || raw.occupancy_status || raw.status || 'UNKNOWN').toUpperCase();

  let physicalStatus = 'available';
  if (rawOccupancy === 'OCCUPIED' || rawOccupancy === 'RED') physicalStatus = 'occupied';
  else if (rawOccupancy === 'UNCERTAIN' || rawOccupancy === 'YELLOW' || rawOccupancy === 'NEEDS_REVIEW') physicalStatus = 'review';
  else if (rawOccupancy === 'EMPTY' || rawOccupancy === 'AVAILABLE' || rawOccupancy === 'GREEN') physicalStatus = 'available';
  else if (rawOccupancy === 'UNKNOWN') physicalStatus = 'unknown';

  return {
    id,
    name: raw.name || `Space ${id}`,
    row: raw.row || (String(id).startsWith('P') ? 'A' : String(id).charAt(0)),
    physicalStatus,
    bookingState: (raw.booking_state || 'open').toLowerCase(),
    detectionSource: raw.detection_source || 'automatic',
    confidence: typeof raw.confidence === 'number' ? raw.confidence : null,
    updatedAt: raw.last_updated || raw.updated_at || new Date().toISOString(),
    reviewReason: raw.review_reason || "Camera can't confirm if this space is occupied.",
  };
}

function normalizeLocation(loc) {
  if (!loc) return null;
  const photos = Array.isArray(loc.photos)
    ? loc.photos.map((p) => ({
        id: p.id,
        name: p.filename || p.name || 'photo.jpg',
        dataUrl: ownerApi.getPhotoUrl(p.url || p.dataUrl),
        url: ownerApi.getPhotoUrl(p.url || p.dataUrl),
      }))
    : [];

  return {
    id: loc.lot_id || loc.id || 'LOT_001',
    name: loc.name || 'Parking Facility',
    address: loc.address || '',
    googleMapsUrl: loc.google_maps_url || '',
    totalSpots: loc.total_slots ?? 0,
    availableSpots: loc.available_slots ?? 0,
    occupiedSpots: loc.occupied_slots ?? 0,
    uncertainSpots: loc.uncertain_slots ?? 0,
    isRegistered: Boolean(loc.is_registered),
    photos,
  };
}

export function OwnerProvider({ children }) {
  const [owner, setOwner] = useState(null);
  const [loadingSession, setLoadingSession] = useState(true);
  const [needsRegistration, setNeedsRegistration] = useState(false);

  const [registeredLocations, setRegisteredLocations] = useState([]);
  const [activeFacilityId, setActiveFacilityId] = useState('LOT_001');

  const [darkMode, setDarkMode] = useState(() => localStorage.getItem('parkit_owner_dark') === 'true');

  const [spaces, setSpaces] = useState([]);
  const [frameResolution] = useState([1280, 720]);
  const [activeBookingsCount, setActiveBookingsCount] = useState(0);
  const [todaysRevenue, setTodaysRevenue] = useState('0.00');
  const [backendStats, setBackendStats] = useState(null);

  const [cameraStatus, setCameraStatus] = useState({
    connected: false,
    cameraId: 'CAM_01',
    name: 'Camera 01',
    lastUpdated: null,
    errorMessage: null,
  });
  const [wsStatus, setWsStatus] = useState('disconnected');
  const [recentActivity, setRecentActivity] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [loadingDashboard, setLoadingDashboard] = useState(false);
  const [dashboardError, setDashboardError] = useState('');

  const [toast, setToast] = useState(null);
  const toastTimerRef = useRef(null);
  const wsRef = useRef(null);
  const reconnectTimerRef = useRef(null);

  useEffect(() => {
    const root = document.documentElement;
    if (darkMode) root.classList.add('dark');
    else root.classList.remove('dark');
    localStorage.setItem('parkit_owner_dark', String(darkMode));
  }, [darkMode]);

  const showToast = useCallback((message, type = 'info') => {
    if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
    setToast({ message, type, id: Date.now() });
    toastTimerRef.current = setTimeout(() => setToast(null), 4000);
  }, []);

  const handleUnauthorized = useCallback(() => {
    setOwner(null);
    setNeedsRegistration(false);
    setRegisteredLocations([]);
    setSpaces([]);
    setNotifications([]);
    setRecentActivity([]);
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
  }, []);

  // Restore HTTP-only cookie session on mount / page refresh
  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const sess = await ownerApi.getSession();
        if (!active) return;
        if (sess?.authenticated) {
          setOwner({ name: sess.username, username: sess.username });
          setNeedsRegistration(!sess.registration_completed);
        }
      } catch {
        if (active) setOwner(null);
      } finally {
        if (active) setLoadingSession(false);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  const refreshLocation = useCallback(async () => {
    try {
      const loc = await ownerApi.getLocationDetails(activeFacilityId);
      const normalized = normalizeLocation(loc);
      if (normalized) {
        setRegisteredLocations([normalized]);
        setActiveFacilityId(normalized.id);
      }
    } catch (err) {
      if (err.status === 401) handleUnauthorized();
    }
  }, [activeFacilityId, handleUnauthorized]);

  const refreshDashboard = useCallback(async () => {
    if (!owner || needsRegistration) return;
    setLoadingDashboard(true);
    setDashboardError('');
    try {
      const [dash, loc] = await Promise.all([
        ownerApi.getDashboard(activeFacilityId),
        ownerApi.getLocationDetails(activeFacilityId).catch(() => null),
      ]);

      if (Array.isArray(dash.spaces)) {
        setSpaces(dash.spaces.map(normalizeSpace));
      }
      if (dash.metrics) {
        setBackendStats(dash.metrics);
        setActiveBookingsCount(dash.metrics.active_parking_sessions ?? 0);
        setTodaysRevenue(dash.metrics.todays_revenue ?? '0.00');
      }
      if (dash.camera) {
        setCameraStatus({
          connected: Boolean(dash.camera.connected),
          cameraId: dash.camera.camera_id || 'CAM_01',
          name: dash.camera.camera_id || 'Camera 01',
          lastUpdated: dash.camera.last_frame_timestamp || null,
          errorMessage: dash.camera.error_message || null,
        });
      }
      if (Array.isArray(dash.unresolved_notifications)) {
        setNotifications(
          dash.unresolved_notifications.map((n) => ({
            id: n.id,
            title: `Space ${n.slot_id} needs verification`,
            detail: n.message,
            spaceId: n.slot_id,
            confidence: n.confidence,
            snapshotRef: n.snapshot_ref,
            read: n.status === 'RESOLVED',
            time: n.created_at,
          }))
        );
      }
      if (Array.isArray(dash.recent_activity)) {
        setRecentActivity(
          dash.recent_activity.map((a) => ({
            id: a.id,
            text: a.description,
            kind: a.activity_type,
            actor: a.actor,
            time: a.timestamp,
          }))
        );
      }
      if (loc) {
        const normLoc = normalizeLocation(loc);
        if (normLoc) setRegisteredLocations([normLoc]);
      } else if (dash.lot) {
        const normLoc = normalizeLocation({ ...dash.lot, total_slots: dash.metrics?.total_parking_spots ?? 0 });
        if (normLoc) setRegisteredLocations([normLoc]);
      }
    } catch (err) {
      if (err.status === 401) {
        handleUnauthorized();
      } else {
        setDashboardError(err.message || 'Unable to connect to backend server.');
      }
    } finally {
      setLoadingDashboard(false);
    }
  }, [owner, needsRegistration, activeFacilityId, handleUnauthorized]);

  // Load dashboard & connect authenticated WebSocket (/ws/admin)
  useEffect(() => {
    if (!owner || needsRegistration) return;

    refreshDashboard();

    let stopped = false;
    let attempt = 0;

    const connect = () => {
      if (stopped) return;
      setWsStatus(attempt > 0 ? 'reconnecting' : 'connecting');

      const ws = ownerApi.connectAdminWebSocket({
        onOpen: () => {
          attempt = 0;
          setWsStatus('connected');
        },
        onMessage: (msg) => {
          if (msg?.event) {
            refreshDashboard();
          }
        },
        onError: () => {
          setWsStatus('reconnecting');
        },
        onClose: (ev) => {
          if (stopped) return;
          if (ev?.code === 1008) {
            handleUnauthorized();
            return;
          }
          setWsStatus('reconnecting');
          const delay = Math.min(10000, 1000 * Math.pow(1.5, attempt));
          attempt += 1;
          reconnectTimerRef.current = setTimeout(connect, delay);
        },
      });
      wsRef.current = ws;
    };

    connect();

    return () => {
      stopped = true;
      if (reconnectTimerRef.current) clearTimeout(reconnectTimerRef.current);
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
    };
  }, [owner, needsRegistration, refreshDashboard, handleUnauthorized]);

  const login = async (username, password) => {
    const res = await ownerApi.login(username, password);
    setOwner({ name: res.username, username: res.username });
    setNeedsRegistration(!res.registration_completed);
    showToast('Signed in successfully.', 'success');
    return res;
  };

  const logout = async () => {
    try {
      await ownerApi.logout();
    } catch {
      // ignore network error on logout
    }
    handleUnauthorized();
    showToast('Logged out.', 'info');
  };

  const registerLocation = async (locData) => {
    const created = await ownerApi.registerLocation({
      name: locData.name,
      address: locData.address,
      googleMapsUrl: locData.googleMapsUrl,
      totalSpots: locData.totalSpots,
    });

    if (Array.isArray(locData.rawFiles) && locData.rawFiles.length > 0) {
      await ownerApi.uploadLocationPhotos(locData.rawFiles, created.lot_id);
    }

    const latest = await ownerApi.getLocationDetails(created.lot_id);
    const norm = normalizeLocation(latest);
    if (norm) {
      setRegisteredLocations([norm]);
      setActiveFacilityId(norm.id);
    }
    setNeedsRegistration(false);
    showToast(`Registered ${locData.name}.`, 'success');
    return norm;
  };

  const updateRegisteredLocation = async (locId, updates) => {
    await ownerApi.updateLocationDetails(
      {
        name: updates.name,
        address: updates.address,
        googleMapsUrl: updates.googleMapsUrl,
        totalSpots: updates.totalSpots,
      },
      locId
    );

    if (Array.isArray(updates.newFiles) && updates.newFiles.length > 0) {
      await ownerApi.uploadLocationPhotos(updates.newFiles, locId);
    }
    if (Array.isArray(updates.removedPhotoIds)) {
      for (const pid of updates.removedPhotoIds) {
        await ownerApi.deleteLocationPhoto(pid);
      }
    }

    await refreshLocation();
    await refreshDashboard();
    showToast('Location details updated.', 'success');
  };

  const updateSpaceControl = async (spaceId, action) => {
    await ownerApi.updateSpaceControl(activeFacilityId, spaceId, action);
    await refreshDashboard();
    showToast(`Updated ${spaceId}.`, 'success');
  };

  const reviewSpace = async (spaceId, decision) => {
    const mapped =
      decision === 'APPROVE_AVAILABLE'
        ? 'EMPTY'
        : decision === 'MARK_OCCUPIED'
        ? 'OCCUPIED'
        : 'EMPTY';

    const openNotif = notifications.find((n) => n.spaceId === spaceId && !n.read);
    if (openNotif) {
      await ownerApi.actOnNotification(openNotif.id, mapped);
    } else {
      await ownerApi.confirmSpaceStatus(activeFacilityId, spaceId, mapped);
    }
    await refreshDashboard();
    showToast(`Marked ${spaceId} as ${mapped}.`, 'success');
  };

  const startCamera = async () => {
    const res = await ownerApi.startCamera();
    await refreshDashboard();
    showToast(res.message || 'Camera initialized.', 'success');
    return res;
  };

  const markNotificationRead = (id) => {
    setNotifications((prev) => prev.map((n) => (n.id === id ? { ...n, read: true } : n)));
  };

  const markAllNotificationsRead = () => {
    setNotifications((prev) => prev.map((n) => ({ ...n, read: true })));
  };

  const stats = {
    total: backendStats?.total_parking_spots ?? spaces.length,
    available: backendStats?.available_spots ?? spaces.filter((s) => s.physicalStatus === 'available').length,
    occupied: backendStats?.occupied_spots ?? spaces.filter((s) => s.physicalStatus === 'occupied').length,
    needsReview: backendStats?.uncertain_spots ?? spaces.filter((s) => s.physicalStatus === 'review').length,
    activeBookings: backendStats?.active_parking_sessions ?? activeBookingsCount,
    todaysRevenue: backendStats?.todays_revenue ?? todaysRevenue,
  };

  const activeLocation = registeredLocations.find((l) => l.id === activeFacilityId) || registeredLocations[0] || null;
  const unreadCount = notifications.filter((n) => !n.read).length;

  return (
    <OwnerContext.Provider
      value={{
        owner,
        loadingSession,
        isAuthenticated: Boolean(owner),
        needsRegistration,
        registeredLocations,
        facilities: registeredLocations,
        activeLocation,
        activeFacility: activeLocation,
        activeFacilityId,
        setActiveFacilityId,
        darkMode,
        setDarkMode,
        spaces,
        stats,
        frameResolution,
        activeBookingsCount,
        todaysRevenue,
        cameraStatus,
        wsStatus,
        recentActivity,
        notifications,
        unreadCount,
        markNotificationRead,
        markAllNotificationsRead,
        markNotificationsRead: markAllNotificationsRead,
        loadingDashboard,
        dashboardError,
        toast,
        showToast,
        login,
        logout,
        registerLocation,
        updateRegisteredLocation,
        updateSpaceControl,
        reviewSpace,
        startCamera,
        refreshDashboard,
        refreshLocation,
      }}
    >
      {children}
    </OwnerContext.Provider>
  );
}

export function useOwner() {
  const ctx = useContext(OwnerContext);
  if (!ctx) throw new Error('useOwner must be used inside OwnerProvider');
  return ctx;
}

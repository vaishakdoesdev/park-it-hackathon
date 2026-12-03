import React, { createContext, useContext, useState, useEffect, useCallback, useRef } from 'react';
import { ownerApi } from '../services/ownerApi';

const OwnerContext = createContext(null);

function getOwnerLocationsStorageKey(email) {
  if (!email) return null;
  return `parkit_owner_locations_${email.trim().toLowerCase()}`;
}

function loadOwnerLocations(email) {
  const key = getOwnerLocationsStorageKey(email);
  if (!key) return [];
  try {
    const raw = localStorage.getItem(key);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function saveOwnerLocations(email, locations) {
  const key = getOwnerLocationsStorageKey(email);
  if (!key) return;
  localStorage.setItem(key, JSON.stringify(locations));
}

/**
 * Normalize backend slot records so physical occupancy (camera) and
 * booking availability (open / stopped / reserved / booked) stay separate.
 */
function normalizeSpace(raw, lotSlotMeta = {}) {
  const id = raw.slot_id || raw.space_id || raw.id;
  const rawOccupancy = (raw.physical_occupancy || raw.occupancy_status || raw.status || 'UNKNOWN').toUpperCase();

  let physicalStatus = 'available';
  if (rawOccupancy === 'OCCUPIED' || rawOccupancy === 'RED') physicalStatus = 'occupied';
  else if (rawOccupancy === 'UNCERTAIN' || rawOccupancy === 'YELLOW' || rawOccupancy === 'NEEDS_REVIEW') physicalStatus = 'review';
  else if (rawOccupancy === 'EMPTY' || rawOccupancy === 'AVAILABLE' || rawOccupancy === 'GREEN') physicalStatus = 'available';
  else if (rawOccupancy === 'UNKNOWN') physicalStatus = 'unknown';

  let bookingState = 'open';
  if (raw.booking_state) {
    bookingState = raw.booking_state.toLowerCase();
  } else if (raw.is_reserved_by_owner || raw.owner_reserved) {
    bookingState = 'reserved';
  } else if (raw.bookings_stopped || raw.booking_enabled === false) {
    bookingState = 'stopped';
  } else if (raw.is_booked || raw.active_booking_id) {
    bookingState = 'booked';
  }

  return {
    id,
    row: raw.row || (String(id).startsWith('P') ? 'A' : String(id).charAt(0)),
    physicalStatus,
    bookingState,
    confidence: typeof raw.confidence === 'number' ? raw.confidence : null,
    changeScore: typeof raw.change_score === 'number' ? raw.change_score : null,
    points: raw.points || lotSlotMeta.points || null,
    updatedAt: raw.updated_at || raw.timestamp || new Date().toISOString(),
    reviewReason: raw.review_reason || "Camera can't confirm if this space is occupied.",
  };
}

export function OwnerProvider({ children }) {
  // Authentication state
  const [owner, setOwner] = useState(() => {
    try {
      const saved = localStorage.getItem('parkit_owner_user');
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });
  const [token, setToken] = useState(() => localStorage.getItem('parkit_owner_token') || null);

  // Per-owner registered parking locations (persisted across logout/login)
  const [registeredLocations, setRegisteredLocations] = useState(() => {
    try {
      const savedOwner = localStorage.getItem('parkit_owner_user');
      const parsedOwner = savedOwner ? JSON.parse(savedOwner) : null;
      return parsedOwner?.email ? loadOwnerLocations(parsedOwner.email) : [];
    } catch {
      return [];
    }
  });

  const [activeFacilityId, setActiveFacilityId] = useState(
    () => localStorage.getItem('parkit_owner_active_lot') || 'LOT_001'
  );

  // Dark mode (light mode default per UI/UX Style Guide)
  const [darkMode, setDarkMode] = useState(() => localStorage.getItem('parkit_owner_dark') === 'true');

  // Live telemetry state (populated from backend / standalone API)
  const [spaces, setSpaces] = useState([]);
  const [frameResolution, setFrameResolution] = useState([1280, 720]);
  const [activeBookingsCount, setActiveBookingsCount] = useState(0);
  const [cameraStatus, setCameraStatus] = useState({
    connected: false,
    cameraId: 'CAM_01',
    name: 'Camera 01',
    lastUpdated: null,
  });
  const [wsStatus, setWsStatus] = useState('connecting');
  const [recentActivity, setRecentActivity] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [loadingDashboard, setLoadingDashboard] = useState(false);

  // UI state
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

  const pushActivity = useCallback((text, kind = 'info') => {
    setRecentActivity((prev) => [
      { id: `${Date.now()}-${Math.random()}`, text, kind, time: new Date().toISOString() },
      ...prev.slice(0, 19),
    ]);
  }, []);

  const pushNotification = useCallback((title, detail, spaceId = null) => {
    setNotifications((prev) => [
      { id: `${Date.now()}-${Math.random()}`, title, detail, spaceId, read: false, time: new Date().toISOString() },
      ...prev.slice(0, 24),
    ]);
  }, []);

  const fetchDashboardData = useCallback(async () => {
    if (!token) return;
    setLoadingDashboard(true);
    try {
      const data = await ownerApi.getOwnerDashboard(activeFacilityId);
      if (data._adapted) {
        const slotMetaMap = {};
        (data.lotDetails?.slots || []).forEach((s) => {
          slotMetaMap[s.slot_id || s.id] = s;
        });
        if (data.lotDetails?.frame_resolution) {
          setFrameResolution(data.lotDetails.frame_resolution);
        }

        const rawSlots = data.availability?.slots || data.detections?.slots || data.lotDetails?.slots || [];
        const normalized = rawSlots.map((s) => normalizeSpace(s, slotMetaMap[s.slot_id || s.id]));
        setSpaces(normalized);

        const cam = data.camera || {};
        setCameraStatus({
          connected: Boolean(cam.camera_connected ?? cam.connected ?? cam.status === 'ONLINE'),
          cameraId: cam.camera_id || 'CAM_01',
          name: cam.camera_name || 'Camera 01',
          lastUpdated: cam.timestamp || new Date().toISOString(),
        });
        setActiveBookingsCount(data.availability?.active_bookings ?? 0);
      } else {
        if (data.frame_resolution) setFrameResolution(data.frame_resolution);
        setSpaces((data.spaces || data.slots || []).map((s) => normalizeSpace(s)));
        setActiveBookingsCount(data.active_bookings ?? 0);
        setCameraStatus({
          connected: Boolean(data.camera?.connected),
          cameraId: data.camera?.camera_id || 'CAM_01',
          name: data.camera?.name || 'Camera 01',
          lastUpdated: data.camera?.last_updated || new Date().toISOString(),
        });
        if (Array.isArray(data.recent_activity)) {
          setRecentActivity(data.recent_activity);
        }
      }
    } catch (err) {
      if (err.status === 401) {
        setOwner(null);
        setToken(null);
        localStorage.removeItem('parkit_owner_token');
        localStorage.removeItem('parkit_owner_user');
      }
    } finally {
      setLoadingDashboard(false);
    }
  }, [activeFacilityId, token]);

  useEffect(() => {
    if (!token || !activeFacilityId) return;

    let isUnmounted = false;

    const connect = () => {
      if (isUnmounted) return;
      setWsStatus((prev) => (prev === 'connected' ? 'connected' : 'reconnecting'));

      const ws = ownerApi.connectWebSocket(activeFacilityId, {
        onOpen: () => {
          if (!isUnmounted) setWsStatus('connected');
        },
        onMessage: (msg) => {
          if (isUnmounted) return;
          const eventType = msg.event || msg.type;

          if (Array.isArray(msg.slots)) {
            setSpaces((prev) => {
              const prevMap = Object.fromEntries(prev.map((p) => [p.id, p]));
              return msg.slots.map((raw) => {
                const next = normalizeSpace(raw, prevMap[raw.slot_id || raw.id] || {});
                const old = prevMap[next.id];
                if (old && old.physicalStatus !== 'review' && next.physicalStatus === 'review') {
                  showToast(`${next.id} needs your review.`, 'warning');
                  pushNotification(`${next.id} needs review`, "Camera can't confirm if this space is occupied.", next.id);
                  pushActivity(`${next.id} needs review`, 'warning');
                }
                return next;
              });
            });
          }

          if (eventType === 'camera_status_updated' && msg.camera) {
            setCameraStatus((prev) => ({
              ...prev,
              connected: Boolean(msg.camera.connected),
              lastUpdated: msg.timestamp || new Date().toISOString(),
            }));
          }

          if (eventType === 'booking_created') {
            setActiveBookingsCount((c) => c + 1);
            pushActivity(`New booking for ${msg.space_id || 'a space'}`, 'info');
            pushNotification('New booking', `Space ${msg.space_id || ''} was booked.`, msg.space_id);
          }

          if (eventType === 'payment_successful') {
            pushActivity(`Payment received ${msg.amount_formatted || ''}`.trim(), 'success');
          }

          if (eventType === 'driver_checked_in') {
            pushActivity(`Driver checked in at ${msg.space_id || 'lot'}`, 'info');
          }

          if (eventType === 'space_review_required' && msg.space_id) {
            showToast(`${msg.space_id} needs your review.`, 'warning');
            pushNotification(`${msg.space_id} needs review`, "Camera can't confirm occupancy.", msg.space_id);
          }

          if (msg.timestamp || msg.updated_at) {
            setCameraStatus((prev) => ({
              ...prev,
              lastUpdated: msg.timestamp || msg.updated_at,
            }));
          }
        },
        onClose: () => {
          if (isUnmounted) return;
          setWsStatus('reconnecting');
          reconnectTimerRef.current = setTimeout(connect, 3000);
        },
        onError: () => {
          if (!isUnmounted) setWsStatus('reconnecting');
        },
      });

      wsRef.current = ws;
    };

    fetchDashboardData();
    connect();

    return () => {
      isUnmounted = true;
      if (reconnectTimerRef.current) clearTimeout(reconnectTimerRef.current);
      if (wsRef.current) wsRef.current.close();
    };
  }, [token, activeFacilityId, fetchDashboardData, showToast, pushActivity, pushNotification]);

  // Auth Actions
  const login = async (email, password) => {
    const res = await ownerApi.login(email, password);
    const nextToken = res.access_token || res.token;
    const nextOwner = res.owner || res.user || { name: email.split('@')[0], email };

    const savedLocations = loadOwnerLocations(nextOwner.email);

    setToken(nextToken);
    setOwner(nextOwner);
    setRegisteredLocations(savedLocations);

    if (savedLocations.length > 0) {
      const firstId = savedLocations[0].id;
      setActiveFacilityId(firstId);
      localStorage.setItem('parkit_owner_active_lot', firstId);
    }

    localStorage.setItem('parkit_owner_token', nextToken);
    localStorage.setItem('parkit_owner_user', JSON.stringify(nextOwner));
  };

  const logout = () => {
    if (wsRef.current) wsRef.current.close();
    setToken(null);
    setOwner(null);
    setRegisteredLocations([]);
    setSpaces([]);
    localStorage.removeItem('parkit_owner_token');
    localStorage.removeItem('parkit_owner_user');
  };

  // Location Registration & Editing (persisted per owner)
  const registerLocation = (locationInput) => {
    if (!owner?.email) return null;
    const now = new Date().toISOString();
    const newLoc = {
      id: `LOC_${Date.now()}`,
      ownerEmail: owner.email.trim().toLowerCase(),
      name: locationInput.name.trim(),
      address: locationInput.address.trim(),
      googleMapsUrl: locationInput.googleMapsUrl.trim(),
      totalSpots: Number(locationInput.totalSpots),
      availableSpots: Number(locationInput.availableSpots),
      notes: (locationInput.notes || '').trim(),
      photos: locationInput.photos || [],
      createdAt: now,
      updatedAt: now,
    };

    const nextList = [...registeredLocations, newLoc];
    setRegisteredLocations(nextList);
    saveOwnerLocations(owner.email, nextList);

    setActiveFacilityId(newLoc.id);
    localStorage.setItem('parkit_owner_active_lot', newLoc.id);
    showToast(`${newLoc.name} registered successfully.`, 'success');
    return newLoc;
  };

  const updateRegisteredLocation = (locationId, updatedInput) => {
    if (!owner?.email) return;
    const nextList = registeredLocations.map((loc) => {
      if (loc.id !== locationId) return loc;
      return {
        ...loc,
        name: updatedInput.name.trim(),
        address: updatedInput.address.trim(),
        googleMapsUrl: updatedInput.googleMapsUrl.trim(),
        totalSpots: Number(updatedInput.totalSpots),
        availableSpots: Number(updatedInput.availableSpots),
        notes: (updatedInput.notes || '').trim(),
        photos: updatedInput.photos || [],
        updatedAt: new Date().toISOString(),
      };
    });

    setRegisteredLocations(nextList);
    saveOwnerLocations(owner.email, nextList);
    showToast(`${updatedInput.name.trim()} updated.`, 'success');
  };

  const reviewSpace = async (spaceId, decision) => {
    await ownerApi.submitSpaceReview(activeFacilityId, spaceId, decision);

    setSpaces((prev) =>
      prev.map((s) => {
        if (s.id !== spaceId) return s;
        if (decision === 'APPROVE_AVAILABLE') {
          return { ...s, physicalStatus: 'available', updatedAt: new Date().toISOString() };
        }
        if (decision === 'MARK_OCCUPIED') {
          return { ...s, physicalStatus: 'occupied', updatedAt: new Date().toISOString() };
        }
        return { ...s, physicalStatus: 'review', updatedAt: new Date().toISOString() };
      })
    );

    if (decision === 'APPROVE_AVAILABLE') {
      showToast(`${spaceId} is now available in the Driver App.`, 'success');
      pushActivity(`${spaceId} approved as available`, 'success');
    } else if (decision === 'MARK_OCCUPIED') {
      showToast(`${spaceId} marked as occupied.`, 'info');
      pushActivity(`${spaceId} marked as occupied`, 'error');
    } else {
      showToast(`${spaceId} kept under review.`, 'warning');
    }
  };

  const updateSpaceControl = async (spaceId, action) => {
    await ownerApi.updateSpaceControl(activeFacilityId, spaceId, action);

    setSpaces((prev) =>
      prev.map((s) => {
        if (s.id !== spaceId) return s;
        if (action === 'stop_bookings') return { ...s, bookingState: 'stopped' };
        if (action === 'resume_bookings') return { ...s, bookingState: 'open' };
        if (action === 'reserve') return { ...s, bookingState: 'reserved' };
        if (action === 'release') return { ...s, bookingState: 'open' };
        return s;
      })
    );

    const messages = {
      stop_bookings: `Public bookings paused for ${spaceId}.`,
      resume_bookings: `Public bookings resumed for ${spaceId}.`,
      reserve: `${spaceId} is now reserved for owner use.`,
      release: `Reservation released for ${spaceId}.`,
    };
    showToast(messages[action] || `Updated ${spaceId}.`, 'success');
    pushActivity(messages[action] || `Updated ${spaceId}`, 'info');
  };

  const markNotificationsRead = () => {
    setNotifications((prev) => prev.map((n) => ({ ...n, read: true })));
  };

  const facilities = registeredLocations;
  const activeFacility =
    facilities.find((f) => f.id === activeFacilityId) ||
    facilities[0] || {
      id: activeFacilityId,
      name: 'Parking Facility',
    };

  const stats = {
    total: spaces.length,
    available: spaces.filter((s) => s.physicalStatus === 'available' && s.bookingState === 'open').length,
    occupied: spaces.filter((s) => s.physicalStatus === 'occupied').length,
    needsReview: spaces.filter((s) => s.physicalStatus === 'review').length,
    activeBookings: activeBookingsCount || spaces.filter((s) => s.bookingState === 'booked').length,
  };

  const isAuthenticated = Boolean(token && owner);
  const needsRegistration = isAuthenticated && registeredLocations.length === 0;

  return (
    <OwnerContext.Provider
      value={{
        owner,
        token,
        isAuthenticated,
        needsRegistration,
        registeredLocations,
        facilities,
        activeFacility,
        activeFacilityId,
        setActiveFacilityId,
        darkMode,
        setDarkMode,
        spaces,
        frameResolution,
        stats,
        cameraStatus,
        wsStatus,
        recentActivity,
        notifications,
        loadingDashboard,
        toast,
        showToast,
        login,
        logout,
        registerLocation,
        updateRegisteredLocation,
        reviewSpace,
        updateSpaceControl,
        markNotificationsRead,
        refreshDashboard: fetchDashboardData,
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

import { createContext, useContext, useState, useEffect } from 'react';
import { DEFAULT_USER_LOCATION } from '../utils/locationData';
import { DEMO_SESSIONS, DEMO_PAYMENTS } from '../services/mockData';

const AuthContext = createContext();

// Five demo driver profiles for manual prototype testing (no vehicle fields)
export const FIVE_DEMO_DRIVERS = [
  {
    id: 'usr_anusha_01',
    name: 'Anusha',
    email: 'anusha.driver@parkit.in',
    phone: '+91 98450 48210',
    avatar: 'https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=150&auto=format&fit=crop&q=80',
    location: { country: 'India', state: 'Karnataka', district: 'Mysore (Mysuru)', locality: 'Vijayanagar' },
    joinedDate: '2025-01-10',
  },
  {
    id: 'usr_vismaya_02',
    name: 'Vismaya',
    email: 'vismaya.driver@parkit.in',
    phone: '+91 98451 73160',
    avatar: 'https://images.unsplash.com/photo-1517841905240-472988babdf9?w=150&auto=format&fit=crop&q=80',
    location: { country: 'India', state: 'Karnataka', district: 'Mysore (Mysuru)', locality: 'Jayalakshmipuram' },
    joinedDate: '2025-01-14',
  },
  {
    id: 'usr_vaishakh_03',
    name: 'Vaishakh',
    email: 'vaishakh.driver@parkit.in',
    phone: '+91 98452 92540',
    avatar: 'https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=150&auto=format&fit=crop&q=80',
    location: { country: 'India', state: 'Karnataka', district: 'Mysore (Mysuru)', locality: 'Gokulam' },
    joinedDate: '2025-01-20',
  },
  {
    id: 'usr_tarun_04',
    name: 'Tarun',
    email: 'tarun.driver@parkit.in',
    phone: '+91 98453 61830',
    avatar: 'https://images.unsplash.com/photo-1500648767791-00dcc994a43e?w=150&auto=format&fit=crop&q=80',
    location: { country: 'India', state: 'Karnataka', district: 'Mysore (Mysuru)', locality: 'Hebbal' },
    joinedDate: '2025-02-01',
  },
  {
    id: 'usr_deepak_05',
    name: 'Deepak',
    email: 'deepak.driver@parkit.in',
    phone: '+91 98454 30720',
    avatar: 'https://images.unsplash.com/photo-1472099645785-5658abf4ff4e?w=150&auto=format&fit=crop&q=80',
    location: { country: 'India', state: 'Karnataka', district: 'Mysore (Mysuru)', locality: 'Kuvempunagar' },
    joinedDate: '2025-02-05',
  },
];

function sanitizeUser(rawUser) {
  if (!rawUser || typeof rawUser !== 'object') return null;
  const cleaned = { ...rawUser };
  delete cleaned.primaryVehicle;
  delete cleaned.plate;
  delete cleaned.vehicleType;
  return cleaned;
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      localStorage.removeItem('parkit_user_vehicles');
      const saved = localStorage.getItem('parkit_driver_user');
      return saved ? sanitizeUser(JSON.parse(saved)) : null;
    } catch {
      return null;
    }
  });

  const [isAuthenticated, setIsAuthenticated] = useState(() => {
    return localStorage.getItem('parkit_driver_user') !== null;
  });

  const [hasLocationPermission, setHasLocationPermission] = useState(() => {
    return localStorage.getItem('parkit_location_configured') === 'true';
  });

  const [currentLocation, setCurrentLocation] = useState(() => {
    try {
      const saved = localStorage.getItem('parkit_current_location');
      return saved ? JSON.parse(saved) : DEFAULT_USER_LOCATION;
    } catch {
      return DEFAULT_USER_LOCATION;
    }
  });

  const [isSampleMode, setIsSampleMode] = useState(() => {
    return localStorage.getItem('parkit_sample_mode') === 'true';
  });

  const [sampleProfile, setSampleProfile] = useState(() => {
    const profId = localStorage.getItem('parkit_sample_profile_id');
    return profId ? FIVE_DEMO_DRIVERS.find((d) => d.id === profId) || null : null;
  });

  useEffect(() => {
    if (user) {
      localStorage.setItem('parkit_driver_user', JSON.stringify(sanitizeUser(user)));
      setIsAuthenticated(true);
    } else {
      localStorage.removeItem('parkit_driver_user');
      localStorage.removeItem('parkit_auth_token');
      setIsAuthenticated(false);
    }
  }, [user]);

  useEffect(() => {
    if (currentLocation) {
      localStorage.setItem('parkit_current_location', JSON.stringify(currentLocation));
    }
  }, [currentLocation]);

  const login = async (email) => {
    const existingUser = user || {
      id: 'driver_' + Date.now().toString(36),
      name: email.split('@')[0].replace(/[._]/g, ' ').replace(/\b\w/g, (l) => l.toUpperCase()),
      email,
      phone: '+91 98000 00000',
      joinedDate: new Date().toISOString().split('T')[0],
      avatar: null,
    };

    const sanitized = sanitizeUser(existingUser);
    setUser(sanitized);
    setIsAuthenticated(true);
    localStorage.setItem('parkit_auth_token', 'token_' + sanitized.id);
    return sanitized;
  };

  const loginWithGoogle = (backendUser, token) => {
    const sanitized = sanitizeUser(backendUser);
    setUser(sanitized);
    setIsAuthenticated(true);
    localStorage.setItem('parkit_driver_user', JSON.stringify(sanitized));
    if (token) {
      localStorage.setItem('parkit_auth_token', token);
    }
    if (sanitized?.location) {
      setCurrentLocation(sanitized.location);
      localStorage.setItem('parkit_current_location', JSON.stringify(sanitized.location));
      localStorage.setItem('parkit_location_configured', 'true');
      setHasLocationPermission(true);
    }
    return sanitized;
  };

  const register = async ({ name, email, phone, location }) => {
    const newUser = {
      id: 'driver_' + Date.now().toString(36),
      name,
      email,
      phone,
      joinedDate: new Date().toISOString().split('T')[0],
      location: location || DEFAULT_USER_LOCATION,
      avatar: null,
    };

    setUser(newUser);
    if (location) {
      setCurrentLocation(location);
    }
    setHasLocationPermission(false);
    localStorage.removeItem('parkit_location_configured');
    setIsAuthenticated(true);
    localStorage.setItem('parkit_auth_token', 'token_' + newUser.id);
    return newUser;
  };

  const updateProfile = (updatedFields) => {
    setUser((prev) => {
      const updated = sanitizeUser({ ...prev, ...updatedFields });
      localStorage.setItem('parkit_driver_user', JSON.stringify(updated));
      return updated;
    });
  };

  const updateLocation = (newLoc) => {
    setCurrentLocation(newLoc);
    setHasLocationPermission(true);
    localStorage.setItem('parkit_location_configured', 'true');
    localStorage.setItem('parkit_current_location', JSON.stringify(newLoc));
    if (user) {
      updateProfile({ location: newLoc });
    }
  };

  const loadSampleProfile = (profileId) => {
    const matched = FIVE_DEMO_DRIVERS.find((d) => d.id === profileId);
    if (!matched) return false;

    setIsSampleMode(true);
    setSampleProfile(matched);
    localStorage.setItem('parkit_sample_mode', 'true');
    localStorage.setItem('parkit_sample_profile_id', profileId);

    setUser(matched);
    updateLocation({
      ...matched.location,
      coordinates: { lat: 12.3051, lng: 76.6554 },
      isDetected: false,
    });

    const driverSessions = DEMO_SESSIONS.filter((s) => s.driverName === matched.name);
    localStorage.setItem(
      'parkit_user_sessions',
      JSON.stringify(driverSessions.length > 0 ? driverSessions : DEMO_SESSIONS.slice(0, 2))
    );

    const driverPayments = DEMO_PAYMENTS.filter((p) => p.driverName === matched.name);
    localStorage.setItem(
      'parkit_user_payments',
      JSON.stringify(driverPayments.length > 0 ? driverPayments : DEMO_PAYMENTS.slice(0, 2))
    );

    return true;
  };

  const resetSampleMode = () => {
    setIsSampleMode(false);
    setSampleProfile(null);
    localStorage.removeItem('parkit_sample_mode');
    localStorage.removeItem('parkit_sample_profile_id');
    localStorage.removeItem('parkit_user_vehicles');
    localStorage.removeItem('parkit_user_sessions');
    localStorage.removeItem('parkit_user_payments');

    const cleanUser = {
      id: 'driver_clean',
      name: 'Driver User',
      email: 'driver@parkit.in',
      phone: '+91 98450 00000',
      joinedDate: new Date().toISOString().split('T')[0],
      avatar: null,
      location: DEFAULT_USER_LOCATION,
    };
    setUser(cleanUser);
    setCurrentLocation(DEFAULT_USER_LOCATION);
  };

  const logout = () => {
    setUser(null);
    setIsAuthenticated(false);
    setIsSampleMode(false);
    setSampleProfile(null);
    localStorage.removeItem('parkit_driver_user');
    localStorage.removeItem('parkit_auth_token');
    localStorage.removeItem('parkit_sample_mode');
    localStorage.removeItem('parkit_sample_profile_id');
    localStorage.removeItem('parkit_location_configured');
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated,
        currentLocation,
        hasLocationPermission,
        isSampleMode,
        sampleProfile,
        login,
        loginWithGoogle,
        register,
        logout,
        updateProfile,
        updateLocation,
        loadSampleProfile,
        resetSampleMode,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}

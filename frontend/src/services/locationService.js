import apiClient, { IS_DEMO_MODE } from './api';
import { DEMO_LOCATIONS } from './mockData';
import { calculateDistanceKm } from '../utils/locationData';

function normalizeAndSort(list, lat, lng) {
  const normalized = (list || []).map((loc) => {
    const locLat = loc.lat ?? loc.coordinates?.lat ?? null;
    const locLng = loc.lng ?? loc.coordinates?.lng ?? null;
    const approxDistanceKm =
      lat && lng && locLat && locLng ? calculateDistanceKm(lat, lng, locLat, locLng) : null;
    return {
      ...loc,
      lat: locLat,
      lng: locLng,
      coordinates: loc.coordinates || (locLat && locLng ? { lat: locLat, lng: locLng } : null),
      approxDistanceKm,
    };
  });

  if (lat && lng) {
    normalized.sort((a, b) => {
      const da = a.approxDistanceKm ?? Number.POSITIVE_INFINITY;
      const db = b.approxDistanceKm ?? Number.POSITIVE_INFINITY;
      return da - db;
    });
  }
  return normalized;
}

export const locationService = {
  async getLocations() {
    if (typeof navigator !== 'undefined' && !navigator.onLine) {
      return { data: [], isLive: false, isSample: false, isOffline: true };
    }
    try {
      const response = await apiClient.get('/api/locations');
      return { data: normalizeAndSort(response.data), isLive: true };
    } catch (err) {
      const isSample = localStorage.getItem('parkit_sample_mode') === 'true';
      if (isSample || IS_DEMO_MODE) {
        return { data: normalizeAndSort(DEMO_LOCATIONS), isLive: false, isSample: true };
      }
      return { data: [], isLive: false, isSample: false };
    }
  },

  async getNearbyLocations(lat, lng, radius = 5000) {
    if (typeof navigator !== 'undefined' && !navigator.onLine) {
      return { data: [], isLive: false, isSample: false, isOffline: true };
    }
    try {
      const response = await apiClient.get(`/api/locations/nearby`, {
        params: { lat, lng, radius },
      });
      return { data: normalizeAndSort(response.data, lat, lng), isLive: true };
    } catch (err) {
      const isSample = localStorage.getItem('parkit_sample_mode') === 'true';
      if (isSample || IS_DEMO_MODE) {
        return { data: normalizeAndSort(DEMO_LOCATIONS, lat, lng), isLive: false, isSample: true };
      }
      return { data: [], isLive: false, isSample: false };
    }
  },

  async getLocationById(locationId, { allowDemoFallback = true } = {}) {
    if (typeof navigator !== 'undefined' && !navigator.onLine) {
      return { data: null, isLive: false, isSample: false, isOffline: true };
    }
    try {
      const response = await apiClient.get(`/api/locations/${locationId}`);
      return { data: normalizeAndSort([response.data])[0], isLive: true };
    } catch (err) {
      const isSample = localStorage.getItem('parkit_sample_mode') === 'true';
      if (isSample || (allowDemoFallback && IS_DEMO_MODE)) {
        const found = DEMO_LOCATIONS.find((l) => l.id === locationId);
        if (found) return { data: normalizeAndSort([found])[0], isLive: false, isSample: true };
      }
      return { data: null, isLive: false, isSample: false };
    }
  },

  async validateScannedLocation(locationId) {
    if (typeof navigator !== 'undefined' && !navigator.onLine) {
      return { data: null, isOffline: true };
    }
    return this.getLocationById(locationId, { allowDemoFallback: true });
  },
};

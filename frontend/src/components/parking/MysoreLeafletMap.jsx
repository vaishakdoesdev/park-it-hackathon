import { useEffect, useRef, useState } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { Crosshair, AlertTriangle, Play, Square } from 'lucide-react';
import { formatCurrency } from '../../utils/formatters';
import { getAvailabilityBadge, getEstimatedTravelTime } from '../../utils/locationData';
import { SLOT_STATUS } from '../../utils/constants';

const DEFAULT_CENTER = [12.3051, 76.6551];

const CAR_ICON_SVG = `
  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#FFFFFF" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
    <path d="M19 17h2c.6 0 1-.4 1-1v-3c0-.9-.7-1.7-1.5-1.9C18.7 10.6 16 10 16 10s-1.3-1.4-2.2-2.3c-.5-.4-1.1-.7-1.8-.7H5c-.6 0-1.1.4-1.4.9l-1.4 2.9A3.7 3.7 0 0 0 2 12v4c0 .6.4 1 1 1h2"/>
    <circle cx="7" cy="17" r="2"/>
    <path d="M9 17h6"/>
    <circle cx="17" cy="17" r="2"/>
  </svg>
`;

export default function MysoreLeafletMap({
  locations = [],
  userCoordinates,
  selectedLocation,
  onSelectLocation,
  onLocateUser,
  locating = false,
  height = '100%',
  rounded = false,
  previewDriveTrigger = 0,
  markerMode = 'free', // 'free' | 'price'
}) {
  const mapContainerRef = useRef(null);
  const mapInstanceRef = useRef(null);
  const markersRef = useRef([]);
  const userMarkerRef = useRef(null);
  const userCircleRef = useRef(null);
  const routeLineRef = useRef(null);
  const destPinRef = useRef(null);
  const animTimerRef = useRef(null);

  const [tileError, setTileError] = useState(false);
  const [routePoints, setRoutePoints] = useState([]);
  const [routeMode, setRouteMode] = useState(null); // 'osrm' | 'straight' | null
  const [isDriving, setIsDriving] = useState(false);

  // Initialize Leaflet Map once
  useEffect(() => {
    if (!mapContainerRef.current) return;

    if (mapInstanceRef.current) {
      mapInstanceRef.current.remove();
      mapInstanceRef.current = null;
    }
    if (mapContainerRef.current._leaflet_id) {
      delete mapContainerRef.current._leaflet_id;
    }

    const initialCenter =
      userCoordinates?.lat && userCoordinates?.lng
        ? [userCoordinates.lat, userCoordinates.lng]
        : selectedLocation?.lat && selectedLocation?.lng
        ? [selectedLocation.lat, selectedLocation.lng]
        : DEFAULT_CENTER;

    const map = L.map(mapContainerRef.current, {
      center: initialCenter,
      zoom: 13,
      scrollWheelZoom: true,
      zoomControl: true,
    });

    mapInstanceRef.current = map;

    const tileLayer = L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution:
        '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
      maxZoom: 19,
    });

    let errorCount = 0;
    tileLayer.on('tileerror', () => {
      errorCount += 1;
      if (errorCount >= 3) setTileError(true);
    });
    tileLayer.on('tileload', () => setTileError(false));
    tileLayer.addTo(map);

    const t1 = setTimeout(() => mapInstanceRef.current?.invalidateSize(), 60);
    const t2 = setTimeout(() => mapInstanceRef.current?.invalidateSize(), 260);

    let resizeObserver = null;
    if (typeof window !== 'undefined' && window.ResizeObserver && mapContainerRef.current) {
      resizeObserver = new ResizeObserver(() => {
        mapInstanceRef.current?.invalidateSize();
      });
      resizeObserver.observe(mapContainerRef.current);
    }

    const onResize = () => mapInstanceRef.current?.invalidateSize();
    window.addEventListener('resize', onResize);

    return () => {
      clearTimeout(t1);
      clearTimeout(t2);
      if (animTimerRef.current) clearInterval(animTimerRef.current);
      window.removeEventListener('resize', onResize);
      if (resizeObserver) resizeObserver.disconnect();
      if (mapInstanceRef.current) {
        mapInstanceRef.current.remove();
        mapInstanceRef.current = null;
      }
      if (mapContainerRef.current?._leaflet_id) {
        delete mapContainerRef.current._leaflet_id;
      }
    };
  }, []);

  // Draw User / Car marker + soft circle
  useEffect(() => {
    const map = mapInstanceRef.current;
    if (!map) return;

    if (userMarkerRef.current) userMarkerRef.current.remove();
    if (userCircleRef.current) userCircleRef.current.remove();

    if (userCoordinates?.lat && userCoordinates?.lng) {
      userCircleRef.current = L.circle([userCoordinates.lat, userCoordinates.lng], {
        radius: 300,
        color: '#1769D2',
        weight: 1,
        opacity: 0.35,
        fillColor: '#1769D2',
        fillOpacity: 0.14,
      }).addTo(map);

      const userHtml = selectedLocation
        ? `<div style="width:32px;height:32px;border-radius:999px;background:#1769D2;border:2.5px solid #FFFFFF;box-shadow:0 4px 12px rgba(47,128,237,0.45);display:flex;align-items:center;justify-content:center;">${CAR_ICON_SVG}</div>`
        : `<div style="width:16px;height:16px;border-radius:999px;background:#1769D2;border:3px solid #FFFFFF;box-shadow:0 2px 8px rgba(47,128,237,0.5);"></div>`;

      const userIcon = L.divIcon({
        className: 'user-position-marker',
        html: userHtml,
        iconSize: selectedLocation ? [32, 32] : [16, 16],
        iconAnchor: selectedLocation ? [16, 16] : [8, 8],
      });

      const userMarker = L.marker([userCoordinates.lat, userCoordinates.lng], {
        icon: userIcon,
        zIndexOffset: 150,
      }).addTo(map);

      userMarker.bindPopup(
        '<div style="font-family:inherit;font-size:11px;font-weight:700;color:#172B46;padding:2px 4px;">Starting point</div>'
      );
      userMarkerRef.current = userMarker;
    }
  }, [userCoordinates?.lat, userCoordinates?.lng, selectedLocation?.id]);

  // Draw Parking Markers (skip selected if P pin replaces it, or keep pill + P pin)
  useEffect(() => {
    const map = mapInstanceRef.current;
    if (!map) return;

    markersRef.current.forEach((m) => m.remove());
    markersRef.current = [];
    if (destPinRef.current) {
      destPinRef.current.remove();
      destPinRef.current = null;
    }

    if (!locations || locations.length === 0) return;

    locations.forEach((loc) => {
      const lat = loc?.lat ?? loc?.coordinates?.lat;
      const lng = loc?.lng ?? loc?.coordinates?.lng;
      if (!loc || !lat || !lng) return;

      const emptySlots = loc.slots?.filter((s) => s.status === SLOT_STATUS.EMPTY).length || 0;
      const totalSlots = loc.slots?.length || 0;
      const isSelected = selectedLocation?.id === loc.id;
      const badge = getAvailabilityBadge(emptySlots, totalSlots);

      if (isSelected) {
        // Bold "P" destination pin
        const pPinIcon = L.divIcon({
          className: 'parkit-p-pin',
          html: `
            <div style="display:flex;flex-direction:column;align-items:center;cursor:pointer;">
              <div style="
                width:36px;height:36px;border-radius:999px;
                background:#1769D2;color:#FFFFFF;
                border:3px solid #FFFFFF;
                box-shadow:0 6px 18px rgba(47,128,237,0.45);
                display:flex;align-items:center;justify-content:center;
                font-weight:900;font-size:15px;font-family:inherit;
              ">P</div>
              <div style="margin-top:2px;background:#172B46;color:#FFFFFF;font-size:10px;font-weight:700;padding:2px 7px;border-radius:999px;white-space:nowrap;box-shadow:0 2px 6px rgba(0,0,0,0.2);">
                ${emptySlots} free
              </div>
            </div>
          `,
          iconSize: [52, 56],
          iconAnchor: [26, 20],
        });

        const destPin = L.marker([lat, lng], {
          icon: pPinIcon,
          zIndexOffset: 140,
        }).addTo(map);
        destPin.on('click', () => onSelectLocation && onSelectLocation(loc));
        destPinRef.current = destPin;
        return;
      }

      const markerLabel =
        markerMode === 'price'
          ? formatCurrency(loc.hourlyRate)
          : `${emptySlots} free`;

      const pillIcon = L.divIcon({
        className: 'parkit-blue-marker',
        html: `
          <div style="
            background-color: #FFFFFF;
            color: #172B46;
            padding: 5px 10px;
            border-radius: 9999px;
            font-size: 11px;
            font-weight: 800;
            display: inline-flex;
            align-items: center;
            gap: 5px;
            border: 1.5px solid #1769D2;
            box-shadow: 0 4px 12px rgba(15, 37, 68, 0.16);
            white-space: nowrap;
            cursor: pointer;
          ">
            <span style="width: 8px; height: 8px; border-radius: 999px; background-color: ${badge.dotColor}; display: inline-block; flex-shrink: 0;"></span>
            <span style="font-variant-numeric: tabular-nums;">${markerLabel}</span>
          </div>
        `,
        iconSize: [78, 28],
        iconAnchor: [39, 14],
      });

      const marker = L.marker([lat, lng], {
        icon: pillIcon,
        zIndexOffset: 10,
      }).addTo(map);

      marker.on('click', () => {
        if (onSelectLocation) onSelectLocation(loc);
      });

      markersRef.current.push(marker);
    });
  }, [locations, selectedLocation?.id]);

  // Draw Route between userCoordinates and selectedLocation (OSRM demo with straight dashed fallback)
  useEffect(() => {
    const map = mapInstanceRef.current;
    if (!map) return;

    if (animTimerRef.current) {
      clearInterval(animTimerRef.current);
      animTimerRef.current = null;
      setIsDriving(false);
    }

    if (routeLineRef.current) {
      routeLineRef.current.remove();
      routeLineRef.current = null;
    }

    const destLat = selectedLocation?.lat ?? selectedLocation?.coordinates?.lat;
    const destLng = selectedLocation?.lng ?? selectedLocation?.coordinates?.lng;
    const startLat = userCoordinates?.lat;
    const startLng = userCoordinates?.lng;

    if (!selectedLocation || !destLat || !destLng) {
      setRoutePoints([]);
      setRouteMode(null);
      return;
    }

    if (!startLat || !startLng) {
      map.panTo([destLat, destLng], { animate: true, duration: 0.4 });
      setRoutePoints([]);
      setRouteMode(null);
      return;
    }

    let cancelled = false;
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 2500);

    const drawRoute = (coords, mode) => {
      if (cancelled || !mapInstanceRef.current) return;
      if (routeLineRef.current) {
        routeLineRef.current.remove();
      }

      const line = L.polyline(coords, {
        color: '#1769D2',
        weight: 4,
        opacity: 0.9,
        dashArray: mode === 'straight' ? '8 8' : undefined,
      }).addTo(mapInstanceRef.current);

      if (mode === 'straight') {
        line.bindTooltip('Route preview', { permanent: false, direction: 'center' });
      }

      routeLineRef.current = line;
      setRoutePoints(coords);
      setRouteMode(mode);

      const bounds = L.latLngBounds(coords);
      mapInstanceRef.current.fitBounds(bounds, {
        paddingTopLeft: [40, 50],
        paddingBottomRight: [40, 170],
        maxZoom: 15,
      });
    };

    if (typeof navigator !== 'undefined' && navigator.onLine) {
      fetch(
        `https://router.project-osrm.org/route/v1/driving/${startLng},${startLat};${destLng},${destLat}?overview=full&geometries=geojson`,
        { signal: controller.signal }
      )
        .then((r) => (r.ok ? r.json() : Promise.reject(new Error('OSRM failed'))))
        .then((data) => {
          clearTimeout(timeoutId);
          const geoCoords = data?.routes?.[0]?.geometry?.coordinates;
          if (Array.isArray(geoCoords) && geoCoords.length > 1) {
            const latLngs = geoCoords.map(([lng, lat]) => [lat, lng]);
            drawRoute(latLngs, 'osrm');
          } else {
            drawRoute(
              [
                [startLat, startLng],
                [destLat, destLng],
              ],
              'straight'
            );
          }
        })
        .catch(() => {
          clearTimeout(timeoutId);
          drawRoute(
            [
              [startLat, startLng],
              [destLat, destLng],
            ],
            'straight'
          );
        });
    } else {
      clearTimeout(timeoutId);
      drawRoute(
        [
          [startLat, startLng],
          [destLat, destLng],
        ],
        'straight'
      );
    }

    return () => {
      cancelled = true;
      clearTimeout(timeoutId);
      controller.abort();
    };
  }, [selectedLocation?.id, userCoordinates?.lat, userCoordinates?.lng]);

  // Preview Drive animation along routePoints
  const togglePreviewDrive = () => {
    if (isDriving) {
      if (animTimerRef.current) clearInterval(animTimerRef.current);
      animTimerRef.current = null;
      setIsDriving(false);
      if (userMarkerRef.current && userCoordinates?.lat && userCoordinates?.lng) {
        userMarkerRef.current.setLatLng([userCoordinates.lat, userCoordinates.lng]);
      }
      return;
    }

    if (!routePoints || routePoints.length < 2 || !userMarkerRef.current) return;

    // Subsample/interpolate into ~35 smooth steps
    const steps = [];
    const totalSteps = 35;
    for (let i = 0; i <= totalSteps; i++) {
      const t = i / totalSteps;
      const idxFloat = t * (routePoints.length - 1);
      const idx = Math.floor(idxFloat);
      const nextIdx = Math.min(idx + 1, routePoints.length - 1);
      const frac = idxFloat - idx;
      const lat = routePoints[idx][0] + (routePoints[nextIdx][0] - routePoints[idx][0]) * frac;
      const lng = routePoints[idx][1] + (routePoints[nextIdx][1] - routePoints[idx][1]) * frac;
      steps.push([lat, lng]);
    }

    setIsDriving(true);
    let stepIdx = 0;
    animTimerRef.current = setInterval(() => {
      if (!userMarkerRef.current || stepIdx >= steps.length) {
        clearInterval(animTimerRef.current);
        animTimerRef.current = null;
        setIsDriving(false);
        return;
      }
      userMarkerRef.current.setLatLng(steps[stepIdx]);
      stepIdx += 1;
    }, 90);
  };

  useEffect(() => {
    if (previewDriveTrigger > 0) {
      togglePreviewDrive();
    }
  }, [previewDriveTrigger]);

  const handleLocateClick = () => {
    if (onLocateUser) onLocateUser();
    if (mapInstanceRef.current && userCoordinates?.lat && userCoordinates?.lng) {
      mapInstanceRef.current.setView([userCoordinates.lat, userCoordinates.lng], 14, {
        animate: true,
      });
    }
  };

  return (
    <div
      className={`parkit-map-wrapper relative w-full overflow-hidden bg-[#EAF3FF] ${
        rounded ? 'rounded-2xl border border-[#D6E6FF]' : ''
      }`}
      style={{
        height,
        width: '100%',
        minHeight: '380px',
        position: 'relative',
        overflow: 'hidden',
        zIndex: 0,
        isolation: 'isolate',
      }}
    >
      <div
        ref={mapContainerRef}
        className="parkit-map-container"
        style={{
          height: '100%',
          width: '100%',
          position: 'relative',
          overflow: 'hidden',
          zIndex: 0,
        }}
      />

      {tileError && (
        <div className="absolute top-3 left-14 right-16 z-10 bg-white/95 backdrop-blur-xs border border-[#D6E6FF] rounded-xl px-3 py-2 text-xs text-[#172B46] shadow-md flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0" />
          <span>Map tiles failed to load. You can still browse and book locations below.</span>
        </div>
      )}

      {/* Route Preview Badge + Estimated Travel Time + Preview Drive Button */}
      {selectedLocation && routePoints.length >= 2 && (
        <div className="absolute top-3 left-14 z-10 flex flex-wrap items-center gap-2">
          <span className="px-3 py-1.5 rounded-full bg-white/95 border border-[#D6E6FF] shadow-sm text-[11px] font-bold text-[#172B46]">
            {getEstimatedTravelTime(selectedLocation.approxDistanceKm) ||
              (routeMode === 'osrm' ? 'Route preview (demo road)' : 'Route preview')}
          </span>
          <button
            type="button"
            onClick={togglePreviewDrive}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-[#1769D2] hover:bg-[#1456A0] text-white shadow-md text-[11px] font-bold transition-colors cursor-pointer"
          >
            {isDriving ? <Square className="w-3 h-3" /> : <Play className="w-3 h-3" />}
            <span>{isDriving ? 'Stop' : 'Preview drive'}</span>
          </button>
        </div>
      )}

      {/* Round Locate Me Button */}
      <button
        type="button"
        onClick={handleLocateClick}
        aria-label="Center on my location"
        title="Center on my location"
        className="absolute top-3 right-3 z-10 w-11 h-11 rounded-full bg-white hover:bg-[#EAF3FF] border border-[#D6E6FF] shadow-lg flex items-center justify-center text-[#1769D2] transition-colors cursor-pointer"
      >
        <Crosshair className={`w-5 h-5 ${locating ? 'animate-spin' : ''}`} />
      </button>
    </div>
  );
}

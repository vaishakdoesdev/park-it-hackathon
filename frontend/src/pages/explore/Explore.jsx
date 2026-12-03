import { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import MysoreLeafletMap from '../../components/parking/MysoreLeafletMap';
import Loader from '../../components/common/Loader';
import Button from '../../components/common/Button';
import { locationService } from '../../services/locationService';
import { useAuth } from '../../context/AuthContext';
import { usePwa } from '../../context/PwaContext';
import { Star, WifiOff, Ticket, History, MapPin } from 'lucide-react';
import { MYSORE_LOCALITIES, getEstimatedTravelTime, getAvailabilityBadge } from '../../utils/locationData';
import { formatCurrency } from '../../utils/formatters';
import { SLOT_STATUS } from '../../utils/constants';

export default function Explore() {
  const navigate = useNavigate();
  const { currentLocation, updateLocation, isSampleMode } = useAuth();
  const { isOnline } = usePwa();

  const [locations, setLocations] = useState([]);
  const [selectedLocation, setSelectedLocation] = useState(null);
  const [loading, setLoading] = useState(true);

  const chosenLocalityObj =
    MYSORE_LOCALITIES.find(
      (l) => l.name.toLowerCase() === (currentLocation?.locality || 'Vijayanagar').toLowerCase()
    ) || MYSORE_LOCALITIES[0];

  const startCoordinates =
    currentLocation?.coordinates?.lat && currentLocation?.coordinates?.lng
      ? currentLocation.coordinates
      : chosenLocalityObj.coordinates;

  const fetchLocations = async () => {
    if (!isOnline) {
      setLocations([]);
      setSelectedLocation(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const res = await locationService.getNearbyLocations(
        startCoordinates.lat,
        startCoordinates.lng
      );
      const list = res?.data || [];
      setLocations(list);
      if (list.length > 0) {
        setSelectedLocation((prev) => list.find((l) => l.id === prev?.id) || list[0]);
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchLocations();
  }, [isSampleMode, isOnline, currentLocation?.locality]);

  if (!isOnline) {
    return (
      <div className="p-8 text-center bg-white rounded-3xl border border-[#D6E6FF] shadow-xs space-y-4 max-w-lg mx-auto mt-4">
        <div className="w-12 h-12 rounded-2xl bg-[#EAF3FF] text-[#1769D2] mx-auto flex items-center justify-center">
          <WifiOff className="w-6 h-6" />
        </div>
        <h4 className="font-bold text-base text-[#172B46]">Live map is unavailable offline</h4>
        <p className="text-xs text-[#526580] leading-relaxed">
          Connect to the internet to view live parking pins and routes. Saved bookings remain viewable offline.
        </p>
        <div className="flex flex-wrap items-center justify-center gap-2">
          <Link to="/sessions">
            <Button type="button" variant="primary" size="sm" icon={Ticket}>
              Saved Bookings
            </Button>
          </Link>
          <Link to="/parking-history">
            <Button type="button" variant="secondary" size="sm" icon={History}>
              Bookings History
            </Button>
          </Link>
        </div>
      </div>
    );
  }

  const emptyCount =
    selectedLocation?.slots?.filter((s) => s.status === SLOT_STATUS.EMPTY).length ?? 0;
  const totalCount = selectedLocation?.slots?.length ?? 0;
  const badge = getAvailabilityBadge(emptyCount, totalCount);
  const travelTime = getEstimatedTravelTime(selectedLocation?.approxDistanceKm);

  return (
    <div className="-mx-4 sm:-mx-6 lg:-mx-8 -mt-4 sm:-mt-6 flex-1 flex flex-col">
      {/* Top Area Bar */}
      <div className="bg-white border-b border-[#D6E6FF] px-4 py-2.5 flex items-center justify-between gap-2 text-xs">
        <div className="flex items-center gap-1.5 font-bold text-[#172B46]">
          <MapPin className="w-4 h-4 text-[#1769D2]" />
          <span>Interactive Parking Map</span>
        </div>
        <select
          aria-label="Filter starting area"
          value={currentLocation?.locality || 'Vijayanagar'}
          onChange={(e) => {
            const found = MYSORE_LOCALITIES.find((l) => l.name === e.target.value);
            if (!found) return;
            updateLocation({
              ...currentLocation,
              locality: found.name,
              coordinates: found.coordinates,
              isDetected: false,
            });
          }}
          className="px-3 py-1.5 rounded-full text-xs font-bold bg-[#EAF3FF] border border-[#D6E6FF] text-[#172B46] cursor-pointer"
        >
          {MYSORE_LOCALITIES.map((loc) => (
            <option key={loc.name} value={loc.name}>
              {loc.name}, Mysuru
            </option>
          ))}
        </select>
      </div>

      {/* Full Map Area + Bottom Selected Card */}
      <div className="relative flex-1 min-h-[520px] bg-[#EAF3FF] z-0">
        {loading ? (
          <div className="p-8">
            <Loader text="Loading map pins..." />
          </div>
        ) : (
          <MysoreLeafletMap
            locations={locations}
            userCoordinates={startCoordinates}
            selectedLocation={selectedLocation}
            onSelectLocation={setSelectedLocation}
            height="100%"
            rounded={false}
            markerMode="price"
          />
        )}

        {/* Bottom Selected Parking Card */}
        {selectedLocation && (
          <div className="absolute inset-x-3 bottom-3 sm:left-auto sm:right-4 sm:w-[380px] z-20">
            <div className="bg-white rounded-3xl border border-[#D6E6FF] shadow-xl p-4 space-y-3">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <div className="flex items-center gap-2 flex-wrap mb-1">
                    <span
                      className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-bold border ${badge.bgClass}`}
                    >
                      <span className={`w-1.5 h-1.5 rounded-full ${badge.pillDotClass}`} />
                      <span>{badge.label}</span>
                    </span>
                    {selectedLocation.rating && (
                      <span className="inline-flex items-center gap-0.5 text-xs font-bold text-[#172B46]">
                        <Star className="w-3.5 h-3.5 fill-[#1769D2] text-[#1769D2]" />
                        {selectedLocation.rating}
                      </span>
                    )}
                  </div>
                  <h3 className="text-base font-extrabold text-[#172B46] truncate">
                    {selectedLocation.name}
                  </h3>
                  <p className="text-xs text-[#526580] mt-0.5">
                    {selectedLocation.approxDistanceKm !== null &&
                    selectedLocation.approxDistanceKm !== undefined
                      ? `~${selectedLocation.approxDistanceKm} km (approx.)`
                      : ''}
                    {travelTime ? ` · ${travelTime}` : ''}
                    {' · '}
                    <strong className="text-[#172B46]">{emptyCount} free places</strong>
                  </p>
                </div>

                <div className="text-right shrink-0 tabular-nums">
                  <span className="text-lg font-extrabold text-[#1769D2] block leading-none">
                    {formatCurrency(selectedLocation.hourlyRate)}
                  </span>
                  <span className="text-[10px] text-[#526580]">/hr</span>
                </div>
              </div>

              <button
                type="button"
                disabled={emptyCount === 0}
                onClick={() => navigate(`/parking/${selectedLocation.id}`)}
                className="w-full py-3 px-5 rounded-full bg-[#1769D2] hover:bg-[#1456A0] disabled:bg-slate-200 disabled:text-slate-500 text-white font-bold text-sm transition-colors cursor-pointer shadow-sm"
              >
                {emptyCount > 0 ? 'Choose a place' : 'No free places'}
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

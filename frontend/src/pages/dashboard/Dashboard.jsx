import { useState, useEffect, useMemo } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { usePwa } from '../../context/PwaContext';
import { locationService } from '../../services/locationService';
import Button from '../../components/common/Button';
import Loader from '../../components/common/Loader';
import {
  Search,
  MapPin,
  SlidersHorizontal,
  Heart,
  Star,
  LayoutGrid,
  Navigation,
  IndianRupee,
  CheckCircle2,
  WifiOff,
  Ticket,
  History,
  AlertCircle,
  X,
} from 'lucide-react';
import { formatCurrency } from '../../utils/formatters';
import {
  getAvailabilityBadge,
  MYSORE_LOCALITIES,
  calculateDistanceKm,
  getLocationImage,
} from '../../utils/locationData';
import { SLOT_STATUS } from '../../utils/constants';

const FAVORITES_KEY = 'parkit_favorite_locations';

function SimpleBannerCarSvg() {
  return (
    <svg
      viewBox="0 0 180 96"
      className="w-32 sm:w-40 h-auto shrink-0 select-none"
      fill="none"
      aria-hidden="true"
    >
      <ellipse cx="90" cy="82" rx="68" ry="7" fill="#172B46" fillOpacity="0.18" />
      <path
        d="M28 56C28 49 33 44 40 43L56 26C60 21 66 19 73 19H110C118 19 125 22 130 28L144 43C152 45 158 51 158 59V68C158 72 155 75 151 75H35C31 75 28 72 28 68V56Z"
        fill="#FFFFFF"
      />
      <path
        d="M61 26C63 24 67 23 72 23H108C114 23 119 25 123 29L134 42H49L61 26Z"
        fill="#EAF3FF"
      />
      <rect x="86" y="23" width="4" height="19" fill="#FFFFFF" />
      <circle cx="54" cy="75" r="12" fill="#17365D" />
      <circle cx="54" cy="75" r="5" fill="#EAF3FF" />
      <circle cx="132" cy="75" r="12" fill="#17365D" />
      <circle cx="132" cy="75" r="5" fill="#EAF3FF" />
      <rect x="148" y="51" width="9" height="6" rx="3" fill="#F59E0B" />
    </svg>
  );
}

export default function Dashboard() {
  const navigate = useNavigate();
  const { currentLocation, updateLocation, isSampleMode } = useAuth();
  const { isOnline } = usePwa();

  const [locations, setLocations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [locating, setLocating] = useState(false);
  const [gpsStatus, setGpsStatus] = useState('idle');

  const [searchText, setSearchText] = useState('');
  const [activeFilter, setActiveFilter] = useState('all'); // 'all' | 'nearest' | 'cheapest' | 'available' | 'rated'
  const [showFilterHint, setShowFilterHint] = useState(false);

  const [favorites, setFavorites] = useState(() => {
    try {
      const saved = localStorage.getItem(FAVORITES_KEY);
      return saved ? JSON.parse(saved) : [];
    } catch {
      return [];
    }
  });

  const chosenLocalityObj =
    MYSORE_LOCALITIES.find(
      (l) => l.name.toLowerCase() === (currentLocation?.locality || 'Vijayanagar').toLowerCase()
    ) || MYSORE_LOCALITIES[0];

  const startCoordinates =
    currentLocation?.coordinates?.lat && currentLocation?.coordinates?.lng
      ? currentLocation.coordinates
      : chosenLocalityObj.coordinates;

  const fetchParkingData = async (coordsOverride = null) => {
    if (!isOnline) {
      setLocations([]);
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const coords = coordsOverride || startCoordinates;
      const res = await locationService.getNearbyLocations(coords.lat, coords.lng);
      if (res?.isOffline) {
        setLocations([]);
        return;
      }
      setLocations(res?.data || []);
    } catch {
      setLocations([]);
    } finally {
      setLoading(false);
    }
  };

  const handleUseCurrentLocation = () => {
    if (typeof navigator === 'undefined' || !navigator.geolocation) {
      setGpsStatus('unavailable');
      fetchParkingData(chosenLocalityObj.coordinates);
      return;
    }
    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLocating(false);
        const gpsLat = pos.coords.latitude;
        const gpsLng = pos.coords.longitude;
        const distFromCity = calculateDistanceKm(gpsLat, gpsLng, 12.3051, 76.6551);
        if (distFromCity !== null && distFromCity > 50) {
          setGpsStatus('far');
          const areaCoords = chosenLocalityObj.coordinates;
          updateLocation({ ...currentLocation, coordinates: areaCoords, isDetected: false });
          fetchParkingData(areaCoords);
        } else {
          setGpsStatus('granted');
          const gpsCoords = { lat: gpsLat, lng: gpsLng };
          updateLocation({ ...currentLocation, coordinates: gpsCoords, isDetected: true });
          fetchParkingData(gpsCoords);
        }
      },
      () => {
        setLocating(false);
        setGpsStatus('denied');
        fetchParkingData(chosenLocalityObj.coordinates);
      },
      { enableHighAccuracy: false, timeout: 6000 }
    );
  };

  useEffect(() => {
    fetchParkingData(startCoordinates);
  }, [isSampleMode, isOnline, currentLocation?.locality]);

  const toggleFavorite = (id) => {
    setFavorites((prev) => {
      const next = prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id];
      try {
        localStorage.setItem(FAVORITES_KEY, JSON.stringify(next));
      } catch {}
      return next;
    });
  };

  const filteredLocations = useMemo(() => {
    const q = searchText.trim().toLowerCase();
    let list = locations.filter((loc) => {
      if (!q) return true;
      return (
        (loc.name || '').toLowerCase().includes(q) ||
        (loc.locality || '').toLowerCase().includes(q) ||
        (loc.address || '').toLowerCase().includes(q) ||
        (loc.district || '').toLowerCase().includes(q)
      );
    });

    if (activeFilter === 'available') {
      list = list.filter(
        (loc) => (loc.slots?.filter((s) => s.status === SLOT_STATUS.EMPTY).length || 0) > 0
      );
    } else if (activeFilter === 'nearest') {
      list = [...list].sort(
        (a, b) => (a.approxDistanceKm ?? 999) - (b.approxDistanceKm ?? 999)
      );
    } else if (activeFilter === 'cheapest') {
      list = [...list].sort((a, b) => (a.hourlyRate || 0) - (b.hourlyRate || 0));
    } else if (activeFilter === 'rated') {
      list = [...list].sort((a, b) => (b.rating || 0) - (a.rating || 0));
    }

    return list;
  }, [locations, searchText, activeFilter]);

  const filterPills = [
    { id: 'all', label: 'All Parking', icon: LayoutGrid },
    { id: 'nearest', label: 'Nearest', icon: Navigation },
    { id: 'cheapest', label: 'Cheapest', icon: IndianRupee },
    { id: 'available', label: 'Available Now', icon: CheckCircle2 },
    { id: 'rated', label: 'Highest Rated', icon: Star },
  ];

  if (!isOnline) {
    return (
      <div className="bg-white rounded-3xl border border-[#E5EAF1] p-6 sm:p-8 text-center space-y-4 shadow-sm max-w-lg mx-auto mt-4">
        <div className="w-12 h-12 rounded-2xl bg-[#EAF3FF] text-[#1769D2] mx-auto flex items-center justify-center">
          <WifiOff className="w-6 h-6" />
        </div>
        <div className="space-y-1.5">
          <h2 className="text-lg font-extrabold text-[#172B46]">You are offline</h2>
          <p className="text-xs sm:text-sm text-[#718096] leading-relaxed">
            Live parking availability and booking require an internet connection. Your saved bookings and history remain viewable offline.
          </p>
        </div>
        <div className="flex flex-wrap items-center justify-center gap-2.5 pt-1">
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

  return (
    <div className="space-y-5 animate-fade-in">
      {/* B. Welcome Banner */}
      <section
        className="relative overflow-hidden rounded-3xl p-5 sm:p-7 text-white shadow-sm"
        style={{
          background: 'linear-gradient(135deg,#1769D2 0%,#4389E8 55%,#77ABF5 100%)',
        }}
      >
        <div className="absolute -right-10 -top-10 w-40 h-40 rounded-full bg-white/10 pointer-events-none" />
        <div className="relative flex items-center justify-between gap-4">
          <div className="space-y-1.5 max-w-lg">
            <p className="text-xs font-bold uppercase tracking-wider text-white/90">
              Hello, Welcome Back!
            </p>
            <h1 className="text-xl sm:text-3xl font-extrabold tracking-tight leading-tight">
              Find Your Perfect Parking Spot
            </h1>
            <p className="text-xs sm:text-sm text-white/90 leading-relaxed">
              Discover nearby parking spaces and reserve your spot in seconds.
            </p>
          </div>
          <div className="hidden sm:block">
            <SimpleBannerCarSvg />
          </div>
        </div>
      </section>

      {/* C. Search Box */}
      <form
        onSubmit={(e) => e.preventDefault()}
        className="bg-white rounded-2xl border border-[#E5EAF1] focus-within:border-[#1769D2] shadow-xs p-2 flex flex-wrap sm:flex-nowrap items-center gap-2 transition-colors"
      >
        <div className="flex items-center gap-2.5 flex-1 min-w-[180px] px-2">
          <Search className="w-4 h-4 text-[#718096] shrink-0" />
          <input
            type="text"
            value={searchText}
            onChange={(e) => setSearchText(e.target.value)}
            placeholder="Where do you want to park?"
            className="w-full py-2 text-sm text-[#172B46] placeholder-[#94A3B8] bg-transparent focus:outline-none"
          />
          {searchText && (
            <button
              type="button"
              onClick={() => setSearchText('')}
              aria-label="Clear search"
              className="p-1 rounded-full text-[#94A3B8] hover:text-[#172B46] cursor-pointer"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          )}
        </div>

        <div className="flex items-center gap-1.5 w-full sm:w-auto justify-end">
          <button
            type="button"
            onClick={handleUseCurrentLocation}
            disabled={locating}
            title="Use current location"
            aria-label="Use current location"
            className="p-2.5 rounded-xl bg-[#F4F8FF] hover:bg-[#EAF3FF] text-[#1769D2] border border-[#E5EAF1] transition-colors cursor-pointer shrink-0"
          >
            <MapPin className={`w-4 h-4 ${locating ? 'animate-pulse' : ''}`} />
          </button>

          <button
            type="button"
            onClick={() => setShowFilterHint((prev) => !prev)}
            title="Filter options"
            aria-label="Toggle filter options"
            className="p-2.5 rounded-xl bg-[#F4F8FF] hover:bg-[#EAF3FF] text-[#172B46] border border-[#E5EAF1] transition-colors cursor-pointer shrink-0"
          >
            <SlidersHorizontal className="w-4 h-4" />
          </button>

          <button
            type="submit"
            className="px-4 py-2.5 rounded-xl bg-[#1769D2] hover:bg-[#1456A0] text-white text-xs font-bold transition-colors cursor-pointer shrink-0"
          >
            Search
          </button>
        </div>
      </form>

      {gpsStatus === 'far' && (
        <div className="px-3.5 py-2.5 rounded-2xl bg-[#F4F8FF] border border-[#E5EAF1] flex items-center gap-2 text-xs text-[#172B46]">
          <AlertCircle className="w-4 h-4 text-[#F59E0B] shrink-0" />
          <span>
            No parking nearby your GPS location — showing{' '}
            <strong>{currentLocation?.locality || 'Vijayanagar'}, Mysuru</strong>.
          </span>
        </div>
      )}

      {/* D. Scrollable Filter Pills with Icons */}
      <div className="flex items-center gap-2 overflow-x-auto pb-1 no-scrollbar">
        {filterPills.map((pill) => {
          const Icon = pill.icon;
          const active = activeFilter === pill.id;
          return (
            <button
              key={pill.id}
              type="button"
              onClick={() => setActiveFilter(pill.id)}
              className={`inline-flex items-center gap-1.5 px-4 py-2 rounded-full text-xs font-bold transition-all cursor-pointer shrink-0 border ${
                active
                  ? 'bg-[#1769D2] text-white border-[#1769D2] shadow-xs'
                  : 'bg-white text-[#172B46] border-[#E5EAF1] hover:bg-[#EAF3FF]'
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              <span>{pill.label}</span>
            </button>
          );
        })}
      </div>

      {showFilterHint && (
        <div className="p-3 rounded-2xl bg-[#F4F8FF] border border-[#E5EAF1] text-xs text-[#718096] flex items-center justify-between">
          <span>
            Active filter: <strong className="text-[#172B46]">{filterPills.find((p) => p.id === activeFilter)?.label}</strong>
            {searchText ? ` · Query: "${searchText}"` : ''}
          </span>
          {(activeFilter !== 'all' || searchText) && (
            <button
              type="button"
              onClick={() => {
                setActiveFilter('all');
                setSearchText('');
              }}
              className="text-[#1769D2] font-bold hover:underline cursor-pointer"
            >
              Reset
            </button>
          )}
        </div>
      )}

      {/* E. Nearby Parking Section Header */}
      <div className="flex items-end justify-between gap-3 pt-1">
        <div>
          <h2 className="text-lg sm:text-xl font-extrabold text-[#172B46]">Nearby Parking</h2>
          <p className="text-xs text-[#718096] mt-0.5">
            Find the best parking spaces around your location.{' '}
            <span className="font-semibold text-[#17365D]">
              ({currentLocation?.locality || 'Vijayanagar'}, Mysuru)
            </span>
          </p>
        </div>

        <Link
          to="/explore"
          className="text-xs font-bold text-[#1769D2] hover:text-[#1456A0] hover:underline shrink-0"
        >
          View All
        </Link>
      </div>

      {/* F. Parking Cards Grid (1 col mobile, responsive grid desktop) */}
      {loading ? (
        <div className="bg-white rounded-3xl p-8 border border-[#E5EAF1]">
          <Loader text="Loading nearby parking..." />
        </div>
      ) : filteredLocations.length === 0 ? (
        <div className="bg-white rounded-3xl p-8 border border-[#E5EAF1] text-center space-y-2">
          <p className="text-sm font-bold text-[#172B46]">No matching parking locations</p>
          <p className="text-xs text-[#718096]">
            Try clearing your search or switching to All Parking.
          </p>
          <button
            type="button"
            onClick={() => {
              setSearchText('');
              setActiveFilter('all');
            }}
            className="mt-2 px-4 py-2 rounded-full bg-[#1769D2] text-white text-xs font-bold cursor-pointer"
          >
            Show All Parking
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {filteredLocations.map((loc) => {
            const emptySlots =
              loc.slots?.filter((s) => s.status === SLOT_STATUS.EMPTY).length ?? 0;
            const totalSlots = loc.slots?.length ?? 0;
            const badge = getAvailabilityBadge(emptySlots, totalSlots);
            const isFav = favorites.includes(loc.id);

            return (
              <div
                key={loc.id}
                className="bg-white rounded-2xl border border-[#E5EAF1] shadow-xs hover:shadow-md transition-all overflow-hidden flex flex-col"
              >
                {/* Photo on top */}
                <div className="relative h-44 bg-[#EAF3FF] overflow-hidden">
                  <img
                    src={getLocationImage(loc)}
                    alt={loc.name}
                    className="w-full h-full object-cover"
                  />

                  <span
                    className={`absolute top-3 left-3 inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-bold border bg-white/95 ${badge.bgClass}`}
                  >
                    <span className={`w-2 h-2 rounded-full ${badge.pillDotClass}`} />
                    <span>{badge.label}</span>
                  </span>

                  <button
                    type="button"
                    onClick={() => toggleFavorite(loc.id)}
                    aria-label={isFav ? `Remove ${loc.name} from favorites` : `Save ${loc.name} to favorites`}
                    className="absolute top-3 right-3 w-9 h-9 rounded-full bg-white/95 hover:bg-white border border-[#E5EAF1] flex items-center justify-center shadow-xs transition-transform active:scale-90 cursor-pointer"
                  >
                    <Heart
                      className={`w-4 h-4 ${
                        isFav ? 'fill-[#DC5252] text-[#DC5252]' : 'text-[#718096]'
                      }`}
                    />
                  </button>
                </div>

                {/* Card Details */}
                <div className="p-4 flex-1 flex flex-col justify-between space-y-3">
                  <div className="space-y-1.5">
                    <h3 className="text-sm sm:text-base font-extrabold text-[#172B46] line-clamp-1">
                      {loc.name}
                    </h3>

                    <p className="text-xs text-[#718096] flex items-center gap-1">
                      <MapPin className="w-3.5 h-3.5 text-[#1769D2] shrink-0" />
                      <span className="truncate">{loc.locality || 'Mysuru'}</span>
                      {loc.approxDistanceKm !== null && loc.approxDistanceKm !== undefined && (
                        <span className="shrink-0 font-semibold text-[#17365D]">
                          · ~{loc.approxDistanceKm} km
                        </span>
                      )}
                    </p>

                    <div className="flex items-center justify-between text-xs pt-1">
                      <span className="inline-flex items-center gap-1 font-bold text-[#172B46]">
                        <Star className="w-3.5 h-3.5 fill-[#F59E0B] text-[#F59E0B]" />
                        <span>{loc.rating || '4.6'}</span>
                        <span className="font-normal text-[#718096]">
                          ({loc.reviewCount || 80})
                        </span>
                      </span>

                      <span className="font-bold text-[#16A36A] tabular-nums">
                        {emptySlots} free
                      </span>
                    </div>
                  </div>

                  <div className="flex items-center justify-between gap-2 pt-3 border-t border-[#E5EAF1]">
                    <div className="tabular-nums">
                      <span className="text-lg font-extrabold text-[#172B46]">
                        {formatCurrency(loc.hourlyRate)}
                      </span>
                      <span className="text-xs text-[#718096]">/hr</span>
                    </div>

                    <button
                      type="button"
                      onClick={() => navigate(`/parking/${loc.id}`)}
                      className="px-4 py-2 rounded-full bg-[#1769D2] hover:bg-[#1456A0] text-white text-xs font-bold transition-colors cursor-pointer shadow-xs"
                    >
                      View Details
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

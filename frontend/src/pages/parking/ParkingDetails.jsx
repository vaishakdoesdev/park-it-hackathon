import { useState, useEffect } from 'react';
import { useParams, Link, useNavigate } from 'react-router-dom';
import { locationService } from '../../services/locationService';
import { useParkingStatus } from '../../hooks/useParkingStatus';
import { usePwa } from '../../context/PwaContext';
import SlotGrid from '../../components/parking/SlotGrid';
import Loader from '../../components/common/Loader';
import ErrorState from '../../components/common/ErrorState';
import Button from '../../components/common/Button';
import {
  MapPin,
  Navigation,
  ArrowLeft,
  Star,
  Building2,
  ParkingSquare,
  Accessibility,
  WifiOff,
  Ticket,
  History,
} from 'lucide-react';
import { formatCurrency } from '../../utils/formatters';
import { getDirectionsUrl, getLocationImage } from '../../utils/locationData';
import { SLOT_STATUS } from '../../utils/constants';

export default function ParkingDetails() {
  const { locationId } = useParams();
  const navigate = useNavigate();
  const { isOnline } = usePwa();

  const [location, setLocation] = useState(null);
  const [selectedSlot, setSelectedSlot] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const { emptyCount, totalSlots } = useParkingStatus(isOnline ? locationId : null);

  const fetchLocation = async () => {
    if (!isOnline) {
      setLocation(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await locationService.getLocationById(locationId);
      if (res?.isOffline || !res?.data) {
        setError('Live parking availability requires an internet connection.');
        setLocation(null);
        return;
      }
      setLocation(res.data);
      const firstEmpty = res.data?.slots?.find((s) => s.status === SLOT_STATUS.EMPTY) || null;
      setSelectedSlot(firstEmpty);
    } catch {
      setError('Parking location details could not be found.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchLocation();
  }, [locationId, isOnline]);

  if (!isOnline) {
    return (
      <div className="bg-white rounded-3xl border border-[#D6E6FF] p-8 text-center space-y-4 shadow-xs max-w-lg mx-auto">
        <div className="w-12 h-12 rounded-2xl bg-[#EAF3FF] text-[#1769D2] mx-auto flex items-center justify-center">
          <WifiOff className="w-6 h-6" />
        </div>
        <div className="space-y-1.5">
          <h2 className="text-lg font-extrabold text-[#172B46]">Internet connection required</h2>
          <p className="text-xs sm:text-sm text-[#526580] leading-relaxed">
            Live slot availability, booking, and payment require an active internet connection.
          </p>
        </div>
        <div className="flex flex-wrap items-center justify-center gap-2 pt-1">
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

  if (loading) return <Loader text="Loading parking details..." />;
  if (error || !location) return <ErrorState message={error || 'Location not found'} onRetry={fetchLocation} />;

  const mapsUrl = getDirectionsUrl(location);
  const resolvedEmptyCount =
    emptyCount || location.slots?.filter((s) => s.status === SLOT_STATUS.EMPTY).length || 0;
  const resolvedTotal = totalSlots || location.slots?.length || 0;
  const accessibleCount =
    location.slots?.filter((s) => s.type === 'accessible').length || 0;

  return (
    <div className="space-y-6 pb-8 animate-fade-in">
      <Link
        to="/home"
        className="inline-flex items-center gap-1.5 text-xs font-bold text-[#526580] hover:text-[#1769D2]"
      >
        <ArrowLeft className="w-4 h-4" />
        <span>Back to Home</span>
      </Link>

      {/* Large Photo + Header Details Card */}
      <div className="bg-white rounded-3xl border border-[#E5EAF1] shadow-sm overflow-hidden">
        <div className="relative h-[200px] sm:h-[280px] bg-[#EAF3FF]">
          <img
            src={getLocationImage(location)}
            alt={location.name}
            className="w-full h-full object-cover"
          />
          <span className="absolute bottom-3 left-4 px-3.5 py-1.5 rounded-full bg-white/95 border border-[#E5EAF1] text-xs font-extrabold text-[#16A36A] shadow-sm">
            {resolvedEmptyCount} Available
          </span>
          <a
            href={mapsUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="absolute bottom-3 right-4 inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full bg-white/95 hover:bg-[#EAF3FF] border border-[#E5EAF1] text-xs font-bold text-[#172B46] shadow-sm"
          >
            <Navigation className="w-3.5 h-3.5 text-[#1769D2]" />
            <span>Directions</span>
          </a>
        </div>

        <div className="p-5 sm:p-6 space-y-5">
          <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
            <div>
              <h1 className="text-xl sm:text-2xl font-extrabold text-[#172B46]">
                {location.name}
              </h1>
              <p className="text-xs sm:text-sm text-[#526580] flex items-center gap-1.5 mt-1">
                <MapPin className="w-4 h-4 text-[#1769D2] shrink-0" />
                <span>{location.address}</span>
              </p>
            </div>
            <div className="sm:text-right shrink-0 tabular-nums">
              <span className="text-2xl font-extrabold text-[#1769D2]">
                {formatCurrency(location.hourlyRate)}
              </span>
              <span className="text-xs text-[#526580]"> / hour</span>
            </div>
          </div>

          {/* 2x2 Stat Tiles */}
          <div className="grid grid-cols-2 gap-3">
            <div className="p-3.5 rounded-2xl bg-[#F7F9FC] border border-[#D6E6FF] flex items-center gap-3">
              <div className="p-2 rounded-xl bg-[#EAF3FF] text-[#1769D2]">
                <Star className="w-4 h-4" />
              </div>
              <div>
                <span className="text-[10px] font-bold uppercase text-[#526580] block">Rating</span>
                <strong className="text-sm font-extrabold text-[#172B46]">
                  {location.rating || '4.6'}
                </strong>
              </div>
            </div>

            <div className="p-3.5 rounded-2xl bg-[#F7F9FC] border border-[#D6E6FF] flex items-center gap-3">
              <div className="p-2 rounded-xl bg-[#EAF3FF] text-[#1769D2]">
                <Building2 className="w-4 h-4" />
              </div>
              <div>
                <span className="text-[10px] font-bold uppercase text-[#526580] block">Type</span>
                <strong className="text-sm font-extrabold text-[#172B46]">
                  {location.type || 'Parking Hub'}
                </strong>
              </div>
            </div>

            <div className="p-3.5 rounded-2xl bg-[#F7F9FC] border border-[#D6E6FF] flex items-center gap-3">
              <div className="p-2 rounded-xl bg-[#EAF3FF] text-[#1769D2]">
                <ParkingSquare className="w-4 h-4" />
              </div>
              <div>
                <span className="text-[10px] font-bold uppercase text-[#526580] block">
                  Total Spaces
                </span>
                <strong className="text-sm font-extrabold text-[#172B46] tabular-nums">
                  {resolvedTotal}
                </strong>
              </div>
            </div>

            <div className="p-3.5 rounded-2xl bg-[#F7F9FC] border border-[#D6E6FF] flex items-center gap-3">
              <div className="p-2 rounded-xl bg-[#EAF3FF] text-[#1769D2]">
                <Accessibility className="w-4 h-4" />
              </div>
              <div>
                <span className="text-[10px] font-bold uppercase text-[#526580] block">
                  Accessible
                </span>
                <strong className="text-sm font-extrabold text-[#172B46] tabular-nums">
                  {accessibleCount} spaces
                </strong>
              </div>
            </div>
          </div>

          {/* Facilities */}
          {location.features?.length > 0 && (
            <div className="space-y-2">
              <span className="text-xs font-bold text-[#526580] uppercase tracking-wider block">
                Facilities
              </span>
              <div className="flex flex-wrap gap-2">
                {location.features.map((f) => (
                  <span
                    key={f}
                    className="px-3.5 py-1.5 rounded-full bg-[#EAF3FF] border border-[#D6E6FF] text-xs font-bold text-[#172B46]"
                  >
                    {f}
                  </span>
                ))}
              </div>
            </div>
          )}

          {/* Book a place button */}
          <button
            type="button"
            onClick={() => {
              const el = document.getElementById('slot-selection-section');
              if (el) el.scrollIntoView({ behavior: 'smooth' });
            }}
            className="w-full py-3.5 px-6 rounded-full bg-[#1769D2] hover:bg-[#1456A0] text-white font-extrabold text-sm shadow-md transition-colors cursor-pointer"
          >
            Book a place
          </button>
        </div>
      </div>

      {/* Select Space Section */}
      <div id="slot-selection-section">
        <SlotGrid
          slots={location.slots || []}
          selectedSlotId={selectedSlot?.id}
          onSelectSlot={(slot) => setSelectedSlot(slot)}
          onProceedWithSlot={(slot) =>
            navigate(`/checkout/${location.id}?slot=${encodeURIComponent(slot.number)}`)
          }
        />
      </div>
    </div>
  );
}

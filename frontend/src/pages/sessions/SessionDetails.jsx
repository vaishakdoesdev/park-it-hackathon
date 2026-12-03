import { useState, useEffect } from 'react';
import { useParams, Link } from 'react-router-dom';
import { sessionService } from '../../services/sessionService';
import { DEMO_LOCATIONS } from '../../services/mockData';
import Loader from '../../components/common/Loader';
import ErrorState from '../../components/common/ErrorState';
import { ArrowLeft, MapPin, CheckCircle2, Phone, Navigation } from 'lucide-react';
import { formatCurrency, formatDateTime } from '../../utils/formatters';
import { getDirectionsUrl } from '../../utils/locationData';

export default function SessionDetails() {
  const { sessionId } = useParams();
  const [session, setSession] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const fetchSession = async () => {
      setLoading(true);
      try {
        const res = await sessionService.getSessionById(sessionId);
        if (res.data) {
          setSession(res.data);
        } else {
          setError('Booking not found.');
        }
      } catch {
        setError('Error retrieving booking details.');
      } finally {
        setLoading(false);
      }
    };
    fetchSession();
  }, [sessionId]);

  if (loading) return <Loader text="Retrieving booking ticket..." />;
  if (error || !session) return <ErrorState message={error || 'Booking not found'} />;

  const matchedLocation = DEMO_LOCATIONS.find(
    (l) => l.id === session.locationId || l.name === session.locationName
  );
  const directionsUrl = getDirectionsUrl(
    matchedLocation || { name: session.locationName, address: session.locationAddress }
  );
  const locationPhone = matchedLocation?.phone || null;

  return (
    <div className="max-w-md mx-auto space-y-4 animate-fade-in">
      <Link
        to="/parking-history"
        className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#526580] hover:text-[#172B46]"
      >
        <ArrowLeft className="w-4 h-4" />
        <span>Back to Bookings</span>
      </Link>

      {/* Light Blue Ticket Card */}
      <div className="bg-[#EAF3FF] border border-[#D6E6FF] p-4 sm:p-5 rounded-[20px] shadow-lg">
        <div className="bg-white rounded-t-[20px] p-5 text-center space-y-2.5">
          <div className="w-11 h-11 rounded-full bg-emerald-50 text-[#16A34A] mx-auto flex items-center justify-center">
            <CheckCircle2 className="w-6 h-6" />
          </div>
          <h2 className="text-lg font-extrabold text-[#172B46]">
            {session.status === 'ACTIVE' ? 'Active Parking Booking' : 'Completed Parking Receipt'}
          </h2>

          <div className="grid grid-cols-2 gap-3 pt-1">
            <div className="p-3 rounded-2xl bg-[#F5F9FF] border border-[#D6E6FF]">
              <span className="text-[10px] font-bold uppercase tracking-wider text-[#526580] block">
                Slot
              </span>
              <strong className="text-base font-extrabold font-mono text-[#172B46] block mt-0.5">
                {session.slotNumber || 'Bay 01'}
              </strong>
            </div>
            <div className="p-3 rounded-2xl bg-[#F5F9FF] border border-[#D6E6FF]">
              <span className="text-[10px] font-bold uppercase tracking-wider text-[#526580] block">
                Price Paid
              </span>
              <strong className="text-base font-extrabold text-[#1769D2] tabular-nums block mt-0.5">
                {formatCurrency(session.amountPaid || session.estimatedAmount)}
              </strong>
            </div>
          </div>
        </div>

        {/* Perforated Divider */}
        <div className="relative bg-white py-2 flex items-center">
          <div className="w-6 h-6 rounded-full bg-[#EAF3FF] -ml-3 shrink-0" />
          <div className="flex-1 border-t-2 border-dashed border-[#D6E6FF] mx-1" />
          <div className="w-6 h-6 rounded-full bg-[#EAF3FF] -mr-3 shrink-0" />
        </div>

        <div className="bg-white rounded-b-[20px] p-5 space-y-4">
          <div className="text-center">
            <span className="text-[10px] font-bold uppercase tracking-wider text-[#526580] block">
              Booking ID
            </span>
            <strong className="font-mono text-lg font-extrabold text-[#172B46] block mt-0.5">
              {session.bookingId || session.id}
            </strong>
          </div>

          <div className="p-3.5 rounded-2xl bg-[#F5F9FF] border border-[#D6E6FF] space-y-1.5 text-xs">
            <h3 className="text-sm font-extrabold text-[#172B46]">{session.locationName}</h3>
            <p className="text-[#526580] flex items-start gap-1.5">
              <MapPin className="w-3.5 h-3.5 text-[#1769D2] shrink-0 mt-0.5" />
              <span>{session.locationAddress}</span>
            </p>
            <div className="pt-2 border-t border-[#D6E6FF] flex justify-between text-[11px]">
              <span className="text-[#526580]">Entry</span>
              <strong className="text-[#172B46]">{formatDateTime(session.entryTime)}</strong>
            </div>
            <div className="flex justify-between text-[11px]">
              <span className="text-[#526580]">Duration</span>
              <strong className="text-[#172B46] tabular-nums">~{session.durationMinutes} min</strong>
            </div>
          </div>

          <div className="flex items-center justify-center gap-6">
            {locationPhone && (
              <a
                href={`tel:${locationPhone.replace(/\s+/g, '')}`}
                aria-label="Call parking location"
                className="flex flex-col items-center gap-1.5 group"
              >
                <span className="w-12 h-12 rounded-full bg-[#1769D2] group-hover:bg-[#1456A0] text-white flex items-center justify-center shadow-md transition-colors">
                  <Phone className="w-5 h-5" />
                </span>
                <span className="text-[11px] font-bold text-[#172B46]">Call</span>
              </a>
            )}
            <a
              href={directionsUrl}
              target="_blank"
              rel="noopener noreferrer"
              aria-label="Open directions in Google Maps"
              className="flex flex-col items-center gap-1.5 group"
            >
              <span className="w-12 h-12 rounded-full bg-[#1769D2] group-hover:bg-[#1456A0] text-white flex items-center justify-center shadow-md transition-colors">
                <Navigation className="w-5 h-5" />
              </span>
              <span className="text-[11px] font-bold text-[#172B46]">Directions</span>
            </a>
          </div>
        </div>
      </div>
    </div>
  );
}

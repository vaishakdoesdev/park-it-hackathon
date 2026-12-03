import { Link } from 'react-router-dom';
import { MapPin, Navigation, Camera, ChevronRight, Zap } from 'lucide-react';
import { formatCurrency, formatDistance } from '../../utils/formatters';
import { formatRelativeTime, isDataStale } from '../../utils/dateHelpers';
import { SLOT_STATUS } from '../../utils/constants';

export default function ParkingCard({ location }) {
  if (!location) return null;

  const emptyCount = location.slots?.filter((s) => s.status === SLOT_STATUS.EMPTY).length || 0;
  const occupiedCount = location.slots?.filter((s) => s.status === SLOT_STATUS.OCCUPIED).length || 0;
  const uncertainCount = location.slots?.filter((s) => s.status === SLOT_STATUS.UNCERTAIN).length || 0;

  const isStale = isDataStale(location.camera?.lastDetection);
  const mapsUrl = `https://www.google.com/maps/dir/?api=1&destination=${
    location.coordinates?.lat || 12.3051
  },${location.coordinates?.lng || 76.6551}`;

  return (
    <div className="bg-white p-5 rounded-2xl border border-[#E5E7EB] hover:border-black shadow-xs hover:shadow-md transition-all flex flex-col justify-between gap-4">
      <div>
        {/* Top Header */}
        <div className="flex items-start justify-between gap-3 mb-3">
          <div className="min-w-0">
            <div className="flex items-center gap-1.5 flex-wrap">
              <span className="text-[10px] font-semibold uppercase tracking-wider px-2 py-0.5 rounded-full bg-[#F3F4F6] text-[#172B46]">
                {location.locality || 'Mysore'}
              </span>
              {location.slots?.some((s) => s.type === 'ev') && (
                <span
                  className="inline-flex items-center gap-0.5 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-[#F3F4F6] text-[#172B46]"
                  title="EV Charging Bay"
                >
                  <Zap className="w-3 h-3" />
                  <span>EV</span>
                </span>
              )}
            </div>

            <h3 className="font-bold text-base text-[#172B46] leading-snug mt-2">
              {location.name}
            </h3>

            <p className="text-xs text-[#71717A] flex items-center gap-1.5 mt-1">
              <MapPin className="w-3.5 h-3.5 text-[#52525B] shrink-0" />
              <span className="truncate">{location.address}</span>
            </p>
          </div>

          <div className="text-right shrink-0 tabular-nums">
            <span className="text-lg font-extrabold text-[#172B46]">
              {formatCurrency(location.hourlyRate)}
            </span>
            <span className="text-[11px] text-[#71717A] block leading-none">/ hr</span>
            <p className="text-[11px] text-[#52525B] font-medium mt-1.5">
              {formatDistance(location.distanceMeters)}
            </p>
          </div>
        </div>

        {/* Live Slot Counts — Strictly Green / Red / Yellow */}
        <div className="grid grid-cols-3 gap-2 my-3 p-2.5 rounded-xl bg-[#F6F6F6] border border-[#E5E7EB] text-center text-xs tabular-nums">
          <div>
            <span className="text-base font-extrabold text-[#16A34A] block leading-tight">
              {emptyCount}
            </span>
            <span className="text-[10px] font-semibold text-[#15803D] inline-flex items-center gap-1">
              <span className="w-1.5 h-1.5 rounded-full bg-[#16A34A]" />
              Available
            </span>
          </div>

          <div className="border-x border-[#E5E7EB]">
            <span className="text-base font-extrabold text-[#DC2626] block leading-tight">
              {occupiedCount}
            </span>
            <span className="text-[10px] font-semibold text-[#B91C1C] inline-flex items-center gap-1">
              <span className="w-1.5 h-1.5 rounded-full bg-[#DC2626]" />
              Occupied
            </span>
          </div>

          <div>
            <span className="text-base font-extrabold text-[#CA8A04] block leading-tight">
              {uncertainCount}
            </span>
            <span className="text-[10px] font-semibold text-[#A16207] inline-flex items-center gap-1">
              <span className="w-1.5 h-1.5 rounded-full bg-[#EAB308]" />
              Uncertain
            </span>
          </div>
        </div>

        {/* Camera Freshness */}
        <div className="flex items-center justify-between text-[11px] text-[#71717A]">
          <div className="flex items-center gap-1.5">
            <Camera className="w-3.5 h-3.5 text-[#52525B]" />
            <span>Updated {formatRelativeTime(location.camera?.lastDetection)}</span>
          </div>

          {isStale && (
            <span className="px-2 py-0.5 rounded-full bg-yellow-50 text-yellow-800 text-[10px] font-semibold border border-yellow-300">
              Stale (&gt;90s)
            </span>
          )}
        </div>
      </div>

      {/* Action Buttons */}
      <div className="flex items-center gap-2 pt-3 border-t border-[#E5E7EB]">
        <a
          href={mapsUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="flex-1 inline-flex items-center justify-center gap-1.5 py-2.5 px-3 rounded-xl text-xs font-semibold bg-[#F3F4F6] hover:bg-zinc-200 text-[#172B46] transition-colors"
          title="Open Google Maps directions"
        >
          <Navigation className="w-3.5 h-3.5" />
          <span>Directions</span>
        </a>

        <Link
          to={`/parking/${location.id}`}
          className="flex-1 inline-flex items-center justify-center gap-1.5 py-2.5 px-3 rounded-xl text-xs font-semibold bg-[#1769D2] hover:bg-[#1456A0] text-white transition-colors"
        >
          <span>Select Bay</span>
          <ChevronRight className="w-3.5 h-3.5" />
        </Link>
      </div>
    </div>
  );
}

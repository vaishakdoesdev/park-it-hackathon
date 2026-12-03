import { X, MapPin, Clock, Navigation, Star, ShieldCheck, Zap, Accessibility, Play } from 'lucide-react';
import { formatCurrency } from '../../utils/formatters';
import { getDirectionsUrl, getAvailabilityBadge } from '../../utils/locationData';
import { SLOT_STATUS } from '../../utils/constants';

function FeatureIcon({ label }) {
  const lower = label.toLowerCase();
  if (lower.includes('ev')) return <Zap className="w-3 h-3 text-[#1769D2]" />;
  if (lower.includes('access')) return <Accessibility className="w-3 h-3 text-[#1769D2]" />;
  return <ShieldCheck className="w-3 h-3 text-[#1769D2]" />;
}

/**
 * Non-blocking Details Panel:
 * - Right side panel on desktop (lg+)
 * - Bottom sheet on mobile (<lg)
 * Leaves the map and other parking cards clickable so users can switch hubs freely.
 */
export default function LocationSheet({ location, onClose, onReserve, onPreviewDrive }) {
  if (!location) return null;

  const emptyCount = location.slots?.filter((s) => s.status === SLOT_STATUS.EMPTY).length ?? 0;
  const totalSlots = location.slots?.length ?? 0;
  const badge = getAvailabilityBadge(emptyCount, totalSlots);
  const directionsUrl = getDirectionsUrl(location);
  const hoursText =
    location.openTime && location.closeTime
      ? `${location.openTime} – ${location.closeTime}`
      : 'Open Daily';

  return (
    <aside
      aria-label="Selected parking location details"
      className="fixed bottom-20 inset-x-3 z-40 md:bottom-4 md:left-auto md:right-4 md:top-20 md:w-[360px] flex flex-col bg-white rounded-3xl border border-[#D6E6FF] shadow-2xl overflow-hidden max-h-[65vh] md:max-h-none"
    >
      {/* Light Blue Header */}
      <div className="bg-[#EAF3FF] border-b border-[#D6E6FF] px-4 py-3 flex items-center justify-between gap-3 shrink-0">
        <div className="min-w-0">
          <span className="text-[10px] font-bold uppercase tracking-wider text-[#1769D2] block">
            {location.code || location.locality || 'PRAKit Hub'}
          </span>
          <p className="text-xs font-bold text-[#172B46] truncate">
            {location.locality || 'Mysore'}
          </p>
        </div>

        <button
          type="button"
          onClick={onClose}
          aria-label="Close location details"
          className="w-8 h-8 rounded-full bg-white hover:bg-[#D6E6FF] border border-[#D6E6FF] flex items-center justify-center text-[#172B46] cursor-pointer shrink-0 transition-colors"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      {/* Scrollable Body */}
      <div className="p-4 space-y-3.5 overflow-y-auto flex-1">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex items-center gap-2 flex-wrap mb-1">
              <span
                className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${badge.bgClass}`}
              >
                <span className={`w-2 h-2 rounded-full ${badge.pillDotClass}`} />
                <span>{badge.label}</span>
              </span>
              {location.rating && (
                <span className="inline-flex items-center gap-1 text-xs font-bold text-[#172B46]">
                  <Star className="w-3.5 h-3.5 fill-[#1769D2] text-[#1769D2]" />
                  <span>{location.rating}</span>
                </span>
              )}
            </div>

            <h3 className="text-base sm:text-lg font-extrabold text-[#172B46] leading-snug">
              {location.name}
            </h3>
            <p className="text-xs text-[#526580] flex items-start gap-1.5 mt-1">
              <MapPin className="w-3.5 h-3.5 text-[#1769D2] shrink-0 mt-0.5" />
              <span>{location.address}</span>
            </p>
          </div>

          <div className="text-right shrink-0 tabular-nums">
            <span className="text-xl font-extrabold text-[#1769D2] block leading-none">
              {formatCurrency(location.hourlyRate)}
            </span>
            <span className="text-[11px] text-[#526580] font-medium">/hr</span>
          </div>
        </div>

        {/* Features */}
        {location.features?.length > 0 && (
          <div className="flex flex-wrap gap-1.5">
            {location.features.map((feat) => (
              <span
                key={feat}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-[#EAF3FF] border border-[#D6E6FF] text-[11px] font-semibold text-[#172B46]"
              >
                <FeatureIcon label={feat} />
                <span>{feat}</span>
              </span>
            ))}
          </div>
        )}

        {/* Free Slots & Hours */}
        <div className="grid grid-cols-2 gap-2.5 p-3 rounded-2xl bg-[#F5F9FF] border border-[#D6E6FF]">
          <div>
            <span className="text-[10px] font-bold uppercase tracking-wider text-[#526580] block">
              Free Slots
            </span>
            <strong className="text-sm font-extrabold text-[#172B46] tabular-nums mt-0.5 block">
              {emptyCount} of {totalSlots} free
            </strong>
          </div>
          <div>
            <span className="text-[10px] font-bold uppercase tracking-wider text-[#526580] flex items-center gap-1">
              <Clock className="w-3 h-3 text-[#1769D2]" />
              <span>Hours</span>
            </span>
            <strong className="text-xs font-bold text-[#172B46] mt-0.5 block">
              {hoursText}
            </strong>
          </div>
        </div>

        {location.approxDistanceKm !== null && location.approxDistanceKm !== undefined && (
          <p className="text-[11px] text-[#526580]">
            Approximate distance:{' '}
            <strong className="text-[#172B46]">~{location.approxDistanceKm} km (approx.)</strong>
          </p>
        )}
      </div>

      {/* Footer Actions */}
      <div className="p-4 pt-2 border-t border-[#D6E6FF] bg-white space-y-2 shrink-0">
        <button
          type="button"
          onClick={() => onReserve(location)}
          disabled={emptyCount === 0}
          className="w-full py-3 px-4 rounded-xl bg-[#1769D2] hover:bg-[#1456A0] disabled:bg-slate-200 disabled:text-slate-500 text-white font-bold text-sm transition-colors cursor-pointer shadow-sm"
        >
          {emptyCount > 0 ? 'Book now' : 'No Available Slots'}
        </button>

        <div className="grid grid-cols-2 gap-2">
          {onPreviewDrive && (
            <button
              type="button"
              onClick={onPreviewDrive}
              className="py-2.5 px-3 rounded-xl bg-[#EAF3FF] hover:bg-[#D6E6FF] text-[#172B46] font-semibold text-xs flex items-center justify-center gap-1.5 transition-colors cursor-pointer"
            >
              <Play className="w-3.5 h-3.5 text-[#1769D2]" />
              <span>Preview drive</span>
            </button>
          )}
          <a
            href={directionsUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="py-2.5 px-3 rounded-xl bg-[#EAF3FF] hover:bg-[#D6E6FF] text-[#172B46] font-semibold text-xs flex items-center justify-center gap-1.5 transition-colors"
          >
            <Navigation className="w-3.5 h-3.5 text-[#1769D2]" />
            <span>Directions</span>
          </a>
        </div>
      </div>
    </aside>
  );
}

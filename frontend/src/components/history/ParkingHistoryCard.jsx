import { MapPin, CheckCircle2, ChevronRight, User, Ticket } from 'lucide-react';
import { formatCurrency, formatDateTime } from '../../utils/formatters';

export default function ParkingHistoryCard({ session, onViewDetails }) {
  if (!session) return null;

  const isActive = session.status === 'ACTIVE';

  return (
    <div className="bg-white p-5 rounded-2xl border border-[#E5E7EB] hover:border-black shadow-xs hover:shadow-md transition-all space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2 flex-wrap">
            <span className="px-2.5 py-0.5 rounded-lg bg-[#F3F4F6] font-mono text-xs font-bold text-[#172B46]">
              {session.bookingId || session.id}
            </span>
            {session.slotNumber && (
              <span className="px-2 py-0.5 rounded-lg bg-[#1769D2] text-white font-mono text-[10px] font-bold">
                Bay {session.slotNumber}
              </span>
            )}
            {(session.source === 'DEMO' || session.source === 'DEMO DATA') && (
              <span className="px-1.5 py-0.5 rounded-md text-[9px] font-bold uppercase tracking-wider bg-[#F3F4F6] text-[#52525B]">
                Demo
              </span>
            )}
            <span className="text-xs font-semibold text-[#172B46] flex items-center gap-1">
              <User className="w-3 h-3 text-[#71717A]" />
              {session.driverName}
            </span>
          </div>

          <h4 className="text-base font-bold text-[#172B46] mt-2">
            {session.locationName}
          </h4>
          <p className="text-xs text-[#71717A] flex items-center gap-1 mt-0.5">
            <MapPin className="w-3.5 h-3.5 text-[#52525B] shrink-0" />
            <span className="truncate">{session.locationAddress}</span>
          </p>
        </div>

        <div className="text-right tabular-nums">
          <span className="text-xl font-extrabold text-[#172B46] block">
            {formatCurrency(session.amountPaid || session.estimatedAmount)}
          </span>
          <span
            className={`inline-flex items-center gap-1 text-[10px] font-bold px-2.5 py-0.5 rounded-full mt-1 border ${
              isActive
                ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                : 'bg-[#F3F4F6] text-[#52525B] border-[#E5E7EB]'
            }`}
          >
            <CheckCircle2 className="w-3 h-3" />
            {session.status}
          </span>
        </div>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 p-3 rounded-xl bg-[#F6F6F6] text-xs border border-[#E5E7EB]">
        <div>
          <span className="text-[10px] text-[#71717A] uppercase font-semibold block">Entry</span>
          <strong className="text-[#172B46]">{formatDateTime(session.entryTime)}</strong>
        </div>

        <div>
          <span className="text-[10px] text-[#71717A] uppercase font-semibold block">Exit</span>
          <strong className="text-[#172B46]">{session.exitTime ? formatDateTime(session.exitTime) : 'Ongoing'}</strong>
        </div>

        <div>
          <span className="text-[10px] text-[#71717A] uppercase font-semibold block">Duration</span>
          <strong className="text-[#172B46] tabular-nums">~{session.durationMinutes} min</strong>
        </div>
      </div>

      <div className="flex items-center justify-between text-xs pt-2 border-t border-[#E5E7EB]">
        <span className="text-[11px] font-mono text-[#71717A] truncate max-w-[200px]">
          Ref: {session.transactionId || session.id}
        </span>

        {onViewDetails && (
          <button
            type="button"
            onClick={() => onViewDetails(session)}
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#172B46] hover:underline cursor-pointer"
          >
            {isActive ? <Ticket className="w-3.5 h-3.5" /> : null}
            <span>{isActive ? 'Booking & Details' : 'Receipt & Details'}</span>
            <ChevronRight className="w-3.5 h-3.5" />
          </button>
        )}
      </div>
    </div>
  );
}

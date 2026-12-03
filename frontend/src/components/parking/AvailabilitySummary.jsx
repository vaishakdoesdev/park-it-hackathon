export default function AvailabilitySummary({
  emptyCount = 0,
  occupiedCount = 0,
  uncertainCount = 0,
  totalSlots = 0,
}) {
  const calculatedTotal = totalSlots || emptyCount + occupiedCount + uncertainCount;
  const emptyPercent = calculatedTotal > 0 ? (emptyCount / calculatedTotal) * 100 : 0;
  const occupiedPercent = calculatedTotal > 0 ? (occupiedCount / calculatedTotal) * 100 : 0;
  const uncertainPercent = calculatedTotal > 0 ? (uncertainCount / calculatedTotal) * 100 : 0;

  return (
    <div className="bg-white p-5 rounded-2xl border border-[#E5E7EB] shadow-xs space-y-4">
      <div className="flex items-center justify-between">
        <h4 className="text-xs font-bold text-[#09090B] uppercase tracking-wider">
          Live Space Availability
        </h4>
        <span className="text-xs font-semibold text-[#71717A] tabular-nums">
          Total Capacity: <strong className="text-[#09090B]">{calculatedTotal} bays</strong>
        </span>
      </div>

      {/* Progress Bar — Green / Red / Yellow */}
      <div className="h-2.5 w-full bg-[#F3F4F6] rounded-full overflow-hidden flex">
        <div
          style={{ width: `${emptyPercent}%` }}
          className="bg-[#16A34A] transition-all duration-300"
          title={`Available: ${emptyCount} (${emptyPercent.toFixed(0)}%)`}
        />
        <div
          style={{ width: `${occupiedPercent}%` }}
          className="bg-[#DC2626] transition-all duration-300"
          title={`Occupied: ${occupiedCount} (${occupiedPercent.toFixed(0)}%)`}
        />
        <div
          style={{ width: `${uncertainPercent}%` }}
          className="bg-[#EAB308] transition-all duration-300"
          title={`Uncertain: ${uncertainCount} (${uncertainPercent.toFixed(0)}%)`}
        />
      </div>

      {/* Metrics Row */}
      <div className="grid grid-cols-3 gap-2.5 text-center tabular-nums">
        <div className="p-3 rounded-xl bg-emerald-50/70 border border-emerald-200">
          <p className="text-2xl font-extrabold text-[#16A34A] leading-tight">
            {emptyCount}
          </p>
          <p className="text-[11px] font-semibold text-[#15803D] mt-0.5">
            Available
          </p>
        </div>

        <div className="p-3 rounded-xl bg-red-50/70 border border-red-200">
          <p className="text-2xl font-extrabold text-[#DC2626] leading-tight">
            {occupiedCount}
          </p>
          <p className="text-[11px] font-semibold text-[#B91C1C] mt-0.5">
            Occupied
          </p>
        </div>

        <div className="p-3 rounded-xl bg-yellow-50/80 border border-yellow-300">
          <p className="text-2xl font-extrabold text-[#CA8A04] leading-tight">
            {uncertainCount}
          </p>
          <p className="text-[11px] font-semibold text-[#A16207] mt-0.5">
            Uncertain
          </p>
        </div>
      </div>
    </div>
  );
}

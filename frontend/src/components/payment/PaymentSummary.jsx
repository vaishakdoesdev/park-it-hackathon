import { formatCurrency } from '../../utils/formatters';
import { ShieldCheck } from 'lucide-react';

export default function PaymentSummary({
  location,
  selectedSlotNumber = '',
  durationHours = 2,
  hourlyRate = 30.0,
}) {
  const subtotal = durationHours * hourlyRate;
  const taxes = Math.round(subtotal * 0.18 * 100) / 100;
  const total = subtotal + taxes;

  return (
    <div className="bg-white p-5 rounded-[20px] border border-[#D6E6FF] shadow-xs space-y-4">
      <h4 className="text-xs font-bold text-[#526580] uppercase tracking-wider pb-3 border-b border-[#D6E6FF]">
        Price Breakdown (INR)
      </h4>

      <div className="space-y-3 text-xs">
        <div className="flex items-center justify-between text-[#526580]">
          <span>Parking Hub</span>
          <span className="font-semibold text-[#172B46] text-right">
            {location?.name || 'Selected Location'}
          </span>
        </div>

        {selectedSlotNumber && (
          <div className="flex items-center justify-between text-[#526580]">
            <span>Selected Slot</span>
            <span className="font-mono font-bold text-[#16A34A]">{selectedSlotNumber}</span>
          </div>
        )}

        <div className="flex items-center justify-between text-[#526580] tabular-nums">
          <span>
            Parking Tariff ({durationHours} {durationHours === 1 ? 'hr' : 'hrs'} ×{' '}
            {formatCurrency(hourlyRate)})
          </span>
          <span className="font-semibold text-[#172B46]">{formatCurrency(subtotal)}</span>
        </div>

        <div className="flex items-center justify-between text-[#526580] tabular-nums">
          <span>GST (18%)</span>
          <span className="font-semibold text-[#172B46]">{formatCurrency(taxes)}</span>
        </div>

        <div className="p-3.5 rounded-2xl bg-[#EAF3FF] border border-[#D6E6FF] text-[#172B46] flex items-center justify-between text-sm tabular-nums">
          <span className="font-bold">Total Payable</span>
          <span className="text-xl font-extrabold text-[#1769D2]">{formatCurrency(total)}</span>
        </div>
      </div>

      <div className="flex items-center gap-2 text-[11px] text-[#526580]">
        <ShieldCheck className="w-4 h-4 text-[#1769D2] shrink-0" />
        <span>Demo checkout active. No real bank accounts are debited.</span>
      </div>
    </div>
  );
}

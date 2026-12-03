import { CheckCircle } from 'lucide-react';
import { formatCurrency, formatDateTime } from '../../utils/formatters';

export default function ParkingHistoryTable({ sessions = [], onViewDetails }) {
  return (
    <div className="bg-white rounded-2xl border border-[#E5E7EB] shadow-xs overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="bg-[#F6F6F6] text-[#71717A] uppercase tracking-wider font-bold border-b border-[#E5E7EB]">
            <tr>
              <th className="py-3.5 px-4">Booking &amp; Driver</th>
              <th className="py-3.5 px-4">Parking Hub</th>
              <th className="py-3.5 px-4">Entry</th>
              <th className="py-3.5 px-4">Duration</th>
              <th className="py-3.5 px-4">Amount</th>
              <th className="py-3.5 px-4">Status</th>
              <th className="py-3.5 px-4 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#E5E7EB] text-[#09090B]">
            {sessions.map((sess) => (
              <tr key={sess.id} className="hover:bg-[#FAFAFA] transition-colors">
                <td className="py-3.5 px-4 font-semibold">
                  <span className="font-mono text-[#09090B] font-bold block">{sess.bookingId || sess.id}</span>
                  <span className="text-[11px] text-[#52525B] block">{sess.driverName}</span>
                  {sess.slotNumber && (
                    <span className="block text-[10px] text-[#71717A] font-normal">
                      Bay {sess.slotNumber}
                    </span>
                  )}
                </td>
                <td className="py-3.5 px-4 font-semibold">
                  {sess.locationName}
                  <span className="block text-[10px] text-[#71717A] font-normal truncate max-w-[200px]">
                    {sess.locationAddress}
                  </span>
                </td>
                <td className="py-3.5 px-4 text-[#71717A]">
                  {formatDateTime(sess.entryTime)}
                </td>
                <td className="py-3.5 px-4 font-semibold tabular-nums">
                  {sess.durationMinutes} min
                </td>
                <td className="py-3.5 px-4 font-extrabold text-[#09090B] text-sm tabular-nums">
                  {formatCurrency(sess.amountPaid || sess.estimatedAmount)}
                </td>
                <td className="py-3.5 px-4">
                  <span
                    className={`inline-flex items-center gap-1 text-[10px] font-bold px-2.5 py-0.5 rounded-full border ${
                      sess.status === 'ACTIVE'
                        ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                        : 'bg-[#F3F4F6] text-[#52525B] border-[#E5E7EB]'
                    }`}
                  >
                    <CheckCircle className="w-3 h-3" />
                    {sess.status}
                  </span>
                </td>
                <td className="py-3.5 px-4 text-right">
                  <button
                    type="button"
                    onClick={() => onViewDetails(sess)}
                    className="text-xs font-semibold text-[#09090B] hover:underline cursor-pointer"
                  >
                    {sess.status === 'ACTIVE' ? 'Details' : 'Receipt'}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

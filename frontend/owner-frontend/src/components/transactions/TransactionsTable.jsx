import React from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';

function StatusPill({ value }) {
  const norm = String(value || '').toUpperCase();
  let cls = 'bg-soft text-textSoft';

  if (['PAID', 'COMPLETED', 'CONFIRMED', 'SUCCESS'].includes(norm)) {
    cls = 'bg-success-fill text-success';
  } else if (['CHECKED_IN', 'CHECKED IN'].includes(norm)) {
    cls = 'bg-sky/60 text-navy';
  } else if (['PENDING', 'NEEDS_REVIEW'].includes(norm)) {
    cls = 'bg-warning-fill text-midnight';
  } else if (['FAILED', 'EXPIRED', 'OFFLINE'].includes(norm)) {
    cls = 'bg-error-fill text-error';
  } else if (['CANCELLED', 'REFUNDED'].includes(norm)) {
    cls = 'bg-stopped-fill text-textSoft';
  }

  const label = norm
    .replace(/_/g, ' ')
    .toLowerCase()
    .replace(/\b\w/g, (c) => c.toUpperCase());

  return (
    <span className={`inline-flex items-center px-2.5 h-6 rounded-full text-xs font-semibold whitespace-nowrap ${cls}`}>
      {label || '—'}
    </span>
  );
}

export default function TransactionsTable({
  transactions,
  loading,
  page,
  totalPages,
  onPageChange,
  onSelectBooking,
}) {
  if (loading) {
    return (
      <div className="bg-white dark:bg-darkCard border border-borderLight dark:border-darkBorder rounded-card overflow-hidden">
        <div className="p-4 space-y-3">
          {Array.from({ length: 6 }).map((_, idx) => (
            <div
              key={idx}
              className="h-12 rounded-lg bg-soft dark:bg-darkSoft animate-pulse"
            />
          ))}
        </div>
      </div>
    );
  }

  if (!transactions || transactions.length === 0) {
    return (
      <div className="bg-white dark:bg-darkCard border border-borderLight dark:border-darkBorder rounded-card py-16 px-6 flex flex-col items-center justify-center text-center">
        <img
          src="/logo.png"
          alt="PARKit vintage car"
          className="h-16 w-16 object-contain opacity-80 mb-4"
        />
        <p className="font-heading font-semibold text-base text-midnight dark:text-white">
          No bookings yet.
        </p>
        <p className="text-sm text-textSoft dark:text-darkTextSoft mt-1 max-w-sm">
          They will show up here as drivers book and pay for parking spaces.
        </p>
      </div>
    );
  }

  return (
    <div className="bg-white dark:bg-darkCard border border-borderLight dark:border-darkBorder rounded-card overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="bg-soft dark:bg-darkSoft border-b border-borderLight dark:border-darkBorder">
              <th className="px-4 py-3 text-[13px] font-semibold text-textSoft dark:text-darkTextSoft">Booking ID</th>
              <th className="px-4 py-3 text-[13px] font-semibold text-textSoft dark:text-darkTextSoft">Driver</th>
              <th className="px-4 py-3 text-[13px] font-semibold text-textSoft dark:text-darkTextSoft">Space</th>
              <th className="px-4 py-3 text-[13px] font-semibold text-textSoft dark:text-darkTextSoft">Date</th>
              <th className="px-4 py-3 text-[13px] font-semibold text-textSoft dark:text-darkTextSoft">Start – End</th>
              <th className="px-4 py-3 text-[13px] font-semibold text-textSoft dark:text-darkTextSoft">Duration</th>
              <th className="px-4 py-3 text-[13px] font-semibold text-textSoft dark:text-darkTextSoft text-right">Amount</th>
              <th className="px-4 py-3 text-[13px] font-semibold text-textSoft dark:text-darkTextSoft">Payment</th>
              <th className="px-4 py-3 text-[13px] font-semibold text-textSoft dark:text-darkTextSoft">Booking status</th>
            </tr>
          </thead>
          <tbody>
            {transactions.map((tx) => (
              <tr
                key={tx.booking_id || tx.id}
                onClick={() => onSelectBooking(tx)}
                tabIndex={0}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    onSelectBooking(tx);
                  }
                }}
                className="h-14 border-b border-borderLight/70 dark:border-darkBorder last:border-none hover:bg-mist/60 dark:hover:bg-darkSoft cursor-pointer transition-colors duration-150"
              >
                <td className="px-4 text-sm font-bold text-midnight dark:text-white whitespace-nowrap">
                  {tx.booking_id || tx.id}
                </td>
                <td className="px-4 text-sm">
                  <div className="font-medium text-midnight dark:text-white">
                    {tx.driver_name || 'Driver'}
                  </div>
                  <div className="text-xs text-textSoft dark:text-darkTextSoft">
                    {tx.driver_email || tx.driver_phone || ''}
                  </div>
                </td>
                <td className="px-4 text-sm font-semibold text-midnight dark:text-white whitespace-nowrap">
                  {tx.space_id || tx.slot_id || '—'}
                </td>
                <td className="px-4 text-sm text-midnight dark:text-white whitespace-nowrap tabular-nums">
                  {tx.booking_date || '—'}
                </td>
                <td className="px-4 text-sm text-textSoft dark:text-darkTextSoft whitespace-nowrap tabular-nums">
                  {tx.start_time && tx.end_time ? `${tx.start_time} – ${tx.end_time}` : '—'}
                </td>
                <td className="px-4 text-sm text-textSoft dark:text-darkTextSoft whitespace-nowrap">
                  {tx.duration || '—'}
                </td>
                <td className="px-4 text-sm font-semibold text-midnight dark:text-white text-right whitespace-nowrap tabular-nums">
                  ₹{Number(tx.amount || 0).toLocaleString('en-IN')}
                </td>
                <td className="px-4 whitespace-nowrap">
                  <StatusPill value={tx.payment_status} />
                </td>
                <td className="px-4 whitespace-nowrap">
                  <StatusPill value={tx.booking_status} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="px-4 py-3 border-t border-borderLight dark:border-darkBorder flex items-center justify-between text-xs text-textSoft dark:text-darkTextSoft">
          <span>
            Page {page} of {totalPages}
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => onPageChange(page - 1)}
              className="h-8 px-3 rounded-button border border-borderLight dark:border-darkBorder inline-flex items-center gap-1 disabled:opacity-40 hover:bg-mist dark:hover:bg-darkSoft"
            >
              <ChevronLeft className="h-4 w-4" />
              Previous
            </button>
            <button
              type="button"
              disabled={page >= totalPages}
              onClick={() => onPageChange(page + 1)}
              className="h-8 px-3 rounded-button border border-borderLight dark:border-darkBorder inline-flex items-center gap-1 disabled:opacity-40 hover:bg-mist dark:hover:bg-darkSoft"
            >
              Next
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

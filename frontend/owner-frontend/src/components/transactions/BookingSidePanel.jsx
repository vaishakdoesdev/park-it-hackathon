import React, { useEffect } from 'react';
import { X, CheckCircle2, Clock } from 'lucide-react';

export default function BookingSidePanel({ booking, onClose }) {
  useEffect(() => {
    const onKeyDown = (e) => {
      if (e.key === 'Escape') onClose();
    };
    if (booking) window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [booking, onClose]);

  if (!booking) return null;

  const timeline = [
    { label: 'Booked', time: booking.created_at || booking.booking_date, done: true },
    { label: 'Paid', time: booking.paid_at, done: String(booking.payment_status).toUpperCase() === 'PAID' },
    {
      label: 'Checked in',
      time: booking.checked_in_at,
      done: Boolean(booking.checked_in_at) || ['CHECKED_IN', 'COMPLETED'].includes(String(booking.booking_status).toUpperCase()),
    },
    {
      label: 'Completed',
      time: booking.completed_at,
      done: String(booking.booking_status).toUpperCase() === 'COMPLETED',
    },
  ];

  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <div
        onClick={onClose}
        aria-hidden="true"
        className="fixed inset-0 bg-midnight/35 backdrop-blur-[1px]"
      />

      <aside
        role="dialog"
        aria-modal="true"
        aria-labelledby="booking-panel-title"
        className="relative z-10 w-full max-w-[420px] h-full bg-white dark:bg-darkCard shadow-panel flex flex-col animate-slide-in-right"
      >
        <div className="px-6 py-5 border-b border-borderLight dark:border-darkBorder flex items-center justify-between">
          <h2
            id="booking-panel-title"
            className="font-heading font-bold text-lg text-midnight dark:text-white"
          >
            Booking {booking.booking_id || booking.id}
          </h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close booking details"
            className="h-9 w-9 rounded-full flex items-center justify-center text-textSoft hover:bg-mist dark:hover:bg-darkSoft"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {/* Group 1: Driver */}
          <div className="space-y-2">
            <h3 className="font-heading font-semibold text-xs uppercase tracking-wider text-textSoft dark:text-darkTextSoft">
              Driver
            </h3>
            <div className="p-4 rounded-xl bg-paper dark:bg-darkSoft border border-borderLight dark:border-darkBorder space-y-1">
              <p className="font-semibold text-sm text-midnight dark:text-white">
                {booking.driver_name || 'Driver'}
              </p>
              <p className="text-xs text-textSoft dark:text-darkTextSoft">
                {booking.driver_email || booking.driver_phone || 'No contact provided'}
              </p>
            </div>
          </div>

          {/* Group 2: Booking */}
          <div className="space-y-2">
            <h3 className="font-heading font-semibold text-xs uppercase tracking-wider text-textSoft dark:text-darkTextSoft">
              Booking
            </h3>
            <div className="p-4 rounded-xl bg-paper dark:bg-darkSoft border border-borderLight dark:border-darkBorder grid grid-cols-2 gap-3 text-xs">
              <div>
                <span className="text-textSoft dark:text-darkTextSoft block">Space</span>
                <span className="font-semibold text-midnight dark:text-white">
                  {booking.space_id || booking.slot_id || '—'}
                </span>
              </div>
              <div>
                <span className="text-textSoft dark:text-darkTextSoft block">Date</span>
                <span className="font-semibold text-midnight dark:text-white">
                  {booking.booking_date || '—'}
                </span>
              </div>
              <div>
                <span className="text-textSoft dark:text-darkTextSoft block">Start – End</span>
                <span className="font-semibold text-midnight dark:text-white">
                  {booking.start_time && booking.end_time ? `${booking.start_time} – ${booking.end_time}` : '—'}
                </span>
              </div>
              <div>
                <span className="text-textSoft dark:text-darkTextSoft block">Duration</span>
                <span className="font-semibold text-midnight dark:text-white">
                  {booking.duration || '—'}
                </span>
              </div>
            </div>
          </div>

          {/* Group 3: Payment & status */}
          <div className="space-y-2">
            <h3 className="font-heading font-semibold text-xs uppercase tracking-wider text-textSoft dark:text-darkTextSoft">
              Payment and status
            </h3>
            <div className="p-4 rounded-xl bg-paper dark:bg-darkSoft border border-borderLight dark:border-darkBorder grid grid-cols-2 gap-3 text-xs">
              <div>
                <span className="text-textSoft dark:text-darkTextSoft block">Amount</span>
                <span className="font-heading font-bold text-base text-midnight dark:text-white tabular-nums">
                  ₹{Number(booking.amount || 0).toLocaleString('en-IN')}
                </span>
              </div>
              <div>
                <span className="text-textSoft dark:text-darkTextSoft block">Payment status</span>
                <span className="font-semibold text-midnight dark:text-white">
                  {booking.payment_status || '—'}
                </span>
              </div>
              <div>
                <span className="text-textSoft dark:text-darkTextSoft block">Check-in</span>
                <span className="font-semibold text-midnight dark:text-white">
                  {booking.check_in_status || (booking.checked_in_at ? 'Checked In' : 'Not checked in')}
                </span>
              </div>
              <div>
                <span className="text-textSoft dark:text-darkTextSoft block">Booking status</span>
                <span className="font-semibold text-midnight dark:text-white">
                  {booking.booking_status || '—'}
                </span>
              </div>
            </div>
          </div>

          {/* Timeline */}
          <div className="space-y-3">
            <h3 className="font-heading font-semibold text-xs uppercase tracking-wider text-textSoft dark:text-darkTextSoft">
              Timeline
            </h3>
            <ol className="space-y-3">
              {timeline.map((step) => (
                <li key={step.label} className="flex items-center justify-between text-xs">
                  <div className="flex items-center gap-2.5">
                    {step.done ? (
                      <CheckCircle2 className="h-4 w-4 text-success shrink-0" />
                    ) : (
                      <Clock className="h-4 w-4 text-textFaint shrink-0" />
                    )}
                    <span className={step.done ? 'font-semibold text-midnight dark:text-white' : 'text-textFaint'}>
                      {step.label}
                    </span>
                  </div>
                  <span className="text-textSoft dark:text-darkTextSoft tabular-nums">
                    {step.time || '—'}
                  </span>
                </li>
              ))}
            </ol>
          </div>
        </div>

        <div className="p-6 border-t border-borderLight dark:border-darkBorder">
          <button
            type="button"
            onClick={onClose}
            className="w-full h-11 rounded-button border border-borderLight dark:border-darkBorder font-heading font-semibold text-sm text-midnight dark:text-white hover:bg-mist dark:hover:bg-darkSoft"
          >
            Close
          </button>
        </div>
      </aside>
    </div>
  );
}

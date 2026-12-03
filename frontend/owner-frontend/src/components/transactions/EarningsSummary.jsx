import React from 'react';

function formatMoney(amount, currency = 'INR') {
  if (amount === null || amount === undefined || Number.isNaN(Number(amount))) {
    return '₹ —';
  }
  const symbol = currency.toUpperCase() === 'USD' ? '$' : '₹ ';
  return `${symbol}${Number(amount).toLocaleString('en-IN')}`;
}

export default function EarningsSummary({
  earnings,
  loading,
  selectedMonth,
  onMonthChange,
}) {
  const totalAmount = loading ? null : earnings?.total_earnings ?? null;
  const currency = earnings?.currency || 'INR';
  const bookingsCount = loading ? '—' : earnings?.bookings_count ?? 0;
  const successfulPayments = loading ? '—' : earnings?.successful_payments ?? 0;
  const dailySeries = Array.isArray(earnings?.daily_earnings) ? earnings.daily_earnings : [];
  const maxDaily = dailySeries.reduce((m, d) => Math.max(m, d.amount || 0), 0);

  return (
    <section aria-label="Monthly earnings summary" className="space-y-4">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Wide Navy Card: Total earnings this month */}
        <div className="lg:col-span-6 bg-navy text-white rounded-card p-6 flex flex-col justify-between">
          <div className="flex items-center justify-between gap-3">
            <span className="text-[13px] font-semibold text-sky">
              Total earnings this month
            </span>
            <input
              type="month"
              aria-label="Select month"
              value={selectedMonth}
              onChange={(e) => onMonthChange(e.target.value)}
              className="h-8 px-2.5 rounded-lg bg-white/10 border border-white/20 text-xs font-medium text-white cursor-pointer"
            />
          </div>

          <div className="my-4 font-heading font-extrabold text-[40px] leading-[44px] tabular-nums">
            {formatMoney(totalAmount, currency)}
          </div>

          <p className="text-xs text-white/75">
            Added up from successful, verified payments (net of refunds &amp; cancellations).
          </p>
        </div>

        {/* Smaller White Card 1: Bookings this month */}
        <div className="lg:col-span-3 bg-white dark:bg-darkCard border border-borderLight dark:border-darkBorder rounded-card p-6 flex flex-col justify-between">
          <span className="text-[13px] font-semibold text-textSoft dark:text-darkTextSoft">
            Bookings this month
          </span>
          <div className="my-4 font-heading font-extrabold text-[40px] leading-[44px] text-midnight dark:text-white tabular-nums">
            {bookingsCount}
          </div>
          <p className="text-xs text-textSoft dark:text-darkTextSoft">
            Total reservations recorded
          </p>
        </div>

        {/* Smaller White Card 2: Successful payments */}
        <div className="lg:col-span-3 bg-white dark:bg-darkCard border border-borderLight dark:border-darkBorder rounded-card p-6 flex flex-col justify-between">
          <span className="text-[13px] font-semibold text-textSoft dark:text-darkTextSoft">
            Successful payments
          </span>
          <div className="my-4 font-heading font-extrabold text-[40px] leading-[44px] text-success tabular-nums">
            {successfulPayments}
          </div>
          <p className="text-xs text-textSoft dark:text-darkTextSoft">
            Verified completed transactions
          </p>
        </div>
      </div>

      {/* Optional Daily Earnings Bar Chart */}
      {dailySeries.length > 0 && maxDaily > 0 && (
        <div className="bg-white dark:bg-darkCard border border-borderLight dark:border-darkBorder rounded-card p-5">
          <div className="flex items-center justify-between mb-3">
            <h3 className="font-heading font-semibold text-sm text-midnight dark:text-white">
              Daily earnings
            </h3>
            <span className="text-xs text-textSoft dark:text-darkTextSoft">
              Highest day highlighted in navy
            </span>
          </div>
          <div className="flex items-end gap-1.5 h-24 pt-2">
            {dailySeries.map((d) => {
              const pct = Math.max(6, Math.round(((d.amount || 0) / maxDaily) * 100));
              const isMax = d.amount === maxDaily;
              return (
                <div
                  key={d.day}
                  title={`${d.day}: ${formatMoney(d.amount, currency)}`}
                  className="flex-1 flex flex-col items-center justify-end h-full group"
                >
                  <div
                    style={{ height: `${pct}%` }}
                    className={`w-full rounded-t transition-colors duration-150 ${
                      isMax ? 'bg-navy dark:bg-signal' : 'bg-sky hover:bg-signal/70'
                    }`}
                  />
                </div>
              );
            })}
          </div>
        </div>
      )}
    </section>
  );
}

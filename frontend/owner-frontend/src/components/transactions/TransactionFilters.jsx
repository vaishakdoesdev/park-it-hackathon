import React from 'react';
import { Search, Download, X } from 'lucide-react';

export default function TransactionFilters({
  filters,
  onChange,
  onClearFilter,
  spaces,
  onExportCsv,
}) {
  const activeChips = [];
  if (filters.search) activeChips.push({ key: 'search', label: `Search: "${filters.search}"` });
  if (filters.dateFrom) activeChips.push({ key: 'dateFrom', label: `From: ${filters.dateFrom}` });
  if (filters.dateTo) activeChips.push({ key: 'dateTo', label: `To: ${filters.dateTo}` });
  if (filters.paymentStatus) activeChips.push({ key: 'paymentStatus', label: `Payment: ${filters.paymentStatus}` });
  if (filters.bookingStatus) activeChips.push({ key: 'bookingStatus', label: `Booking: ${filters.bookingStatus}` });
  if (filters.spaceId) activeChips.push({ key: 'spaceId', label: `Space: ${filters.spaceId}` });

  return (
    <div className="space-y-3">
      <div className="bg-white dark:bg-darkCard border border-borderLight dark:border-darkBorder rounded-card p-4 flex flex-wrap items-center gap-3">
        {/* Search */}
        <div className="relative flex-1 min-w-[220px]">
          <Search className="h-4 w-4 text-textSoft absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            aria-label="Search booking, driver, or space"
            placeholder="Search booking, driver, space"
            value={filters.search}
            onChange={(e) => onChange('search', e.target.value)}
            className="w-full h-10 pl-9 pr-3 rounded-button bg-soft dark:bg-darkSoft border border-borderLight dark:border-darkBorder text-sm text-midnight dark:text-white placeholder:text-textFaint"
          />
        </div>

        {/* Date From */}
        <input
          type="date"
          aria-label="Start date"
          value={filters.dateFrom}
          onChange={(e) => onChange('dateFrom', e.target.value)}
          className="h-10 px-3 rounded-button bg-soft dark:bg-darkSoft border border-borderLight dark:border-darkBorder text-xs font-medium text-midnight dark:text-white"
        />

        {/* Payment Status */}
        <select
          aria-label="Filter by payment status"
          value={filters.paymentStatus}
          onChange={(e) => onChange('paymentStatus', e.target.value)}
          className="h-10 px-3 rounded-button bg-soft dark:bg-darkSoft border border-borderLight dark:border-darkBorder text-xs font-medium text-midnight dark:text-white"
        >
          <option value="">All payments</option>
          <option value="PAID">Paid</option>
          <option value="PENDING">Pending</option>
          <option value="FAILED">Failed</option>
          <option value="REFUNDED">Refunded</option>
        </select>

        {/* Booking Status */}
        <select
          aria-label="Filter by booking status"
          value={filters.bookingStatus}
          onChange={(e) => onChange('bookingStatus', e.target.value)}
          className="h-10 px-3 rounded-button bg-soft dark:bg-darkSoft border border-borderLight dark:border-darkBorder text-xs font-medium text-midnight dark:text-white"
        >
          <option value="">All bookings</option>
          <option value="CONFIRMED">Confirmed</option>
          <option value="CHECKED_IN">Checked In</option>
          <option value="COMPLETED">Completed</option>
          <option value="CANCELLED">Cancelled</option>
          <option value="EXPIRED">Expired</option>
        </select>

        {/* Space */}
        <select
          aria-label="Filter by parking space"
          value={filters.spaceId}
          onChange={(e) => onChange('spaceId', e.target.value)}
          className="h-10 px-3 rounded-button bg-soft dark:bg-darkSoft border border-borderLight dark:border-darkBorder text-xs font-medium text-midnight dark:text-white"
        >
          <option value="">All spaces</option>
          {spaces.map((s) => (
            <option key={s.id} value={s.id}>
              {s.id}
            </option>
          ))}
        </select>

        {/* Export CSV */}
        <button
          type="button"
          onClick={onExportCsv}
          className="h-10 px-4 rounded-button bg-mist hover:bg-sky/50 text-navy font-heading font-semibold text-xs inline-flex items-center gap-2 transition-colors duration-150"
        >
          <Download className="h-4 w-4" />
          <span>Export CSV</span>
        </button>
      </div>

      {/* Removable Active Filter Chips */}
      {activeChips.length > 0 && (
        <div className="flex flex-wrap items-center gap-2">
          {activeChips.map((chip) => (
            <button
              key={chip.key}
              type="button"
              onClick={() => onClearFilter(chip.key)}
              className="inline-flex items-center gap-1.5 px-3 h-7 rounded-full bg-mist text-navy text-xs font-semibold hover:bg-sky/50"
            >
              <span>{chip.label}</span>
              <X className="h-3.5 w-3.5" />
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

import React from 'react';
import { useOwner } from '../../context/OwnerContext';

export default function OverviewStats({ onJumpToReview }) {
  const { stats, cameraStatus, loadingDashboard } = useOwner();

  const cards = [
    {
      label: 'Total spaces',
      value: loadingDashboard && stats.total === 0 ? '—' : stats.total,
      help: 'Calibrated bays',
      dotColor: null,
      highlight: false,
      onClick: null,
    },
    {
      label: 'Available',
      value: loadingDashboard && stats.total === 0 ? '—' : stats.available,
      help: 'Open for booking',
      dotColor: 'bg-success',
      highlight: false,
      onClick: null,
    },
    {
      label: 'Occupied',
      value: loadingDashboard && stats.total === 0 ? '—' : stats.occupied,
      help: 'Vehicles parked',
      dotColor: 'bg-error',
      highlight: false,
      onClick: null,
    },
    {
      label: 'Needs review',
      value: loadingDashboard && stats.total === 0 ? '—' : stats.needsReview,
      help: stats.needsReview > 0 ? 'Click to review' : 'All clear',
      dotColor: 'bg-warning',
      highlight: stats.needsReview > 0,
      onClick: stats.needsReview > 0 ? onJumpToReview : null,
    },
    {
      label: 'Active bookings',
      value: loadingDashboard && stats.total === 0 ? '—' : stats.activeBookings,
      help: 'Driver passes',
      dotColor: 'bg-booked',
      highlight: false,
      onClick: null,
    },
  ];

  return (
    <section aria-label="Lot overview" className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4 sm:gap-6">
      {cards.map((c) => {
        const Tag = c.onClick ? 'button' : 'div';
        return (
          <Tag
            key={c.label}
            type={c.onClick ? 'button' : undefined}
            onClick={c.onClick || undefined}
            className={`text-left rounded-card p-5 border transition-colors duration-150 ${
              c.highlight
                ? 'bg-warning-fill/80 dark:bg-warning/15 border-warning/50 hover:bg-warning-fill cursor-pointer'
                : 'bg-white dark:bg-darkCard border-borderLight dark:border-darkBorder'
            }`}
          >
            <div className="flex items-center gap-2 mb-2">
              {c.dotColor && <span className={`h-2.5 w-2.5 rounded-full shrink-0 ${c.dotColor}`} />}
              <span className="text-[13px] leading-[18px] font-semibold text-textSoft dark:text-darkTextSoft truncate">
                {c.label}
              </span>
            </div>
            <div className="font-heading font-extrabold text-[34px] xl:text-[40px] leading-[44px] text-midnight dark:text-white tabular-nums">
              {c.value}
            </div>
            <p className="text-[12px] leading-[16px] text-textSoft dark:text-darkTextSoft mt-1 truncate">
              {c.help}
            </p>
          </Tag>
        );
      })}

      {/* 6th Card: Camera Status */}
      <div className="rounded-card p-5 border bg-white dark:bg-darkCard border-borderLight dark:border-darkBorder">
        <div className="flex items-center gap-2 mb-2">
          <span
            className={`h-2.5 w-2.5 rounded-full shrink-0 ${
              cameraStatus.connected ? 'bg-success' : 'bg-error'
            }`}
          />
          <span className="text-[13px] leading-[18px] font-semibold text-textSoft dark:text-darkTextSoft truncate">
            Camera status
          </span>
        </div>
        <div
          className={`font-heading font-extrabold text-[22px] xl:text-[24px] leading-[44px] truncate ${
            cameraStatus.connected ? 'text-success' : 'text-error'
          }`}
        >
          {cameraStatus.connected ? 'Connected' : 'Offline'}
        </div>
        <p className="text-[12px] leading-[16px] text-textSoft dark:text-darkTextSoft mt-1 truncate">
          {cameraStatus.name || 'Camera 01'}
        </p>
      </div>
    </section>
  );
}

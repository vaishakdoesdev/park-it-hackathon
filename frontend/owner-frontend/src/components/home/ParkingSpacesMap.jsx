import React, { useState } from 'react';
import { Car, Clock, Ticket, Pause, Lock } from 'lucide-react';
import { useOwner } from '../../context/OwnerContext';

const PHYSICAL_STYLES = {
  available: {
    label: 'Available',
    card: 'bg-success-fill border-success text-midnight',
    iconColor: 'text-success',
    Icon: Car,
  },
  occupied: {
    label: 'Occupied',
    card: 'bg-error-fill border-error text-midnight',
    iconColor: 'text-error',
    Icon: Car,
  },
  review: {
    label: 'Needs review',
    card: 'bg-warning-fill border-warning space-striped-review animate-review-pulse text-midnight',
    iconColor: 'text-warning',
    Icon: Clock,
  },
  unknown: {
    label: 'Waiting for camera',
    card: 'bg-soft border-borderLight text-textSoft',
    iconColor: 'text-textSoft',
    Icon: Clock,
  },
};

const BOOKING_BADGE = {
  booked: {
    label: 'Booked',
    bg: 'bg-booked-fill border-booked text-midnight',
    Icon: Ticket,
  },
  stopped: {
    label: 'Bookings stopped',
    bg: 'bg-stopped-fill border-stopped text-midnight',
    Icon: Pause,
  },
  reserved: {
    label: 'Reserved by owner',
    bg: 'bg-reserved-fill border-reserved text-signal',
    Icon: Lock,
  },
};

function formatTimeAgo(iso) {
  if (!iso) return 'recently';
  const secs = Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 1000));
  if (secs < 60) return `${secs} s ago`;
  return `${Math.floor(secs / 60)} m ago`;
}

export default function ParkingSpacesMap({ selectedSpaceId, onSelectSpace, onReviewSpace }) {
  const { spaces } = useOwner();
  const [hoveredId, setHoveredId] = useState(null);

  // Group into rows of up to 5 bays for clean top-down plan
  const mid = Math.ceil(spaces.length / 2);
  const rowA = spaces.slice(0, mid);
  const rowB = spaces.slice(mid);

  const renderBay = (space) => {
    const phys = PHYSICAL_STYLES[space.physicalStatus] || PHYSICAL_STYLES.unknown;
    const badge = BOOKING_BADGE[space.bookingState];
    const PhysIcon = phys.Icon;
    const BadgeIcon = badge?.Icon;
    const isSelected = selectedSpaceId === space.id;
    const isStopped = space.bookingState === 'stopped';

    return (
      <div key={space.id} className="relative">
        <button
          type="button"
          onClick={() => onSelectSpace(space)}
          onMouseEnter={() => setHoveredId(space.id)}
          onMouseLeave={() => setHoveredId(null)}
          aria-label={`Space ${space.id}, ${phys.label}${badge ? `, ${badge.label}` : ''}`}
          className={`relative w-full min-w-[100px] h-[96px] rounded-space border-2 p-2.5 flex flex-col items-center justify-between transition-colors duration-250 ${
            phys.card
          } ${isStopped ? 'border-dashed' : ''} ${
            isSelected ? 'ring-2 ring-signal ring-offset-2 dark:ring-offset-darkCard' : ''
          }`}
        >
          <div className="w-full flex items-center justify-between">
            <span className="font-heading font-bold text-xs">{space.id}</span>
            {badge && BadgeIcon && (
              <span
                title={badge.label}
                className={`h-5 w-5 rounded-full border flex items-center justify-center ${badge.bg}`}
              >
                <BadgeIcon className="h-3 w-3" strokeWidth={2.2} />
              </span>
            )}
          </div>

          <PhysIcon
            className={`h-6 w-6 ${phys.iconColor}`}
            strokeWidth={2}
            fill={space.physicalStatus === 'occupied' ? 'currentColor' : 'none'}
          />

          <span className="text-[11px] font-semibold truncate w-full text-center">
            {phys.label}
          </span>
        </button>

        {/* Hover Tooltip */}
        {hoveredId === space.id && (
          <div className="pointer-events-none absolute -top-9 left-1/2 -translate-x-1/2 whitespace-nowrap z-30 px-2.5 py-1 rounded-lg bg-midnight text-white text-[11px] font-medium shadow-panel">
            {space.id} · {phys.label} · Updated {formatTimeAgo(space.updatedAt)}
          </div>
        )}
      </div>
    );
  };

  return (
    <section
      aria-label="Parking spaces map"
      className="bg-white dark:bg-darkCard border border-borderLight dark:border-darkBorder rounded-card p-5 sm:p-6"
    >
      <div className="flex flex-wrap items-center justify-between gap-4 mb-5">
        <div>
          <h2 className="font-heading font-bold text-[20px] leading-[26px] text-midnight dark:text-white">
            Parking spaces
          </h2>
          <p className="text-xs text-textSoft dark:text-darkTextSoft mt-0.5">
            Fill colour shows camera status. Corner badge shows booking control. Click any space to manage.
          </p>
        </div>

        {/* Legend */}
        <div className="flex flex-wrap items-center gap-3 text-xs text-midnight dark:text-white">
          <span className="inline-flex items-center gap-1.5">
            <span className="h-3 w-3 rounded bg-success-fill border border-success" />
            Available
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-3 w-3 rounded bg-error-fill border border-error" />
            Occupied
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-3 w-3 rounded bg-warning-fill border border-warning" />
            Needs review
          </span>
          <span className="inline-flex items-center gap-1.5">
            <Ticket className="h-3.5 w-3.5 text-booked" />
            Booked
          </span>
          <span className="inline-flex items-center gap-1.5">
            <Pause className="h-3.5 w-3.5 text-stopped" />
            Stopped
          </span>
          <span className="inline-flex items-center gap-1.5">
            <Lock className="h-3.5 w-3.5 text-signal" />
            Reserved
          </span>
        </div>
      </div>

      {spaces.length === 0 ? (
        <div className="py-12 text-center text-sm text-textSoft dark:text-darkTextSoft">
          Waiting for calibrated parking spaces from the backend…
        </div>
      ) : (
        <div className="rounded-xl bg-paper dark:bg-darkSoft border border-borderLight dark:border-darkBorder p-4 sm:p-6">
          {/* Entrance Indicator */}
          <div className="flex justify-center mb-4">
            <span className="px-4 py-1 rounded-full bg-white dark:bg-darkCard border border-borderLight dark:border-darkBorder text-[11px] font-semibold uppercase tracking-wider text-textSoft dark:text-darkTextSoft">
              Entrance
            </span>
          </div>

          {/* Row A */}
          <div className="flex items-center gap-3">
            <span className="w-6 text-xs font-heading font-bold text-textSoft dark:text-darkTextSoft">
              A
            </span>
            <div className="flex-1 grid grid-cols-2 sm:grid-cols-3 md:grid-cols-5 gap-3">
              {rowA.map(renderBay)}
            </div>
          </div>

          {/* Driving Lane */}
          <div className="my-4 flex items-center gap-3">
            <span className="w-6" />
            <div className="flex-1 border-t-2 border-dashed border-borderLight dark:border-darkBorder relative flex justify-center">
              <span className="-mt-2.5 px-3 bg-paper dark:bg-darkSoft text-[11px] font-medium text-textFaint">
                Driving lane
              </span>
            </div>
          </div>

          {/* Row B */}
          {rowB.length > 0 && (
            <div className="flex items-center gap-3">
              <span className="w-6 text-xs font-heading font-bold text-textSoft dark:text-darkTextSoft">
                B
              </span>
              <div className="flex-1 grid grid-cols-2 sm:grid-cols-3 md:grid-cols-5 gap-3">
                {rowB.map(renderBay)}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Contextual prompt if a yellow space is selected */}
      {selectedSpaceId &&
        spaces.find((s) => s.id === selectedSpaceId)?.physicalStatus === 'review' && (
          <div className="mt-4 flex items-center justify-between gap-3 p-3 rounded-xl bg-warning-fill/60 border border-warning/40 text-xs">
            <span className="font-medium text-midnight">
              Space <strong>{selectedSpaceId}</strong> needs your review.
            </span>
            <button
              type="button"
              onClick={() => onReviewSpace(spaces.find((s) => s.id === selectedSpaceId))}
              className="px-3 py-1.5 rounded-button bg-navy text-white font-heading font-semibold"
            >
              Review space {selectedSpaceId}
            </button>
          </div>
        )}
    </section>
  );
}

import React from 'react';
import { Activity } from 'lucide-react';
import { useOwner } from '../../context/OwnerContext';

function formatClock(iso) {
  if (!iso) return '';
  try {
    return new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  } catch {
    return '';
  }
}

export default function RecentActivityCard() {
  const { recentActivity } = useOwner();

  const dotClass = (kind) => {
    if (kind === 'success') return 'bg-success';
    if (kind === 'warning') return 'bg-warning';
    if (kind === 'error') return 'bg-error';
    return 'bg-signal';
  };

  return (
    <div className="bg-white dark:bg-darkCard border border-borderLight dark:border-darkBorder rounded-card p-5 sm:p-6">
      <div className="flex items-center justify-between mb-4">
        <h2 className="font-heading font-bold text-[20px] leading-[26px] text-midnight dark:text-white">
          Recent activity
        </h2>
        <Activity className="h-4 w-4 text-textSoft dark:text-darkTextSoft" />
      </div>

      {recentActivity.length === 0 ? (
        <p className="text-sm text-textSoft dark:text-darkTextSoft py-6 text-center">
          Live events such as bookings, check-ins, and reviews will appear here.
        </p>
      ) : (
        <ul className="space-y-3 max-h-[220px] overflow-y-auto pr-1">
          {recentActivity.slice(0, 8).map((item) => (
            <li
              key={item.id}
              className="flex items-center justify-between gap-3 text-sm py-1.5 border-b border-borderLight/60 dark:border-darkBorder last:border-none"
            >
              <div className="flex items-center gap-2.5 min-w-0">
                <span className={`h-2 w-2 rounded-full shrink-0 ${dotClass(item.kind)}`} />
                <span className="text-midnight dark:text-white truncate">{item.text}</span>
              </div>
              <span className="text-xs text-textFaint dark:text-darkTextFaint shrink-0 tabular-nums">
                {formatClock(item.time)}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

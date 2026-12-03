import { SLOT_STATUS } from '../../utils/constants';

export default function StatusBadge({ status, showDot = true, size = 'sm', className = '' }) {
  const normalized = status ? status.toUpperCase() : 'UNCERTAIN';

  let config = {
    badgeClass: 'bg-yellow-50 text-yellow-800 border-yellow-300',
    dotColor: 'bg-yellow-500',
    label: 'Uncertain',
  };

  if (normalized === SLOT_STATUS.EMPTY || normalized === 'AVAILABLE') {
    config = {
      badgeClass: 'bg-emerald-50 text-emerald-800 border-emerald-200',
      dotColor: 'bg-emerald-600',
      label: 'Available',
    };
  } else if (normalized === SLOT_STATUS.OCCUPIED || normalized === 'PARKED') {
    config = {
      badgeClass: 'bg-red-50 text-red-800 border-red-200',
      dotColor: 'bg-red-600',
      label: 'Occupied',
    };
  }

  const sizeClasses = {
    xs: 'px-2 py-0.5 text-[10px]',
    sm: 'px-2.5 py-1 text-xs',
    md: 'px-3 py-1.5 text-sm',
  };

  return (
    <span
      className={`inline-flex items-center gap-1.5 font-semibold rounded-full tracking-wide border transition-colors ${config.badgeClass} ${sizeClasses[size] || sizeClasses.sm} ${className}`}
    >
      {showDot && <span className={`w-1.5 h-1.5 rounded-full ${config.dotColor}`} />}
      {config.label}
    </span>
  );
}

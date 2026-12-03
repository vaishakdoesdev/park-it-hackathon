import Button from './Button';

export default function EmptyState({
  icon: Icon,
  title,
  description,
  actionLabel,
  onAction,
  className = '',
}) {
  return (
    <div className={`flex flex-col items-center justify-center p-8 sm:p-10 text-center rounded-[20px] border border-dashed border-[#D6E6FF] bg-white ${className}`}>
      {Icon && (
        <div className="w-12 h-12 rounded-2xl bg-[#EAF3FF] flex items-center justify-center text-[#1769D2] mb-4">
          <Icon className="w-5 h-5" />
        </div>
      )}
      <h3 className="text-base font-bold text-[#172B46] mb-1">
        {title}
      </h3>
      <p className="text-xs sm:text-sm text-[#526580] max-w-sm mb-5">
        {description}
      </p>
      {actionLabel && onAction && (
        <Button variant="primary" size="sm" onClick={onAction}>
          {actionLabel}
        </Button>
      )}
    </div>
  );
}

import React from 'react';
import { CheckCircle2, AlertTriangle, Info } from 'lucide-react';
import { useOwner } from '../../context/OwnerContext';

export default function Toast() {
  const { toast } = useOwner();
  if (!toast) return null;

  const Icon =
    toast.type === 'success'
      ? CheckCircle2
      : toast.type === 'warning'
      ? AlertTriangle
      : Info;

  const iconColor =
    toast.type === 'success'
      ? 'text-success'
      : toast.type === 'warning'
      ? 'text-warning'
      : 'text-signal';

  return (
    <div
      role="status"
      aria-live="polite"
      className="fixed bottom-6 right-6 z-50 animate-toast-in flex items-center gap-3 px-4 py-3 rounded-card bg-white dark:bg-darkCard border border-borderLight dark:border-darkBorder shadow-panel text-sm font-medium text-midnight dark:text-white max-w-sm"
    >
      <Icon className={`h-5 w-5 shrink-0 ${iconColor}`} strokeWidth={2} />
      <span>{toast.message}</span>
    </div>
  );
}

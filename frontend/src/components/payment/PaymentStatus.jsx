import { CheckCircle2, XCircle, AlertTriangle, Clock } from 'lucide-react';
import { PAYMENT_STATUS } from '../../utils/constants';

export default function PaymentStatus({ status }) {
  const configs = {
    [PAYMENT_STATUS.COMPLETED]: {
      icon: CheckCircle2,
      title: 'Payment Confirmed',
      color: 'text-emerald-700',
      bg: 'bg-emerald-50/70',
      border: 'border-emerald-200',
      desc: 'Transaction verified. Your QR check-in pass is ready below.',
    },
    [PAYMENT_STATUS.FAILED]: {
      icon: XCircle,
      title: 'Payment Unsuccessful',
      color: 'text-red-700',
      bg: 'bg-red-50/70',
      border: 'border-red-200',
      desc: 'The payment could not be processed. Please retry with another method.',
    },
    [PAYMENT_STATUS.PENDING]: {
      icon: Clock,
      title: 'Payment Processing',
      color: 'text-yellow-800',
      bg: 'bg-yellow-50/80',
      border: 'border-yellow-300',
      desc: 'Awaiting verification from the payment gateway.',
    },
    [PAYMENT_STATUS.CANCELLED]: {
      icon: AlertTriangle,
      title: 'Payment Cancelled',
      color: 'text-[#09090B]',
      bg: 'bg-[#F6F6F6]',
      border: 'border-[#E5E7EB]',
      desc: 'The checkout session was cancelled before completion.',
    },
  };

  const current = configs[status] || configs[PAYMENT_STATUS.PENDING];
  const Icon = current.icon;

  return (
    <div className={`p-6 rounded-2xl border text-center space-y-2 ${current.bg} ${current.border}`}>
      <div className={`w-12 h-12 rounded-2xl mx-auto flex items-center justify-center ${current.color} bg-white shadow-xs`}>
        <Icon className="w-6 h-6" />
      </div>
      <h3 className={`text-lg font-extrabold ${current.color}`}>{current.title}</h3>
      <p className="text-xs text-[#52525B] max-w-sm mx-auto">{current.desc}</p>
    </div>
  );
}

import { CreditCard, CheckCircle2, AlertCircle } from 'lucide-react';
import { formatCurrency, formatDateTime } from '../../utils/formatters';
import { PAYMENT_STATUS } from '../../utils/constants';

export default function PaymentCard({ payment, onViewReceipt }) {
  if (!payment) return null;

  const isSuccess = payment.status === PAYMENT_STATUS.COMPLETED;

  return (
    <div className="bg-white p-5 rounded-2xl border border-[#E5E7EB] hover:border-black shadow-xs hover:shadow-md transition-all space-y-3.5">
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded-xl bg-[#F3F4F6] text-[#09090B]">
            <CreditCard className="w-4 h-4" />
          </div>
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <h4 className="font-bold text-sm text-[#09090B]">
                {payment.locationName}
              </h4>
              {(payment.source === 'DEMO' || payment.source === 'DEMO DATA') && (
                <span className="px-1.5 py-0.5 rounded-md text-[9px] font-bold uppercase tracking-wider bg-[#F3F4F6] text-[#52525B]">
                  Demo
                </span>
              )}
            </div>
            <p className="text-xs text-[#71717A] font-mono mt-0.5">
              <strong className="text-[#09090B]">{payment.bookingId || payment.transactionId}</strong>
              {payment.driverName ? ` · ${payment.driverName}` : ''}
            </p>
          </div>
        </div>

        <div className="text-right tabular-nums">
          <span className="text-lg font-extrabold text-[#09090B] block">
            {formatCurrency(payment.amount)}
          </span>
          <span
            className={`inline-flex items-center gap-1 text-[10px] font-bold px-2 py-0.5 rounded-full mt-1 border ${
              isSuccess
                ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                : 'bg-red-50 text-red-700 border-red-200'
            }`}
          >
            {isSuccess ? <CheckCircle2 className="w-3 h-3" /> : <AlertCircle className="w-3 h-3" />}
            {payment.status}
          </span>
        </div>
      </div>

      <div className="p-2.5 rounded-xl bg-[#F6F6F6] border border-[#E5E7EB] text-[11px] flex flex-wrap items-center justify-between gap-2 text-[#71717A]">
        <span>
          Method: <strong className="text-[#09090B]">{payment.paymentMethod || 'UPI'}</strong>
        </span>
        <span>
          Date: <strong className="text-[#09090B]">{formatDateTime(payment.date)}</strong>
        </span>
      </div>

      <div className="flex items-center justify-between text-xs pt-1 border-t border-[#E5E7EB]">
        <span className="font-mono text-[10px] text-[#71717A] truncate max-w-[210px]">
          Ref: {payment.transactionId}
        </span>

        {onViewReceipt && (
          <button
            type="button"
            onClick={() => onViewReceipt(payment)}
            className="text-xs font-semibold text-[#09090B] hover:underline cursor-pointer"
          >
            View Receipt
          </button>
        )}
      </div>
    </div>
  );
}

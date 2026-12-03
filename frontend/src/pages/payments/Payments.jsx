import { useState, useEffect } from 'react';
import { paymentService } from '../../services/paymentService';
import { useAuth } from '../../context/AuthContext';
import { usePwa } from '../../context/PwaContext';
import PaymentCard from '../../components/payment/PaymentCard';
import Loader from '../../components/common/Loader';
import EmptyState from '../../components/common/EmptyState';
import Modal from '../../components/common/Modal';
import Button from '../../components/common/Button';
import DemoDataBar from '../../components/common/DemoDataBar';
import { CreditCard, CheckCircle2, WifiOff } from 'lucide-react';
import { formatCurrency, formatDateTime } from '../../utils/formatters';

export default function Payments() {
  const { isSampleMode, sampleProfile } = useAuth();
  const { isOnline } = usePwa();
  const [payments, setPayments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedPayment, setSelectedPayment] = useState(null);

  useEffect(() => {
    const fetchPayments = async () => {
      setLoading(true);
      try {
        const res = await paymentService.getUserPayments();
        setPayments(res.data || []);
      } finally {
        setLoading(false);
      }
    };
    fetchPayments();
  }, [isSampleMode]);

  return (
    <div className="space-y-5 animate-fade-in">
      <DemoDataBar />

      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-2xl font-extrabold text-[#09090B]">
              Payments &amp; Receipts
            </h2>
            {isSampleMode && (
              <span className="px-2.5 py-0.5 rounded-full text-[10px] font-semibold bg-[#F3F4F6] text-[#09090B]">
                Demo ({sampleProfile?.name})
              </span>
            )}
          </div>
          <p className="text-xs text-[#71717A] mt-0.5">
            INR transaction logs and test receipts across Mysore hubs.
          </p>
          <span className="inline-flex items-center gap-1.5 mt-1.5 px-2.5 py-0.5 rounded-full bg-[#EAF3FF] border border-[#E5EAF1] text-[10px] font-bold text-[#17365D]">
            <span className="w-1.5 h-1.5 rounded-full bg-[#1769D2]" />
            Test mode, no money moves
          </span>
          {!isOnline && (
            <p className="text-xs text-amber-700 font-semibold mt-1 flex items-center gap-1.5">
              <WifiOff className="w-3.5 h-3.5" />
              <span>Offline mode — showing saved receipts stored on this device.</span>
            </p>
          )}
        </div>
      </div>

      {loading ? (
        <Loader text="Loading your transaction history..." />
      ) : payments.length === 0 ? (
        <EmptyState
          icon={CreditCard}
          title="No payment records found"
          description="Completed parking sessions and bay settlements will appear here."
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {payments.map((pay) => (
            <PaymentCard
              key={pay.id}
              payment={pay}
              onViewReceipt={(p) => setSelectedPayment(p)}
            />
          ))}
        </div>
      )}

      <Modal
        isOpen={!!selectedPayment}
        onClose={() => setSelectedPayment(null)}
        title="Payment Receipt"
      >
        {selectedPayment && (
          <div className="space-y-4 text-xs">
            <div className="text-center py-5 bg-[#F6F6F6] rounded-2xl border border-[#E5E7EB] space-y-1.5">
              <span className="inline-block px-2.5 py-0.5 rounded-full text-[10px] font-extrabold bg-[#EAF3FF] text-[#1769D2] border border-[#E5EAF1]">
                {selectedPayment.verificationStatus === 'Unverified' ? 'Unverified' : 'TEST RECEIPT'}
              </span>
              <span className="text-[10px] text-[#71717A] uppercase tracking-wider font-bold block">Total Paid</span>
              <p className="text-3xl font-extrabold text-[#09090B] tabular-nums">
                {formatCurrency(selectedPayment.amount)}
              </p>
              <span className="inline-flex items-center gap-1 text-[10px] text-emerald-700 font-bold bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 rounded-full">
                <CheckCircle2 className="w-3 h-3" />
                {selectedPayment.status}
              </span>
            </div>

            <div className="space-y-2.5 bg-[#F6F6F6] p-4 rounded-xl border border-[#E5E7EB]">
              <div className="flex justify-between text-[#71717A]">
                <span>Parking Hub</span>
                <strong className="text-[#09090B]">{selectedPayment.locationName}</strong>
              </div>
              <div className="flex justify-between text-[#71717A]">
                <span>Booking ID</span>
                <strong className="font-mono text-[#09090B]">
                  {selectedPayment.bookingId || selectedPayment.transactionId}
                </strong>
              </div>
              <div className="flex justify-between text-[#71717A]">
                <span>Date &amp; Time</span>
                <strong className="text-[#09090B]">{formatDateTime(selectedPayment.date)}</strong>
              </div>
              <div className="flex justify-between text-[#71717A]">
                <span>Payment Method</span>
                <strong className="text-[#09090B]">{selectedPayment.paymentMethod}</strong>
              </div>
              <div className="flex justify-between text-[#71717A] pt-2 border-t border-[#E5E7EB]">
                <span>Transaction Ref</span>
                <strong className="font-mono text-[11px] text-[#09090B]">{selectedPayment.transactionId}</strong>
              </div>
            </div>

            <div className="pt-2 flex justify-end">
              <Button variant="primary" size="sm" onClick={() => setSelectedPayment(null)}>
                Close Receipt
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}

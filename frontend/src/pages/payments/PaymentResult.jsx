import { useState, useEffect } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import { paymentService } from '../../services/paymentService';
import { locationService } from '../../services/locationService';
import { DEMO_LOCATIONS } from '../../services/mockData';
import Loader from '../../components/common/Loader';
import Button from '../../components/common/Button';
import {
  CheckCircle2,
  XCircle,
  RotateCcw,
  Ticket,
  Phone,
  Navigation,
  MapPin,
  Share2,
  Clock,
} from 'lucide-react';
import { PAYMENT_STATUS, APP_NAME } from '../../utils/constants';
import { formatCurrency, formatDateTime } from '../../utils/formatters';
import { getDirectionsUrl } from '../../utils/locationData';
import { useNotification } from '../../context/NotificationContext';

export default function PaymentResult() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { addToast } = useNotification();

  const sessionId = searchParams.get('session_id') || 'UPI_TEST_' + Date.now().toString(36);
  const bookingId = searchParams.get('booking_id') || sessionId;
  const paramStatus = searchParams.get('status') || 'success';
  const locationId = searchParams.get('location_id') || '';
  const slotNumber = searchParams.get('slot') || 'Bay 01';
  const hubName = searchParams.get('hub') || `${APP_NAME} Mysore Hub`;
  const method = searchParams.get('method') || 'UPI (test)';
  const verificationLabel = searchParams.get('verification') || 'TEST';
  const errorMessage = searchParams.get('error') || 'UPI payment was not completed.';
  const amount = parseFloat(searchParams.get('amount') || '35.40');

  const [verificationLoading, setVerificationLoading] = useState(true);
  const [verifiedStatus, setVerifiedStatus] = useState(PAYMENT_STATUS.PENDING);
  const [locationObj, setLocationObj] = useState(null);
  const [sharedCopied, setSharedCopied] = useState(false);
  const [completedAt] = useState(() => new Date().toISOString());

  useEffect(() => {
    const verifyTransaction = async () => {
      setVerificationLoading(true);
      try {
        if (paramStatus === 'failure' || paramStatus === 'failed' || paramStatus === 'cancelled' || paramStatus === 'timeout') {
          setVerifiedStatus(PAYMENT_STATUS.FAILED);
        } else {
          const res = await paymentService.verifyPaymentSession(sessionId);
          setVerifiedStatus(res.verified ? PAYMENT_STATUS.COMPLETED : PAYMENT_STATUS.FAILED);
        }
      } catch {
        setVerifiedStatus(
          paramStatus === 'success' ? PAYMENT_STATUS.COMPLETED : PAYMENT_STATUS.FAILED
        );
      } finally {
        setVerificationLoading(false);
      }
    };

    verifyTransaction();
  }, [sessionId, paramStatus]);

  useEffect(() => {
    if (!locationId) return;
    locationService
      .getLocationById(locationId)
      .then((res) => {
        if (res?.data) {
          setLocationObj(res.data);
        } else {
          const fallback = DEMO_LOCATIONS.find((l) => l.id === locationId);
          if (fallback) setLocationObj(fallback);
        }
      })
      .catch(() => {
        const fallback = DEMO_LOCATIONS.find((l) => l.id === locationId);
        if (fallback) setLocationObj(fallback);
      });
  }, [locationId]);

  const handleShareReceipt = async () => {
    const receiptText = [
      `PRAKit Parking Receipt [TEST]`,
      `Status: ${verificationLabel === 'Unverified' ? 'Unverified (Payment Link)' : 'Paid (UPI test)'}`,
      `Booking ID: ${bookingId}`,
      `Transaction ID: ${sessionId}`,
      `Payee: ${locationObj?.name || hubName}`,
      `Slot: ${slotNumber}`,
      `Amount: ${formatCurrency(amount)}`,
      `Date: ${formatDateTime(completedAt)}`,
      `Note: Test mode, no money moves.`,
    ].join('\n');

    try {
      if (navigator.share) {
        await navigator.share({ title: `PRAKit Receipt (${bookingId})`, text: receiptText });
      } else if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(receiptText);
        setSharedCopied(true);
        addToast('Test receipt copied to clipboard', 'success');
        setTimeout(() => setSharedCopied(false), 2500);
      }
    } catch {
      // ignore user share cancel
    }
  };

  if (verificationLoading) {
    return <Loader text="Confirming your UPI status..." />;
  }

  const isSuccess = verifiedStatus === PAYMENT_STATUS.COMPLETED;
  const directionsUrl = locationObj ? getDirectionsUrl(locationObj) : null;
  const locationPhone = locationObj?.phone || null;

  if (!isSuccess) {
    const isTimeout = paramStatus === 'timeout';
    const isCancelled = paramStatus === 'cancelled';

    return (
      <div className="max-w-md mx-auto space-y-5 pt-4 animate-fade-in">
        <div className="px-3.5 py-1.5 rounded-full bg-[#EAF3FF] border border-[#E5EAF1] text-[11px] font-bold text-[#17365D] inline-flex items-center gap-2">
          <span className="w-2 h-2 rounded-full bg-[#1769D2]" />
          <span>Test mode, no money moves</span>
        </div>

        <div className="bg-white p-6 rounded-3xl border border-red-200 shadow-sm text-center space-y-3">
          <div className="w-12 h-12 rounded-2xl bg-red-50 text-[#DC5252] mx-auto flex items-center justify-center">
            {isTimeout ? <Clock className="w-6 h-6" /> : <XCircle className="w-6 h-6" />}
          </div>
          <h2 className="text-xl font-extrabold text-[#172B46]">
            {isTimeout
              ? 'UPI Request Timed Out'
              : isCancelled
              ? 'Payment Cancelled'
              : 'Payment Failed'}
          </h2>
          <p className="text-xs text-[#718096] leading-relaxed">{errorMessage}</p>
          <p className="text-[11px] font-semibold text-[#17365D]">
            Your booking was not confirmed and the slot has been released.
          </p>
          <p className="text-xs font-mono text-[#718096]">Ref: {sessionId}</p>
        </div>

        <div className="flex flex-col gap-2.5">
          {locationId && (
            <Button
              variant="primary"
              size="lg"
              icon={RotateCcw}
              onClick={() => navigate(`/checkout/${locationId}?slot=${encodeURIComponent(slotNumber)}`)}
              className="w-full"
            >
              Try again
            </Button>
          )}
          <Button
            variant="outline"
            size="lg"
            onClick={() => navigate('/home')}
            className="w-full"
          >
            Cancel
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-md mx-auto space-y-4 pt-2 animate-fade-in">
      <div className="px-3.5 py-1.5 rounded-full bg-[#EAF3FF] border border-[#E5EAF1] text-[11px] font-bold text-[#17365D] inline-flex items-center gap-2">
        <span className="w-2 h-2 rounded-full bg-[#1769D2]" />
        <span>Test mode, no money moves</span>
      </div>

      {/* Confirmation Ticket */}
      <div className="bg-[#EAF3FF] border border-[#E5EAF1] p-4 sm:p-5 rounded-3xl shadow-lg">
        <div className="bg-white rounded-t-3xl p-5 text-center space-y-2.5">
          <div className="w-14 h-14 rounded-full bg-emerald-50 text-[#16A36A] mx-auto flex items-center justify-center animate-scale-in">
            <CheckCircle2 className="w-8 h-8" />
          </div>

          <h2 className="text-xl font-extrabold text-[#172B46]">Booking Confirmed</h2>
          <p className="text-xs text-[#718096]">
            {method} · {formatDateTime(completedAt)}
          </p>

          <span className="inline-block px-3 py-0.5 rounded-full text-[11px] font-extrabold bg-[#EAF3FF] text-[#1769D2] border border-[#E5EAF1]">
            {verificationLabel === 'Unverified' ? 'Unverified' : 'TEST RECEIPT'}
          </span>

          <div className="grid grid-cols-2 gap-3 pt-2">
            <div className="p-3 rounded-2xl bg-[#F4F8FF] border border-[#E5EAF1]">
              <span className="text-[10px] font-bold uppercase tracking-wider text-[#718096] block">
                Slot
              </span>
              <strong className="text-base font-extrabold font-mono text-[#172B46] block mt-0.5">
                {slotNumber}
              </strong>
            </div>
            <div className="p-3 rounded-2xl bg-[#F4F8FF] border border-[#E5EAF1]">
              <span className="text-[10px] font-bold uppercase tracking-wider text-[#718096] block">
                Amount Paid
              </span>
              <strong className="text-base font-extrabold text-[#1769D2] tabular-nums block mt-0.5">
                {formatCurrency(amount)}
              </strong>
            </div>
          </div>
        </div>

        {/* Perforated Divider */}
        <div className="relative bg-white py-2 flex items-center">
          <div className="w-6 h-6 rounded-full bg-[#EAF3FF] -ml-3 shrink-0" />
          <div className="flex-1 border-t-2 border-dashed border-[#E5EAF1] mx-1" />
          <div className="w-6 h-6 rounded-full bg-[#EAF3FF] -mr-3 shrink-0" />
        </div>

        <div className="bg-white rounded-b-3xl p-5 space-y-4">
          <div className="grid grid-cols-2 gap-2 text-center">
            <div className="p-2.5 rounded-2xl bg-[#F4F8FF] border border-[#E5EAF1]">
              <span className="text-[10px] font-bold uppercase tracking-wider text-[#718096] block">
                Booking ID
              </span>
              <strong className="font-mono text-xs sm:text-sm font-extrabold text-[#172B46] block mt-0.5 truncate">
                {bookingId}
              </strong>
            </div>
            <div className="p-2.5 rounded-2xl bg-[#F4F8FF] border border-[#E5EAF1]">
              <span className="text-[10px] font-bold uppercase tracking-wider text-[#718096] block">
                Test Txn ID
              </span>
              <strong className="font-mono text-xs sm:text-sm font-extrabold text-[#172B46] block mt-0.5 truncate">
                {sessionId}
              </strong>
            </div>
          </div>

          <div className="p-3.5 rounded-2xl bg-[#F4F8FF] border border-[#E5EAF1] space-y-1">
            <span className="text-[10px] font-bold uppercase tracking-wider text-[#718096] block">
              Payee
            </span>
            <h3 className="text-sm font-extrabold text-[#172B46]">
              {locationObj?.name || hubName}
            </h3>
            {locationObj?.address && (
              <p className="text-xs text-[#718096] flex items-start gap-1.5">
                <MapPin className="w-3.5 h-3.5 text-[#1769D2] shrink-0 mt-0.5" />
                <span>{locationObj.address}</span>
              </p>
            )}
          </div>

          <div className="flex items-center justify-center gap-6 pt-1">
            {locationPhone && (
              <a
                href={`tel:${locationPhone.replace(/\s+/g, '')}`}
                aria-label="Call parking location"
                className="flex flex-col items-center gap-1.5 group"
              >
                <span className="w-12 h-12 rounded-full bg-[#1769D2] group-hover:bg-[#1456A0] text-white flex items-center justify-center shadow-md transition-colors">
                  <Phone className="w-5 h-5" />
                </span>
                <span className="text-[11px] font-bold text-[#172B46]">Call</span>
              </a>
            )}

            {directionsUrl && (
              <a
                href={directionsUrl}
                target="_blank"
                rel="noopener noreferrer"
                aria-label="Open directions in Google Maps"
                className="flex flex-col items-center gap-1.5 group"
              >
                <span className="w-12 h-12 rounded-full bg-[#1769D2] group-hover:bg-[#1456A0] text-white flex items-center justify-center shadow-md transition-colors">
                  <Navigation className="w-5 h-5" />
                </span>
                <span className="text-[11px] font-bold text-[#172B46]">Directions</span>
              </a>
            )}
          </div>
        </div>
      </div>

      {/* Bottom Action Buttons */}
      <div className="grid grid-cols-2 gap-3 pt-1">
        <button
          type="button"
          onClick={handleShareReceipt}
          className="py-3.5 px-4 rounded-full bg-white border border-[#E5EAF1] hover:bg-[#EAF3FF] text-[#172B46] font-bold text-xs flex items-center justify-center gap-1.5 transition-colors cursor-pointer"
        >
          <Share2 className="w-4 h-4 text-[#1769D2]" />
          <span>{sharedCopied ? 'Copied!' : 'Share receipt'}</span>
        </button>
        <button
          type="button"
          onClick={() => navigate(`/sessions/${encodeURIComponent(bookingId)}`)}
          className="py-3.5 px-4 rounded-full bg-[#1769D2] hover:bg-[#1456A0] text-white font-bold text-xs flex items-center justify-center gap-1.5 transition-colors cursor-pointer"
        >
          <Ticket className="w-4 h-4" />
          <span>View booking</span>
        </button>
      </div>
    </div>
  );
}

import { useState, useEffect, useRef } from 'react';
import { useParams, useNavigate, useSearchParams, Link } from 'react-router-dom';
import { locationService } from '../../services/locationService';
import { sessionService } from '../../services/sessionService';
import { paymentService } from '../../services/paymentService';
import { useAuth } from '../../context/AuthContext';
import { usePwa } from '../../context/PwaContext';
import PaymentSummary from '../../components/payment/PaymentSummary';
import CheckoutForm from '../../components/payment/CheckoutForm';
import StripeTestModal from '../../components/payment/StripeTestModal';
import Modal from '../../components/common/Modal';
import Button from '../../components/common/Button';
import Loader from '../../components/common/Loader';
import ErrorState from '../../components/common/ErrorState';
import { ArrowLeft, WifiOff, Ticket, History, ExternalLink } from 'lucide-react';
import { useNotification } from '../../context/NotificationContext';
import { SLOT_STATUS } from '../../utils/constants';

export default function Checkout() {
  const { locationId } = useParams();
  const [searchParams] = useSearchParams();
  const initialSlotParam = searchParams.get('slot') || '';
  const extendSessionId = searchParams.get('extendSessionId') || '';
  const navigate = useNavigate();
  const { isSampleMode, user } = useAuth();
  const { isOnline } = usePwa();
  const { addToast, notifyEvent, scheduleExpiryReminder } = useNotification();

  const [location, setLocation] = useState(null);
  const [extendingSession, setExtendingSession] = useState(null);
  const [selectedSlotNumber, setSelectedSlotNumber] = useState(initialSlotParam);
  const [durationHours, setDurationHours] = useState(extendSessionId ? 1 : 2);
  const [loading, setLoading] = useState(true);
  const [checkoutLoading, setCheckoutLoading] = useState(false);
  const [error, setError] = useState(null);
  const [stripeSimOpen, setStripeSimOpen] = useState(false);
  const [stripeLinkModalOpen, setStripeLinkModalOpen] = useState(false);
  const [pendingPayload, setPendingPayload] = useState(null);
  const finalizingRef = useRef(false);

  const rawStripeLink = import.meta?.env?.VITE_STRIPE_PAYMENT_LINK?.trim() || '';
  const isValidStripeTestLink = /^https:\/\/buy\.stripe\.com\/test_[a-zA-Z0-9]+/.test(rawStripeLink);

  useEffect(() => {
    const fetchData = async () => {
      if (!isOnline) {
        setLoading(false);
        return;
      }
      setLoading(true);
      setError(null);
      try {
        const locRes = await locationService.getLocationById(locationId);
        if (locRes?.isOffline || !locRes?.data) {
          setError('Internet connection required to load live slot checkout.');
          return;
        }
        setLocation(locRes.data);

        if (extendSessionId) {
          const sessRes = await sessionService.getSessionById(extendSessionId);
          if (sessRes?.data) {
            setExtendingSession(sessRes.data);
            setSelectedSlotNumber(sessRes.data.slotNumber || initialSlotParam || 'Bay 01');
          }
        } else if (!initialSlotParam) {
          const firstEmpty = locRes.data?.slots?.find((s) => s.status === SLOT_STATUS.EMPTY);
          if (firstEmpty?.number) setSelectedSlotNumber(firstEmpty.number);
        }
      } catch {
        setError('Unable to load checkout details for this parking hub.');
      } finally {
        setLoading(false);
      }
    };
    fetchData();
  }, [locationId, isOnline, initialSlotParam, extendSessionId]);

  const availableSlots = (location?.slots || []).filter((s) => s.status === SLOT_STATUS.EMPTY);

  const finalizeUpiResult = async ({
    status,
    transactionId,
    paymentMethod,
    error: payErr,
    verificationLabel,
  }) => {
    if (finalizingRef.current) return;
    finalizingRef.current = true;
    setStripeSimOpen(false);
    setStripeLinkModalOpen(false);

    if (!pendingPayload) {
      finalizingRef.current = false;
      return;
    }

    // Failure, cancel, or timeout: do NOT confirm booking, release slot
    if (status === 'FAILED' || status === 'CANCELLED' || status === 'TIMEOUT') {
      const failTxn =
        `UPI_${status}_` + Date.now().toString(36).toUpperCase();
      notifyEvent({
        title:
          status === 'TIMEOUT'
            ? 'UPI Request Timed Out'
            : status === 'CANCELLED'
            ? 'UPI Payment Cancelled'
            : 'UPI Payment Failed',
        body: payErr || 'Booking was not confirmed and the slot remains released.',
        type: 'error',
        toastMessage: payErr || 'Payment not completed.',
      });
      finalizingRef.current = false;
      navigate(
        `/payment-result?session_id=${encodeURIComponent(failTxn)}&status=${status.toLowerCase()}&amount=${
          pendingPayload.amountPaid
        }&location_id=${locationId}&slot=${encodeURIComponent(
          pendingPayload.slotNumber
        )}&hub=${encodeURIComponent(pendingPayload.locationName)}&error=${encodeURIComponent(
          payErr || 'Payment was not completed.'
        )}`,
        { replace: true }
      );
      return;
    }

    const txn = transactionId || 'UPI_TEST_' + Date.now().toString(36).toUpperCase();
    const methodLabel = paymentMethod || 'UPI (test)';
    const verification = verificationLabel || 'TEST';

    let savedSession;
    if (extendSessionId) {
      savedSession = await sessionService.extendSession(
        extendSessionId,
        pendingPayload.durationMinutes,
        pendingPayload.amountPaid,
        txn
      );
    } else {
      savedSession = await sessionService.recordSession({
        ...pendingPayload,
        paymentMethod: methodLabel,
        transactionId: txn,
        verificationStatus: verification,
      });
    }
    const finalBookingId = savedSession?.bookingId || pendingPayload.bookingId;

    await paymentService.recordPayment({
      bookingId: finalBookingId,
      locationName: location?.name,
      amount: pendingPayload.amountPaid,
      paymentMethod: methodLabel,
      transactionId: txn,
      status: 'COMPLETED',
      verificationStatus: verification,
      source: isSampleMode ? 'DEMO' : 'TEST',
    });

    notifyEvent({
      title: extendSessionId ? 'Parking Extended (UPI test)' : 'Booking Confirmed (UPI test)',
      body: `${finalBookingId} · ${location?.name} (${pendingPayload.slotNumber})`,
      type: 'success',
      toastMessage: `Booking ${finalBookingId} confirmed!`,
    });
    scheduleExpiryReminder({ ...pendingPayload, ...savedSession, bookingId: finalBookingId });

    finalizingRef.current = false;
    navigate(
      `/payment-result?session_id=${encodeURIComponent(txn)}&booking_id=${encodeURIComponent(
        finalBookingId
      )}&status=success&amount=${pendingPayload.amountPaid}&location_id=${locationId}&slot=${encodeURIComponent(
        pendingPayload.slotNumber
      )}&hub=${encodeURIComponent(pendingPayload.locationName)}&method=${encodeURIComponent(
        methodLabel
      )}&verification=${encodeURIComponent(verification)}`,
      { replace: true }
    );
  };

  const handleCheckoutSubmit = async ({
    durationHours: hrs,
    hourlyRate,
    slotNumber,
  }) => {
    if (!isOnline) {
      addToast('Booking and payment require an internet connection.', 'error');
      return;
    }
    if (checkoutLoading || stripeSimOpen || stripeLinkModalOpen) return;

    setCheckoutLoading(true);
    const subtotal = hrs * hourlyRate;
    const taxes = Math.round(subtotal * 0.18 * 100) / 100;
    const calculatedAmount = subtotal + taxes;
    const now = new Date();
    const endTime = new Date(now.getTime() + hrs * 3600000).toISOString();
    const bookingId = 'BK-' + Date.now().toString(36).toUpperCase();

    const sessionPayload = {
      bookingId,
      locationId,
      locationName: location?.name || 'Mysore Hub',
      locationAddress: location?.address || 'Mysore',
      driverName: user?.name || 'Driver',
      slotNumber: slotNumber || selectedSlotNumber || 'Bay 01',
      durationMinutes: hrs * 60,
      hourlyRate,
      amountPaid: calculatedAmount,
      paymentMethod: 'UPI (test)',
      entryTime: now.toISOString(),
      endTime,
      status: 'ACTIVE',
    };

    setPendingPayload(sessionPayload);
    setCheckoutLoading(false);

    if (isValidStripeTestLink) {
      window.open(rawStripeLink, '_blank', 'noopener,noreferrer');
      setStripeLinkModalOpen(true);
    } else {
      setStripeSimOpen(true);
    }
  };

  if (!isOnline) {
    return (
      <div className="bg-white rounded-3xl border border-[#E5EAF1] p-8 text-center space-y-4 shadow-xs max-w-lg mx-auto">
        <div className="w-12 h-12 rounded-2xl bg-[#EAF3FF] text-[#1769D2] mx-auto flex items-center justify-center">
          <WifiOff className="w-6 h-6" />
        </div>
        <div className="space-y-1.5">
          <h2 className="text-lg font-extrabold text-[#172B46]">Booking &amp; payment need internet</h2>
          <p className="text-xs sm:text-sm text-[#718096] leading-relaxed">
            You are offline. Reconnect to complete a slot reservation or UPI payment. Saved bookings and history remain viewable offline.
          </p>
        </div>
        <div className="flex flex-wrap items-center justify-center gap-2 pt-1">
          <Link to="/sessions">
            <Button type="button" variant="primary" size="sm" icon={Ticket}>
              Saved Bookings
            </Button>
          </Link>
          <Link to="/parking-history">
            <Button type="button" variant="secondary" size="sm" icon={History}>
              Bookings History
            </Button>
          </Link>
        </div>
      </div>
    );
  }

  if (loading) return <Loader text="Preparing UPI checkout..." />;
  if (error || !location) return <ErrorState message={error || 'Location not found'} onRetry={() => navigate('/home')} />;

  return (
    <div className="max-w-4xl mx-auto space-y-5 animate-fade-in">
      <div className="flex items-center gap-3">
        <Link
          to={extendSessionId ? '/parking-history' : `/parking/${location.id}`}
          className="w-10 h-10 rounded-full bg-white border border-[#E5EAF1] flex items-center justify-center text-[#172B46] hover:bg-[#EAF3FF] transition-colors shrink-0"
          aria-label="Go back"
        >
          <ArrowLeft className="w-4 h-4" />
        </Link>
        <div>
          <h2 className="text-xl sm:text-2xl font-extrabold text-[#172B46]">
            {extendSessionId ? 'Add Parking Time' : 'UPI Checkout'}
          </h2>
          <p className="text-xs text-[#718096] mt-0.5">
            {extendSessionId
              ? `Extending active booking ${extendingSession?.bookingId || ''}`
              : 'Review booking summary and pay with UPI (via Stripe, test mode).'}
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-start">
        <CheckoutForm
          location={location}
          availableSlots={availableSlots}
          selectedSlotNumber={selectedSlotNumber}
          onSlotChange={setSelectedSlotNumber}
          durationHours={durationHours}
          onDurationChange={setDurationHours}
          onSubmitCheckout={handleCheckoutSubmit}
          loading={checkoutLoading}
          isExtension={!!extendSessionId}
          baseStartTime={extendSessionId ? extendingSession?.endTime : null}
        />

        <PaymentSummary
          location={location}
          selectedSlotNumber={selectedSlotNumber}
          durationHours={durationHours}
          hourlyRate={location.hourlyRate}
        />
      </div>

      <StripeTestModal
        isOpen={stripeSimOpen}
        onClose={() => setStripeSimOpen(false)}
        amount={pendingPayload?.amountPaid || 0}
        locationName={pendingPayload?.locationName || location?.name}
        slotNumber={pendingPayload?.slotNumber || selectedSlotNumber}
        durationHours={durationHours}
        onCompletePayment={finalizeUpiResult}
      />

      <Modal
        isOpen={stripeLinkModalOpen}
        onClose={() => setStripeLinkModalOpen(false)}
        title="Stripe test Payment Link"
      >
        <div className="space-y-4 text-xs text-[#718096]">
          <p className="font-bold text-[#1769D2]">Test mode, no money moves</p>
          <p className="leading-relaxed">
            A Stripe test-mode Payment Link was opened in a new tab. The link&apos;s own price applies. Returning from a link does not prove payment — confirming below will save your booking marked <strong className="text-[#172B46]">Unverified</strong>.
          </p>
          <a
            href={rawStripeLink}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 text-xs font-bold text-[#1769D2] hover:underline"
          >
            <span>Re-open test Payment Link</span>
            <ExternalLink className="w-3.5 h-3.5" />
          </a>
          <div className="flex gap-2 pt-2">
            <Button
              type="button"
              variant="secondary"
              size="sm"
              className="flex-1"
              onClick={() =>
                finalizeUpiResult({
                  status: 'CANCELLED',
                  error: 'Stripe test Payment Link flow was cancelled. Slot was not booked.',
                })
              }
            >
              Cancel
            </Button>
            <Button
              type="button"
              variant="primary"
              size="sm"
              className="flex-1"
              onClick={() =>
                finalizeUpiResult({
                  status: 'COMPLETED',
                  transactionId: 'UPI_LINK_' + Date.now().toString(36).toUpperCase(),
                  paymentMethod: 'UPI (test)',
                  verificationLabel: 'Unverified',
                })
              }
            >
              Save as Unverified
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}

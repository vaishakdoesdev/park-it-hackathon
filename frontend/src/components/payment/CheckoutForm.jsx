import Select from '../common/Select';
import { useNotification } from '../../context/NotificationContext';
import {
  Smartphone,
  ShieldCheck,
  Clock,
  BellRing,
  ArrowRight,
  MapPin,
  Loader2,
} from 'lucide-react';
import { formatCurrency } from '../../utils/formatters';

function formatTimeShort(date) {
  return date.toLocaleTimeString('en-IN', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: true,
  });
}

export default function CheckoutForm({
  location,
  availableSlots = [],
  selectedSlotNumber = '',
  onSlotChange,
  durationHours = 2,
  onDurationChange,
  onSubmitCheckout,
  loading = false,
  isExtension = false,
  baseStartTime = null,
}) {
  const { permission, requestBrowserPermission } = useNotification();

  const rawStripeLink = import.meta?.env?.VITE_STRIPE_PAYMENT_LINK?.trim() || '';
  const isValidStripeTestLink = /^https:\/\/buy\.stripe\.com\/test_[a-zA-Z0-9]+/.test(rawStripeLink);
  const isRejectedNonTestLink = Boolean(rawStripeLink) && !isValidStripeTestLink;

  const durationOptions = [
    { value: 1, label: '1 hr' },
    { value: 2, label: '2 hrs' },
    { value: 3, label: '3 hrs' },
    { value: 4, label: '4 hrs' },
    { value: 8, label: '8 hrs' },
  ];

  const slotOptions = availableSlots.map((s) => ({
    value: s.number,
    label: `Slot ${s.number}`,
  }));

  const arrivingDate = baseStartTime ? new Date(baseStartTime) : new Date();
  const leavingDate = new Date(arrivingDate.getTime() + Number(durationHours) * 3600000);
  const hourlyRate = location?.hourlyRate || 30.0;
  const subtotal = Number(durationHours) * hourlyRate;
  const taxes = Math.round(subtotal * 0.18 * 100) / 100;
  const totalPayable = subtotal + taxes;

  const handleSubmit = (e) => {
    e.preventDefault();
    if (loading) return;
    onSubmitCheckout({
      locationId: location?.id,
      durationHours: Number(durationHours),
      hourlyRate,
      paymentMethod: 'UPI (via Stripe, test mode)',
      slotNumber: selectedSlotNumber || availableSlots[0]?.number || 'Bay 01',
    });
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      {/* Test mode notice */}
      <div className="px-3.5 py-2 rounded-full bg-[#EAF3FF] border border-[#E5EAF1] text-[11px] font-bold text-[#17365D] inline-flex items-center gap-2">
        <span className="w-2 h-2 rounded-full bg-[#1769D2]" />
        <span>Test mode, no money moves</span>
      </div>

      {/* Large Total Amount Card */}
      <div className="bg-white p-5 rounded-3xl border border-[#E5EAF1] shadow-xs flex items-center justify-between gap-4">
        <div>
          <span className="text-[11px] font-bold uppercase tracking-wider text-[#1769D2] block">
            {isExtension ? 'Extension Total' : 'Total Amount'}
          </span>
          <strong className="text-3xl font-extrabold text-[#172B46] tabular-nums block mt-0.5">
            {formatCurrency(totalPayable)}
          </strong>
          <span className="text-[11px] text-[#718096]">
            Includes 18% GST · INR (₹)
          </span>
        </div>

        {selectedSlotNumber && (
          <div className="px-3.5 py-2 rounded-2xl bg-[#EAF3FF] border border-[#E5EAF1] text-center shrink-0">
            <span className="text-[10px] font-bold uppercase tracking-wider text-[#718096] block">
              Slot
            </span>
            <strong className="text-sm font-extrabold font-mono text-[#1769D2]">
              {selectedSlotNumber}
            </strong>
          </div>
        )}
      </div>

      {/* Booking Summary */}
      <div className="bg-white p-4 sm:p-5 rounded-3xl border border-[#E5EAF1] shadow-xs space-y-4">
        <div className="min-w-0">
          <span className="text-[10px] font-bold uppercase tracking-wider text-[#718096] block">
            Payee / Parking Location
          </span>
          <h4 className="text-sm sm:text-base font-extrabold text-[#172B46] mt-0.5">
            {location?.name}
          </h4>
          <p className="text-xs text-[#718096] flex items-center gap-1 mt-0.5">
            <MapPin className="w-3.5 h-3.5 text-[#1769D2] shrink-0" />
            <span className="truncate">{location?.address}</span>
          </p>
        </div>

        {!isExtension && slotOptions.length > 0 && (
          <Select
            label="Selected Slot"
            value={selectedSlotNumber || slotOptions[0].value}
            onChange={(e) => onSlotChange && onSlotChange(e.target.value)}
            options={slotOptions}
            required
          />
        )}

        <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-2 text-center sm:text-left">
          <div className="p-3 rounded-2xl bg-[#F4F8FF] border border-[#E5EAF1]">
            <span className="text-[10px] font-bold uppercase tracking-wider text-[#718096] block">
              {isExtension ? 'Current End' : 'Arriving'}
            </span>
            <strong className="text-sm font-extrabold text-[#172B46] block mt-0.5 tabular-nums">
              {formatTimeShort(arrivingDate)}
            </strong>
          </div>

          <div className="px-3 py-1.5 rounded-full bg-[#EAF3FF] border border-[#E5EAF1] text-[#1769D2] font-extrabold text-xs inline-flex items-center gap-1 tabular-nums">
            <span>
              {durationHours} {Number(durationHours) === 1 ? 'hr' : 'hrs'}
            </span>
            <ArrowRight className="w-3.5 h-3.5" />
          </div>

          <div className="p-3 rounded-2xl bg-[#F4F8FF] border border-[#E5EAF1]">
            <span className="text-[10px] font-bold uppercase tracking-wider text-[#718096] block">
              Leaving
            </span>
            <strong className="text-sm font-extrabold text-[#172B46] block mt-0.5 tabular-nums">
              {formatTimeShort(leavingDate)}
            </strong>
          </div>
        </div>

        <div className="space-y-2">
          <label className="text-xs font-semibold text-[#718096] flex items-center gap-1.5">
            <Clock className="w-3.5 h-3.5 text-[#1769D2]" />
            <span>{isExtension ? 'Add Extra Time' : 'Duration'}</span>
          </label>
          <div className="grid grid-cols-5 gap-2">
            {durationOptions.map((opt) => {
              const active = Number(durationHours) === opt.value;
              return (
                <button
                  key={opt.value}
                  type="button"
                  onClick={() => onDurationChange && onDurationChange(opt.value)}
                  className={`py-2.5 px-2 rounded-xl text-xs font-bold transition-all cursor-pointer tabular-nums border ${
                    active
                      ? 'bg-[#1769D2] text-white border-[#1769D2] shadow-xs'
                      : 'bg-[#EAF3FF] text-[#172B46] border-[#E5EAF1] hover:bg-[#D6E6FF]'
                  }`}
                >
                  {opt.label}
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {/* Single Online Method: UPI (via Stripe, test mode) */}
      <div className="bg-white p-4 sm:p-5 rounded-3xl border border-[#E5EAF1] shadow-xs space-y-3">
        <div className="flex items-center justify-between gap-2">
          <span className="text-sm font-extrabold text-[#172B46]">Payment Method</span>
          <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-[#EAF3FF] text-[#1769D2] border border-[#E5EAF1]">
            Test mode
          </span>
        </div>

        <div className="p-3.5 rounded-2xl bg-[#EAF3FF] border-2 border-[#1769D2] flex items-center gap-3">
          <div className="p-2.5 rounded-xl bg-[#1769D2] text-white shrink-0">
            <Smartphone className="w-4 h-4" />
          </div>
          <div className="min-w-0 flex-1">
            <span className="text-xs sm:text-sm font-extrabold text-[#172B46] block">
              UPI (via Stripe, test mode)
            </span>
            <span className="text-[11px] text-[#718096] block">
              {isValidStripeTestLink
                ? "Opens Stripe test Payment Link (the link's own price applies)."
                : 'Runs the Stripe UPI test simulator (no real money or PIN).'}
            </span>
          </div>
        </div>

        {isRejectedNonTestLink && (
          <div className="p-3 rounded-2xl bg-red-50 border border-red-200 text-xs text-[#DC5252] font-semibold">
            Invalid VITE_STRIPE_PAYMENT_LINK rejected (must start with https://buy.stripe.com/test_). Using Stripe UPI test simulator instead.
          </div>
        )}

        {isValidStripeTestLink && (
          <div className="p-3 rounded-2xl bg-[#F4F8FF] border border-[#E5EAF1] text-[11px] text-[#17365D]">
            <strong>Note:</strong> The Stripe test Payment Link&apos;s own price applies. Returning from a link does not prove payment and marks the booking <strong>Unverified</strong>.
          </div>
        )}

        {permission === 'default' && (
          <div className="p-3 rounded-xl bg-[#F4F8FF] border border-[#E5EAF1] flex items-center justify-between gap-3">
            <div className="text-[11px] text-[#718096]">
              <strong className="text-[#172B46] block">Booking &amp; Expiry Alerts</strong>
              <span>Notify when booking confirms or 10 min before expiry.</span>
            </div>
            <button
              type="button"
              onClick={requestBrowserPermission}
              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-full text-[11px] font-bold bg-[#1769D2] text-white hover:bg-[#1456A0] shrink-0 cursor-pointer"
            >
              <BellRing className="w-3 h-3" />
              <span>Enable</span>
            </button>
          </div>
        )}

        <div className="flex items-center gap-2 text-[11px] text-[#718096]">
          <ShieldCheck className="w-4 h-4 text-[#1769D2] shrink-0" />
          <span>No real card, bank, PIN, or OTP details are ever requested.</span>
        </div>
      </div>

      {/* Pay ₹X with UPI Button */}
      <button
        type="submit"
        disabled={loading}
        className="w-full py-4 px-6 rounded-full bg-[#1769D2] hover:bg-[#1456A0] disabled:opacity-60 text-white font-extrabold text-sm flex items-center justify-center gap-2 transition-colors shadow-md cursor-pointer tabular-nums"
      >
        {loading && <Loader2 className="w-4 h-4 animate-spin" />}
        <span>
          {loading
            ? 'Opening UPI...'
            : isExtension
            ? `Pay ${formatCurrency(totalPayable)} with UPI`
            : `Pay ${formatCurrency(totalPayable)} with UPI`}
        </span>
      </button>
    </form>
  );
}

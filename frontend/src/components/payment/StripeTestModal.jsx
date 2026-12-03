import { useState, useEffect, useRef } from 'react';
import { createPortal } from 'react-dom';
import {
  Smartphone,
  AtSign,
  QrCode,
  ShieldCheck,
  X,
  Clock,
  CheckCircle2,
  XCircle,
  Loader2,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import { formatCurrency } from '../../utils/formatters';

const UPI_ID_REGEX = /^[a-zA-Z0-9._-]{2,}@[a-zA-Z0-9]{2,}$/;

export default function StripeTestModal({
  isOpen,
  onClose,
  amount,
  locationName,
  slotNumber,
  durationHours = 2,
  onCompletePayment,
}) {
  // 'choose' | 'confirm' | 'waiting' | 'processing'
  const [step, setStep] = useState('choose');
  const [upiMethod, setUpiMethod] = useState('app'); // 'app' | 'id' | 'qr'
  const [upiId, setUpiId] = useState('driver@upi');
  const [upiError, setUpiError] = useState('');
  const [secondsLeft, setSecondsLeft] = useState(300); // 5-minute countdown
  const [showDemoControls, setShowDemoControls] = useState(false);
  const completedRef = useRef(false);

  useEffect(() => {
    if (isOpen) {
      setStep('choose');
      setUpiMethod('app');
      setUpiId('driver@upi');
      setUpiError('');
      setSecondsLeft(300);
      setShowDemoControls(false);
      completedRef.current = false;
    }
  }, [isOpen]);

  // 5-minute countdown on waiting screen
  useEffect(() => {
    if (!isOpen || step !== 'waiting') return;
    const timer = setInterval(() => {
      setSecondsLeft((prev) => {
        if (prev <= 1) {
          clearInterval(timer);
          if (!completedRef.current) {
            completedRef.current = true;
            onCompletePayment({
              status: 'TIMEOUT',
              error: 'UPI approval request timed out after 5 minutes. Slot was not booked.',
            });
          }
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => clearInterval(timer);
  }, [isOpen, step, onCompletePayment]);

  if (!isOpen) return null;

  const formatTimer = (sec) => {
    const m = Math.floor(sec / 60);
    const s = sec % 60;
    return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
  };

  const handleContinueFromChoose = () => {
    setUpiError('');
    if (upiMethod === 'id') {
      const cleaned = upiId.trim();
      if (!UPI_ID_REGEX.test(cleaned)) {
        setUpiError('Enter a valid UPI ID (for example driver@upi).');
        return;
      }
    }
    setStep('confirm');
  };

  const finishOnce = (payload) => {
    if (completedRef.current) return;
    completedRef.current = true;
    onCompletePayment(payload);
  };

  const handleApproveAndProcess = (simulatedResult = 'COMPLETED') => {
    if (completedRef.current || step === 'processing') return;
    setStep('processing');

    setTimeout(() => {
      if (simulatedResult === 'FAILED') {
        finishOnce({
          status: 'FAILED',
          error: 'Simulated UPI payment was declined. No amount was charged.',
        });
      } else if (simulatedResult === 'TIMEOUT') {
        finishOnce({
          status: 'TIMEOUT',
          error: 'Simulated UPI request timed out. Slot was released.',
        });
      } else {
        finishOnce({
          status: 'COMPLETED',
          transactionId: 'UPI_TEST_' + Date.now().toString(36).toUpperCase(),
          paymentMethod: 'UPI (test)',
        });
      }
    }, 2000);
  };

  const handleCancelPayment = () => {
    finishOnce({
      status: 'CANCELLED',
      error: 'UPI payment was cancelled by user. Slot was not booked.',
    });
  };

  return createPortal(
    <div
      className="fixed inset-0 z-[100] flex items-end sm:items-center justify-center p-0 sm:p-4"
      role="dialog"
      aria-modal="true"
      aria-label="Stripe UPI test simulator"
    >
      {/* Backdrop */}
      <div
        className="fixed inset-0 z-[90] bg-[#172B46]/45 backdrop-blur-xs"
        onClick={step === 'processing' ? undefined : handleCancelPayment}
        aria-hidden="true"
      />

      {/* Sheet on mobile, Modal on desktop */}
      <div className="relative z-[100] w-full sm:max-w-md bg-white rounded-t-3xl sm:rounded-3xl border border-[#E5EAF1] shadow-2xl overflow-hidden max-h-[92dvh] flex flex-col">
        {/* Top Header */}
        <div className="px-5 py-4 bg-[#EAF3FF] border-b border-[#E5EAF1] flex items-center justify-between gap-3 shrink-0">
          <div>
            <span className="text-[10px] font-extrabold uppercase tracking-wider text-[#1769D2] block">
              Stripe UPI test simulator
            </span>
            <span className="text-[11px] font-semibold text-[#17365D]">
              Test mode, no money moves
            </span>
          </div>
          {step !== 'processing' && (
            <button
              type="button"
              onClick={handleCancelPayment}
              aria-label="Cancel UPI payment"
              className="w-8 h-8 rounded-full bg-white hover:bg-[#F4F8FF] border border-[#E5EAF1] flex items-center justify-center text-[#172B46] cursor-pointer"
            >
              <X className="w-4 h-4" />
            </button>
          )}
        </div>

        {/* Scrollable Content */}
        <div className="p-5 space-y-4 overflow-y-auto">
          {/* Payee & Amount Summary */}
          <div className="p-4 rounded-2xl bg-[#F4F8FF] border border-[#E5EAF1] flex items-center justify-between gap-3">
            <div className="min-w-0">
              <span className="text-[10px] font-bold uppercase tracking-wider text-[#718096] block">
                Paying to
              </span>
              <strong className="text-sm font-extrabold text-[#172B46] block truncate">
                {locationName}
              </strong>
              <span className="text-[11px] text-[#718096]">
                Slot {slotNumber || 'Bay 01'} · {durationHours} {durationHours === 1 ? 'hr' : 'hrs'}
              </span>
            </div>
            <strong className="text-2xl font-extrabold text-[#1769D2] tabular-nums shrink-0">
              {formatCurrency(amount)}
            </strong>
          </div>

          {/* STEP 1: CHOOSE METHOD */}
          {step === 'choose' && (
            <div className="space-y-3">
              <p className="text-xs font-bold text-[#172B46]">Choose demo UPI method</p>

              <button
                type="button"
                onClick={() => {
                  setUpiMethod('app');
                  setUpiError('');
                }}
                className={`w-full p-3.5 rounded-2xl border text-left flex items-center gap-3 cursor-pointer transition-all ${
                  upiMethod === 'app'
                    ? 'bg-[#EAF3FF] border-2 border-[#1769D2]'
                    : 'bg-white border-[#E5EAF1] hover:bg-[#F4F8FF]'
                }`}
              >
                <div className="p-2 rounded-xl bg-[#1769D2] text-white shrink-0">
                  <Smartphone className="w-4 h-4" />
                </div>
                <div>
                  <span className="text-xs font-extrabold text-[#172B46] block">Demo UPI App</span>
                  <span className="text-[11px] text-[#718096]">Generic simulated UPI app request</span>
                </div>
              </button>

              <div
                onClick={() => setUpiMethod('id')}
                className={`p-3.5 rounded-2xl border text-left space-y-2.5 cursor-pointer transition-all ${
                  upiMethod === 'id'
                    ? 'bg-[#EAF3FF] border-2 border-[#1769D2]'
                    : 'bg-white border-[#E5EAF1] hover:bg-[#F4F8FF]'
                }`}
              >
                <div className="flex items-center gap-3">
                  <div className="p-2 rounded-xl bg-[#1769D2] text-white shrink-0">
                    <AtSign className="w-4 h-4" />
                  </div>
                  <div>
                    <span className="text-xs font-extrabold text-[#172B46] block">Enter UPI ID</span>
                    <span className="text-[11px] text-[#718096]">Format: name@bank (demo only)</span>
                  </div>
                </div>

                {upiMethod === 'id' && (
                  <div className="space-y-1.5" onClick={(e) => e.stopPropagation()}>
                    <input
                      type="text"
                      value={upiId}
                      onChange={(e) => {
                        setUpiId(e.target.value);
                        setUpiError('');
                      }}
                      placeholder="e.g. driver@upi"
                      aria-label="Demo UPI ID"
                      className="w-full px-3.5 py-2.5 rounded-xl bg-white border border-[#E5EAF1] focus:border-[#1769D2] text-xs font-mono text-[#172B46] focus:outline-none"
                    />
                    {upiError && (
                      <p className="text-[11px] font-semibold text-[#DC5252]">{upiError}</p>
                    )}
                  </div>
                )}
              </div>

              {/* Desktop-only Demo QR */}
              <div
                onClick={() => {
                  setUpiMethod('qr');
                  setUpiError('');
                }}
                className={`hidden sm:block p-3.5 rounded-2xl border text-left space-y-2.5 cursor-pointer transition-all ${
                  upiMethod === 'qr'
                    ? 'bg-[#EAF3FF] border-2 border-[#1769D2]'
                    : 'bg-white border-[#E5EAF1] hover:bg-[#F4F8FF]'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-3">
                    <div className="p-2 rounded-xl bg-[#1769D2] text-white shrink-0">
                      <QrCode className="w-4 h-4" />
                    </div>
                    <div>
                      <span className="text-xs font-extrabold text-[#172B46] block">Demo QR</span>
                      <span className="text-[11px] text-[#718096]">Visibly marked, not payable</span>
                    </div>
                  </div>
                  <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-100 text-amber-800">
                    NOT PAYABLE
                  </span>
                </div>

                {upiMethod === 'qr' && (
                  <div className="p-3 rounded-xl bg-white border border-dashed border-[#1769D2] text-center space-y-1.5">
                    <div className="w-24 h-24 mx-auto rounded-xl bg-[#F4F8FF] border border-[#E5EAF1] flex items-center justify-center">
                      <QrCode className="w-12 h-12 text-[#1769D2] opacity-75" />
                    </div>
                    <p className="text-[10px] font-extrabold uppercase tracking-wider text-[#17365D]">
                      DEMO QR — NOT PAYABLE
                    </p>
                  </div>
                )}
              </div>

              <button
                type="button"
                onClick={handleContinueFromChoose}
                className="w-full py-3.5 px-5 rounded-full bg-[#1769D2] hover:bg-[#1456A0] text-white font-extrabold text-sm cursor-pointer shadow-sm"
              >
                Continue
              </button>
            </div>
          )}

          {/* STEP 2: CONFIRM SCREEN (NO PIN, OTP, OR PASSWORD) */}
          {step === 'confirm' && (
            <div className="space-y-4">
              <div className="p-4 rounded-2xl bg-white border border-[#E5EAF1] space-y-2 text-xs">
                <div className="flex justify-between">
                  <span className="text-[#718096]">Method</span>
                  <strong className="text-[#172B46]">
                    {upiMethod === 'id'
                      ? `UPI ID (${upiId.trim()})`
                      : upiMethod === 'qr'
                      ? 'Demo QR (Desktop)'
                      : 'Demo UPI App'}
                  </strong>
                </div>
                <div className="flex justify-between">
                  <span className="text-[#718096]">Security</span>
                  <span className="font-semibold text-[#16A36A]">No PIN / OTP required in test mode</span>
                </div>
              </div>

              <button
                type="button"
                onClick={() => setStep('waiting')}
                className="w-full py-3.5 px-5 rounded-full bg-[#1769D2] hover:bg-[#1456A0] text-white font-extrabold text-sm cursor-pointer shadow-md"
              >
                Approve payment
              </button>

              <button
                type="button"
                onClick={() => setStep('choose')}
                className="w-full py-2.5 px-4 rounded-full bg-[#F4F8FF] text-[#172B46] font-bold text-xs cursor-pointer"
              >
                Change UPI method
              </button>
            </div>
          )}

          {/* STEP 3: WAITING SCREEN WITH 5:00 COUNTDOWN + DEMO CONTROLS */}
          {step === 'waiting' && (
            <div className="space-y-4 text-center">
              <div className="w-14 h-14 rounded-full bg-[#EAF3FF] text-[#1769D2] mx-auto flex items-center justify-center">
                <Clock className="w-7 h-7 animate-pulse" />
              </div>

              <div className="space-y-1">
                <h4 className="text-base font-extrabold text-[#172B46]">
                  Approve the request in your UPI app
                </h4>
                <p className="text-xs text-[#718096]">
                  Time remaining:{' '}
                  <strong className="font-mono text-[#1769D2]">{formatTimer(secondsLeft)}</strong>
                </p>
              </div>

              <button
                type="button"
                onClick={() => handleApproveAndProcess('COMPLETED')}
                className="w-full py-3.5 px-5 rounded-full bg-[#1769D2] hover:bg-[#1456A0] text-white font-extrabold text-sm cursor-pointer shadow-md"
              >
                Approve payment
              </button>

              <button
                type="button"
                onClick={handleCancelPayment}
                className="w-full py-2.5 px-4 rounded-full bg-[#F4F8FF] hover:bg-[#EAF3FF] text-[#DC5252] font-bold text-xs cursor-pointer border border-[#E5EAF1]"
              >
                Cancel
              </button>

              {/* Small Demo Controls Menu */}
              <div className="pt-2 border-t border-[#E5EAF1] text-left">
                <button
                  type="button"
                  onClick={() => setShowDemoControls((v) => !v)}
                  className="w-full flex items-center justify-between text-[11px] font-bold text-[#718096] hover:text-[#172B46] cursor-pointer"
                >
                  <span>Demo controls</span>
                  {showDemoControls ? (
                    <ChevronUp className="w-3.5 h-3.5" />
                  ) : (
                    <ChevronDown className="w-3.5 h-3.5" />
                  )}
                </button>

                {showDemoControls && (
                  <div className="grid grid-cols-3 gap-2 pt-2.5">
                    <button
                      type="button"
                      onClick={() => handleApproveAndProcess('COMPLETED')}
                      className="py-2 px-2 rounded-xl bg-emerald-50 text-[#16A36A] border border-emerald-200 text-[11px] font-bold flex items-center justify-center gap-1 cursor-pointer"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      <span>Success</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => handleApproveAndProcess('FAILED')}
                      className="py-2 px-2 rounded-xl bg-red-50 text-[#DC5252] border border-red-200 text-[11px] font-bold flex items-center justify-center gap-1 cursor-pointer"
                    >
                      <XCircle className="w-3.5 h-3.5" />
                      <span>Failure</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => handleApproveAndProcess('TIMEOUT')}
                      className="py-2 px-2 rounded-xl bg-amber-50 text-amber-800 border border-amber-200 text-[11px] font-bold flex items-center justify-center gap-1 cursor-pointer"
                    >
                      <Clock className="w-3.5 h-3.5" />
                      <span>Timeout</span>
                    </button>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* STEP 4: 2s PROCESSING ANIMATION */}
          {step === 'processing' && (
            <div className="py-6 text-center space-y-3">
              <Loader2 className="w-10 h-10 text-[#1769D2] animate-spin mx-auto" />
              <h4 className="text-base font-extrabold text-[#172B46]">
                Processing UPI test payment...
              </h4>
              <p className="text-xs text-[#718096]">
                Test mode, no money moves. Please do not refresh.
              </p>
            </div>
          )}

          <div className="flex items-center justify-center gap-1.5 text-[10px] text-[#718096] pt-1">
            <ShieldCheck className="w-3.5 h-3.5 text-[#1769D2]" />
            <span>Test mode, no money moves · No PIN or OTP collected</span>
          </div>
        </div>
      </div>
    </div>,
    document.body
  );
}

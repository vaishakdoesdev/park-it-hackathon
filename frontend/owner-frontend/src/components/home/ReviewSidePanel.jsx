import React, { useState, useEffect } from 'react';
import { X, VideoOff } from 'lucide-react';
import { useOwner } from '../../context/OwnerContext';
import { ownerApi } from '../../services/ownerApi';

export default function ReviewSidePanel({ space, onClose }) {
  const { activeFacilityId, cameraStatus, frameResolution, wsStatus, reviewSpace, showToast } = useOwner();
  const [submitting, setSubmitting] = useState(false);
  const [imgError, setImgError] = useState(false);

  useEffect(() => {
    setImgError(false);
  }, [space?.id]);

  useEffect(() => {
    const onKeyDown = (e) => {
      if (e.key === 'Escape') onClose();
    };
    if (space) window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [space, onClose]);

  if (!space) return null;

  const streamUrl = ownerApi.getCameraStreamUrl(activeFacilityId, cameraStatus.cameraId);
  const [resW, resH] = frameResolution || [1280, 720];
  const confidencePct =
    typeof space.confidence === 'number' ? `${Math.round(space.confidence * 100)}%` : null;

  const handleDecision = async (decision) => {
    setSubmitting(true);
    try {
      await reviewSpace(space.id, decision);
      onClose();
    } catch (err) {
      showToast(err.message || 'Unable to save review decision.', 'warning');
    } finally {
      setSubmitting(false);
    }
  };

  const disabled = submitting || wsStatus === 'reconnecting';

  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      {/* Dimmed backdrop */}
      <div
        onClick={onClose}
        aria-hidden="true"
        className="fixed inset-0 bg-midnight/35 backdrop-blur-[1px]"
      />

      {/* 420px Right Slide Panel */}
      <aside
        role="dialog"
        aria-modal="true"
        aria-labelledby="review-panel-title"
        className="relative z-10 w-full max-w-[420px] h-full bg-white dark:bg-darkCard shadow-panel flex flex-col animate-slide-in-right"
      >
        {/* Header */}
        <div className="px-6 py-5 border-b border-borderLight dark:border-darkBorder flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 min-w-0">
            <h2
              id="review-panel-title"
              className="font-heading font-bold text-lg text-midnight dark:text-white truncate"
            >
              Review space {space.id}
            </h2>
            <span className="px-2.5 h-6 inline-flex items-center rounded-full bg-warning-fill text-midnight text-xs font-semibold shrink-0">
              Needs review
            </span>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close review panel"
            className="h-9 w-9 rounded-full flex items-center justify-center text-textSoft hover:bg-mist dark:hover:bg-darkSoft"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-6 space-y-5">
          {/* Camera view with relevant space highlighted */}
          <div className="relative w-full aspect-video rounded-card overflow-hidden bg-soft dark:bg-darkSoft border border-borderLight dark:border-darkBorder flex items-center justify-center">
            {!cameraStatus.connected || imgError ? (
              <div className="flex flex-col items-center text-center p-4">
                <VideoOff className="h-6 w-6 text-error mb-2" />
                <p className="text-xs font-medium text-textSoft dark:text-darkTextSoft">
                  Camera offline
                </p>
              </div>
            ) : (
              <>
                <img
                  src={streamUrl}
                  alt={`Live camera view of space ${space.id}`}
                  onError={() => setImgError(true)}
                  className="w-full h-full object-cover"
                />
                {Array.isArray(space.points) && space.points.length >= 3 && (
                  <svg
                    viewBox={`0 0 ${resW} ${resH}`}
                    preserveAspectRatio="none"
                    className="absolute inset-0 w-full h-full pointer-events-none"
                  >
                    <polygon
                      points={space.points.map((p) => `${p[0]},${p[1]}`).join(' ')}
                      fill="rgba(227, 166, 42, 0.22)"
                      stroke="#E3A62A"
                      strokeWidth="4"
                      className="animate-svg-review"
                    />
                  </svg>
                )}
              </>
            )}
          </div>

          {/* Plain Explanation */}
          <div>
            <p className="text-[15px] leading-[22px] text-midnight dark:text-white">
              The camera can&apos;t tell if this space is occupied. Please look and decide.
            </p>
            {confidencePct && (
              <p className="text-xs text-textSoft dark:text-darkTextSoft mt-1.5">
                Confidence {confidencePct}
              </p>
            )}
          </div>
        </div>

        {/* Bottom Action Stack */}
        <div className="p-6 border-t border-borderLight dark:border-darkBorder space-y-3 bg-paper/60 dark:bg-darkSoft/40">
          <div>
            <button
              type="button"
              disabled={disabled}
              onClick={() => handleDecision('APPROVE_AVAILABLE')}
              className="w-full h-11 rounded-button bg-navy hover:bg-midnight text-white font-heading font-semibold text-sm transition-colors duration-150 disabled:opacity-50"
            >
              Approve as available
            </button>
            <p className="text-[12px] text-textSoft dark:text-darkTextSoft mt-1">
              The space turns green and drivers can book it.
            </p>
          </div>

          <div>
            <button
              type="button"
              disabled={disabled}
              onClick={() => handleDecision('MARK_OCCUPIED')}
              className="w-full h-11 rounded-button bg-error-fill hover:bg-error/25 text-error font-heading font-semibold text-sm transition-colors duration-150 disabled:opacity-50"
            >
              Mark as occupied
            </button>
            <p className="text-[12px] text-textSoft dark:text-darkTextSoft mt-1">
              The space turns red and drivers cannot book it.
            </p>
          </div>

          <div>
            <button
              type="button"
              disabled={disabled}
              onClick={() => handleDecision('KEEP_UNDER_REVIEW')}
              className="w-full h-11 rounded-button bg-white dark:bg-darkCard border border-borderLight dark:border-darkBorder hover:bg-mist dark:hover:bg-darkSoft text-midnight dark:text-white font-heading font-semibold text-sm transition-colors duration-150 disabled:opacity-50"
            >
              Keep under review
            </button>
            <p className="text-[12px] text-textSoft dark:text-darkTextSoft mt-1">
              The space stays yellow and drivers cannot book it.
            </p>
          </div>
        </div>
      </aside>
    </div>
  );
}

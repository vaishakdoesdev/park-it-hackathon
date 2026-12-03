import React, { useState, useEffect } from 'react';
import { Pause, Play, Lock, Unlock } from 'lucide-react';
import { useOwner } from '../../context/OwnerContext';

export default function ManageSpacesCard({ selectedSpaceId, onSelectSpaceId }) {
  const { spaces, wsStatus, updateSpaceControl, showToast } = useOwner();
  const [confirmAction, setConfirmAction] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  const activeId = selectedSpaceId || spaces[0]?.id || '';
  const selectedSpace = spaces.find((s) => s.id === activeId);
  const isDisabled = wsStatus === 'reconnecting' || !selectedSpace || submitting;

  useEffect(() => {
    setConfirmAction(null);
  }, [activeId]);

  const isStopped = selectedSpace?.bookingState === 'stopped';
  const isReserved = selectedSpace?.bookingState === 'reserved';

  const handleConfirm = async () => {
    if (!selectedSpace || !confirmAction) return;
    setSubmitting(true);
    try {
      await updateSpaceControl(selectedSpace.id, confirmAction.action);
      setConfirmAction(null);
    } catch (err) {
      showToast(err.message || 'Unable to update space control.', 'warning');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="bg-white dark:bg-darkCard border border-borderLight dark:border-darkBorder rounded-card p-5 sm:p-6 flex flex-col justify-between">
      <div>
        <h2 className="font-heading font-bold text-[20px] leading-[26px] text-midnight dark:text-white">
          Manage parking spaces
        </h2>
        <p className="text-xs text-textSoft dark:text-darkTextSoft mt-1">
          Select a space from the dropdown or click a bay on the map above.
        </p>

        {/* Space Selector */}
        <div className="mt-4">
          <label
            htmlFor="manage-space-select"
            className="block text-[13px] font-semibold text-midnight dark:text-white mb-1.5"
          >
            Parking space
          </label>
          <select
            id="manage-space-select"
            value={activeId}
            onChange={(e) => onSelectSpaceId(e.target.value)}
            disabled={spaces.length === 0}
            className="w-full h-11 px-3 rounded-button bg-soft dark:bg-darkSoft border border-borderLight dark:border-darkBorder text-sm font-medium text-midnight dark:text-white"
          >
            {spaces.length === 0 ? (
              <option value="">No spaces loaded</option>
            ) : (
              spaces.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.id} — {s.physicalStatus} ({s.bookingState})
                </option>
              ))
            )}
          </select>
        </div>

        {/* Two Simple Controls */}
        <div className="mt-5 grid grid-cols-1 sm:grid-cols-2 gap-3">
          <button
            type="button"
            disabled={isDisabled}
            onClick={() =>
              setConfirmAction({
                action: isStopped ? 'resume_bookings' : 'stop_bookings',
                prompt: isStopped
                  ? `Drivers will be able to book ${selectedSpace.id} again (if available). Continue?`
                  : `Drivers will no longer be able to book ${selectedSpace.id}. Continue?`,
              })
            }
            className={`h-11 px-4 rounded-button font-heading font-semibold text-sm inline-flex items-center justify-center gap-2 border transition-colors duration-150 disabled:opacity-50 disabled:cursor-not-allowed ${
              isStopped
                ? 'bg-navy text-white border-navy hover:bg-midnight'
                : 'bg-white dark:bg-darkSoft text-midnight dark:text-white border-borderLight dark:border-darkBorder hover:bg-mist dark:hover:bg-darkBorder'
            }`}
          >
            {isStopped ? <Play className="h-4 w-4" /> : <Pause className="h-4 w-4" />}
            <span>{isStopped ? 'Resume bookings' : 'Stop bookings'}</span>
          </button>

          <button
            type="button"
            disabled={isDisabled}
            onClick={() =>
              setConfirmAction({
                action: isReserved ? 'release' : 'reserve',
                prompt: isReserved
                  ? `Release owner reservation on ${selectedSpace.id} so drivers can book it if available?`
                  : `Reserve ${selectedSpace.id} for owner use? Public bookings will be blocked.`,
              })
            }
            className={`h-11 px-4 rounded-button font-heading font-semibold text-sm inline-flex items-center justify-center gap-2 transition-colors duration-150 disabled:opacity-50 disabled:cursor-not-allowed ${
              isReserved
                ? 'bg-white dark:bg-darkSoft text-signal border border-signal hover:bg-mist'
                : 'bg-mist hover:bg-sky/50 text-navy'
            }`}
          >
            {isReserved ? <Unlock className="h-4 w-4" /> : <Lock className="h-4 w-4" />}
            <span>{isReserved ? 'Release reservation' : 'Reserve space'}</span>
          </button>
        </div>
      </div>

      {/* Plain-language Confirmation Step */}
      {confirmAction && (
        <div className="mt-4 p-3.5 rounded-xl bg-paper dark:bg-darkSoft border border-borderLight dark:border-darkBorder">
          <p className="text-xs font-medium text-midnight dark:text-white">
            {confirmAction.prompt}
          </p>
          <div className="mt-3 flex items-center justify-end gap-2">
            <button
              type="button"
              onClick={() => setConfirmAction(null)}
              className="h-9 px-3 rounded-button border border-borderLight dark:border-darkBorder text-xs font-semibold text-midnight dark:text-white bg-white dark:bg-darkCard"
            >
              Cancel
            </button>
            <button
              type="button"
              disabled={submitting}
              onClick={handleConfirm}
              className="h-9 px-4 rounded-button bg-navy text-white text-xs font-heading font-semibold hover:bg-midnight disabled:opacity-50"
            >
              {submitting ? 'Saving…' : 'Confirm'}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

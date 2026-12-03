import React from 'react';
import { WifiOff, VideoOff } from 'lucide-react';
import { useOwner } from '../../context/OwnerContext';

export default function StatusBanners() {
  const { cameraStatus, wsStatus } = useOwner();

  if (wsStatus !== 'reconnecting' && cameraStatus.connected) {
    return null;
  }

  return (
    <div className="space-y-2 mb-6">
      {wsStatus === 'reconnecting' && (
        <div
          role="status"
          className="flex items-center gap-3 px-4 py-3 rounded-card bg-warning-fill border border-warning/40 text-midnight text-sm font-medium"
        >
          <WifiOff className="h-4 w-4 text-warning shrink-0" strokeWidth={2} />
          <span>
            Reconnecting… Live updates are paused. Space controls are disabled until the connection returns.
          </span>
        </div>
      )}

      {!cameraStatus.connected && (
        <div
          role="alert"
          className="flex items-center gap-3 px-4 py-3 rounded-card bg-error-fill border border-error/40 text-midnight text-sm font-medium"
        >
          <VideoOff className="h-4 w-4 text-error shrink-0" strokeWidth={2} />
          <span>
            {cameraStatus.name || 'Camera 01'} is offline. Space statuses may be out of date.
          </span>
        </div>
      )}
    </div>
  );
}

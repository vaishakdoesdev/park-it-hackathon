import { Camera, AlertTriangle, RefreshCw } from 'lucide-react';
import { CAMERA_STATUS } from '../../utils/constants';
import { formatRelativeTime, isDataStale } from '../../utils/dateHelpers';

export default function CameraStatus({ camera, onRecalibrate }) {
  if (!camera) {
    return (
      <div className="p-3.5 rounded-xl bg-yellow-50 border border-yellow-300 text-xs text-yellow-900 flex items-center gap-2">
        <AlertTriangle className="w-4 h-4 shrink-0 text-yellow-600" />
        <span>No camera detection feed registered for this hub.</span>
      </div>
    );
  }

  const isConnected = camera.status === CAMERA_STATUS.CONNECTED;
  const stale = isDataStale(camera.lastDetection);

  return (
    <div
      className={`p-4 rounded-xl border text-xs transition-colors ${
        stale
          ? 'bg-yellow-50/80 border-yellow-300 text-yellow-950'
          : isConnected
          ? 'bg-[#F6F6F6] border-[#E5E7EB] text-[#09090B]'
          : 'bg-red-50 border-red-200 text-red-900'
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded-xl bg-white text-[#09090B] border border-[#E5E7EB]">
            <Camera className="w-4 h-4" />
          </div>

          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <span className="font-bold text-[#09090B]">
                Overhead Camera · {camera.id || 'CV-Sensor'}
              </span>
              <span
                className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider border ${
                  isConnected
                    ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                    : 'bg-red-50 text-red-700 border-red-200'
                }`}
              >
                {camera.status}
              </span>
            </div>

            <p className="text-[11px] text-[#71717A] mt-0.5 tabular-nums">
              Last detection: <strong className="text-[#09090B]">{formatRelativeTime(camera.lastDetection)}</strong>
              {camera.confidenceScore && ` · Vision confidence ${(camera.confidenceScore * 100).toFixed(0)}%`}
            </p>
          </div>
        </div>

        {onRecalibrate && (
          <button
            type="button"
            onClick={onRecalibrate}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[11px] font-semibold bg-white border border-[#E5E7EB] hover:border-black text-[#09090B] transition-colors cursor-pointer"
          >
            <RefreshCw className="w-3 h-3" />
            <span>Refresh Feed</span>
          </button>
        )}
      </div>

      {stale && (
        <div className="mt-2.5 pt-2.5 border-t border-yellow-200 flex items-center gap-2 text-[11px] text-yellow-900 font-medium">
          <AlertTriangle className="w-3.5 h-3.5 shrink-0 text-yellow-600" />
          <span>
            <strong>Detection data is stale (&gt;90s).</strong> Please verify bay availability visually on arrival.
          </span>
        </div>
      )}
    </div>
  );
}

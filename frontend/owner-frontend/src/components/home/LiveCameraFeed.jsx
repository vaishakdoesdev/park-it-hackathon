import React, { useState, useRef } from 'react';
import { Maximize2, Minimize2, VideoOff, Eye } from 'lucide-react';
import { useOwner } from '../../context/OwnerContext';
import { ownerApi } from '../../services/ownerApi';

const OVERLAY_COLORS = {
  available: '#2E9E6B',
  occupied: '#D64F4A',
  review: '#E3A62A',
  unknown: '#9AA4BD',
};

function formatTimeAgo(iso) {
  if (!iso) return 'Waiting for update';
  const diff = Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 1000));
  if (diff < 5) return 'Updated just now';
  if (diff < 60) return `Updated ${diff} s ago`;
  const mins = Math.floor(diff / 60);
  return `Updated ${mins} m ago`;
}

export default function LiveCameraFeed({ onReviewFirst }) {
  const { cameraStatus, spaces, frameResolution, startCamera, showToast } = useOwner();
  const [streamLoaded, setStreamLoaded] = useState(false);
  const [streamError, setStreamError] = useState(false);
  const [startingCam, setStartingCam] = useState(false);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [showOverlays, setShowOverlays] = useState(true);
  const containerRef = useRef(null);

  const streamUrl = ownerApi.getCameraStreamUrl();
  const [resW, resH] = frameResolution || [1280, 720];

  const toggleFullscreen = async () => {
    if (!containerRef.current) return;
    try {
      if (!document.fullscreenElement) {
        await containerRef.current.requestFullscreen();
        setIsFullscreen(true);
      } else {
        await document.exitFullscreen();
        setIsFullscreen(false);
      }
    } catch {
      // ignore fullscreen permission errors
    }
  };

  const reviewableCount = spaces.filter((s) => s.physicalStatus === 'review').length;

  return (
    <div
      ref={containerRef}
      className="bg-white dark:bg-darkCard border border-borderLight dark:border-darkBorder rounded-card p-5 flex flex-col"
    >
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div className="flex items-center gap-3">
          <h2 className="font-heading font-bold text-[20px] leading-[26px] text-midnight dark:text-white">
            Live camera feed
          </h2>
          <span className="text-sm text-textSoft dark:text-darkTextSoft font-medium">
            {cameraStatus.name || 'Camera 01'}
          </span>
        </div>

        <div className="flex items-center gap-2">
          <span
            className={`inline-flex items-center gap-1.5 px-3 h-6 rounded-full text-xs font-semibold ${
              cameraStatus.connected && !streamError
                ? 'bg-success-fill text-success dark:bg-success/20'
                : 'bg-error-fill text-error dark:bg-error/20'
            }`}
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                cameraStatus.connected && !streamError ? 'bg-success' : 'bg-error'
              }`}
            />
            {cameraStatus.connected && !streamError ? 'Connected' : 'Offline'}
          </span>

          <button
            type="button"
            onClick={() => setShowOverlays((v) => !v)}
            className="inline-flex items-center gap-1.5 px-3 h-8 rounded-button border border-borderLight dark:border-darkBorder text-xs font-semibold text-midnight dark:text-white hover:bg-mist dark:hover:bg-darkSoft transition-colors duration-150"
          >
            <Eye className="h-3.5 w-3.5" />
            <span>{showOverlays ? 'Hide overlays' : 'Show overlays'}</span>
          </button>

          <button
            type="button"
            onClick={toggleFullscreen}
            aria-label={isFullscreen ? 'Exit full screen' : 'Full screen'}
            className="h-8 w-8 rounded-button border border-borderLight dark:border-darkBorder flex items-center justify-center text-midnight dark:text-white hover:bg-mist dark:hover:bg-darkSoft transition-colors duration-150"
          >
            {isFullscreen ? <Minimize2 className="h-4 w-4" /> : <Maximize2 className="h-4 w-4" />}
          </button>
        </div>
      </div>

      {/* 16:9 Live Video Container */}
      <div className="relative w-full aspect-video rounded-card overflow-hidden bg-soft dark:bg-darkSoft border border-borderLight dark:border-darkBorder flex items-center justify-center">
        {!cameraStatus.connected || streamError ? (
          <div className="flex flex-col items-center justify-center text-center p-6">
            <div className="h-12 w-12 rounded-full bg-error-fill text-error flex items-center justify-center mb-3">
              <VideoOff className="h-6 w-6" strokeWidth={2} />
            </div>
            <p className="font-heading font-semibold text-base text-midnight dark:text-white">
              Camera offline
            </p>
            <p className="text-xs text-textSoft dark:text-darkTextSoft mt-1 max-w-xs">
              Waiting for the live camera stream from the parking lot.
            </p>
            <button
              type="button"
              disabled={startingCam}
              onClick={async () => {
                setStartingCam(true);
                setStreamError(false);
                try {
                  await startCamera();
                } catch (err) {
                  showToast(err.message || 'Unable to start camera.', 'warning');
                } finally {
                  setStartingCam(false);
                }
              }}
              className="mt-4 h-9 px-4 rounded-button bg-navy hover:bg-midnight text-white font-heading font-semibold text-xs transition-colors duration-150 disabled:opacity-50"
            >
              {startingCam ? 'Initializing…' : 'Start camera'}
            </button>
          </div>
        ) : (
          <>
            {!streamLoaded && (
              <div className="absolute inset-0 flex flex-col items-center justify-center text-center p-6 bg-soft dark:bg-darkSoft z-0">
                <p className="font-heading font-semibold text-sm text-textSoft dark:text-darkTextSoft">
                  Live camera preview
                </p>
              </div>
            )}

            <img
              src={streamUrl}
              alt="Live parking camera feed"
              onLoad={() => {
                setStreamLoaded(true);
                setStreamError(false);
              }}
              onError={() => {
                setStreamLoaded(false);
                setStreamError(true);
              }}
              className="relative z-10 w-full h-full object-cover"
            />

            {/* Computer Vision Polygon Overlays */}
            {showOverlays && spaces.some((s) => Array.isArray(s.points) && s.points.length >= 3) && (
              <svg
                viewBox={`0 0 ${resW} ${resH}`}
                preserveAspectRatio="none"
                className="absolute inset-0 w-full h-full z-20 pointer-events-none"
              >
                {spaces.map((space) => {
                  if (!Array.isArray(space.points) || space.points.length < 3) return null;
                  const pts = space.points.map((p) => `${p[0]},${p[1]}`).join(' ');
                  const strokeColor = OVERLAY_COLORS[space.physicalStatus] || OVERLAY_COLORS.unknown;
                  const [labelX, labelY] = space.points[0];
                  const isReview = space.physicalStatus === 'review';

                  return (
                    <g key={space.id}>
                      <polygon
                        points={pts}
                        fill="transparent"
                        stroke={strokeColor}
                        strokeWidth="3"
                        className={isReview ? 'animate-svg-review' : ''}
                      />
                      <rect
                        x={labelX}
                        y={Math.max(0, labelY - 24)}
                        width="38"
                        height="22"
                        rx="6"
                        fill={strokeColor}
                      />
                      <text
                        x={labelX + 19}
                        y={Math.max(15, labelY - 8)}
                        textAnchor="middle"
                        fill="#FFFFFF"
                        fontSize="13"
                        fontWeight="700"
                        fontFamily="Montserrat, sans-serif"
                      >
                        {space.id}
                      </text>
                    </g>
                  );
                })}
              </svg>
            )}
          </>
        )}
      </div>

      {/* Bottom Bar */}
      <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
        <span className="text-[12px] leading-[16px] text-textSoft dark:text-darkTextSoft">
          {formatTimeAgo(cameraStatus.lastUpdated)}
        </span>

        <button
          type="button"
          onClick={onReviewFirst}
          className="h-10 px-4 rounded-button bg-mist hover:bg-sky/50 text-navy font-heading font-semibold text-sm transition-colors duration-150"
        >
          {reviewableCount > 0 ? `Review camera feed (${reviewableCount})` : 'Review camera feed'}
        </button>
      </div>
    </div>
  );
}

import { useState, useEffect, useRef, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import jsQR from 'jsqr';
import { locationService } from '../../services/locationService';
import { parseLocationQr } from '../../utils/qrLocationParser';
import { usePwa } from '../../context/PwaContext';
import Button from '../../components/common/Button';
import Input from '../../components/common/Input';
import {
  QrCode,
  Camera,
  CameraOff,
  AlertCircle,
  WifiOff,
  ArrowRight,
  RefreshCw,
  KeyRound,
} from 'lucide-react';

export default function ScanLocationQr() {
  const navigate = useNavigate();
  const { isOnline } = usePwa();

  const videoRef = useRef(null);
  const canvasRef = useRef(null);
  const streamRef = useRef(null);
  const rafRef = useRef(null);
  const scanningBusyRef = useRef(false);

  const [cameraState, setCameraState] = useState('initializing'); // 'initializing' | 'active' | 'denied' | 'no_camera' | 'error'
  const [errorMsg, setErrorMsg] = useState('');
  const [manualCode, setManualCode] = useState('');
  const [validating, setValidating] = useState(false);

  const stopCamera = useCallback(() => {
    if (rafRef.current) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
  }, []);

  const handleDecodedPayload = useCallback(
    async (rawText) => {
      if (scanningBusyRef.current) return;
      scanningBusyRef.current = true;
      setErrorMsg('');

      const parsed = parseLocationQr(rawText);
      if (!parsed.valid) {
        setErrorMsg(parsed.error);
        setTimeout(() => {
          scanningBusyRef.current = false;
        }, 1200);
        return;
      }

      if (!isOnline) {
        setErrorMsg('You are offline. Live location check and booking require an internet connection.');
        scanningBusyRef.current = false;
        return;
      }

      setValidating(true);
      try {
        const res = await locationService.validateScannedLocation(parsed.locationId);
        if (res.isOffline) {
          setErrorMsg('You are offline. Connect to the internet to open this parking location.');
          scanningBusyRef.current = false;
          return;
        }
        if (!res.data) {
          setErrorMsg(`Unknown parking location "${parsed.locationId}". Please verify the QR code.`);
          setTimeout(() => {
            scanningBusyRef.current = false;
          }, 1200);
          return;
        }

        stopCamera();
        navigate(`/location/${res.data.id}`);
      } catch {
        setErrorMsg('Could not verify this location. Please try again.');
        scanningBusyRef.current = false;
      } finally {
        setValidating(false);
      }
    },
    [isOnline, navigate, stopCamera]
  );

  const startCamera = useCallback(async () => {
    stopCamera();
    setErrorMsg('');

    if (typeof navigator === 'undefined' || !navigator.mediaDevices?.getUserMedia) {
      setCameraState('no_camera');
      setErrorMsg('Camera access is not available in this browser or device. Enter the location code manually below.');
      return;
    }

    setCameraState('initializing');

    try {
      if (navigator.mediaDevices.enumerateDevices) {
        const devices = await navigator.mediaDevices.enumerateDevices();
        const videoDevices = devices.filter((d) => d.kind === 'videoinput');
        if (videoDevices.length === 0) {
          setCameraState('no_camera');
          setErrorMsg('No camera was detected on this device. Enter the location code manually below.');
          return;
        }
      }

      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: 'environment' } },
        audio: false,
      });

      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }
      setCameraState('active');

      const scanFrame = async () => {
        const video = videoRef.current;
        const canvas = canvasRef.current;
        if (!video || !canvas || !streamRef.current) return;

        if (video.readyState === video.HAVE_ENOUGH_DATA && !scanningBusyRef.current) {
          const w = video.videoWidth;
          const h = video.videoHeight;
          if (w > 0 && h > 0) {
            canvas.width = w;
            canvas.height = h;
            const ctx = canvas.getContext('2d', { willReadFrequently: true });
            ctx.drawImage(video, 0, 0, w, h);
            const imageData = ctx.getImageData(0, 0, w, h);
            const code = jsQR(imageData.data, imageData.width, imageData.height, {
              inversionAttempts: 'dontInvert',
            });
            if (code?.data) {
              handleDecodedPayload(code.data);
            }
          }
        }
        rafRef.current = requestAnimationFrame(scanFrame);
      };

      rafRef.current = requestAnimationFrame(scanFrame);
    } catch (err) {
      if (err?.name === 'NotAllowedError' || err?.name === 'PermissionDeniedError') {
        setCameraState('denied');
        setErrorMsg(
          'Camera permission was denied. Allow camera access in your browser settings to scan, or enter the location code manually below.'
        );
      } else if (err?.name === 'NotFoundError' || err?.name === 'DevicesNotFoundError') {
        setCameraState('no_camera');
        setErrorMsg('No camera found on this device. Enter the location code manually below.');
      } else {
        setCameraState('error');
        setErrorMsg('Unable to start camera stream. Use manual location code entry below.');
      }
    }
  }, [handleDecodedPayload, stopCamera]);

  useEffect(() => {
    startCamera();
    return () => stopCamera();
  }, [startCamera, stopCamera]);

  const handleManualSubmit = async (e) => {
    e.preventDefault();
    if (!manualCode.trim()) {
      setErrorMsg('Please enter a parking location code (e.g. loc_mys_01).');
      return;
    }
    scanningBusyRef.current = false;
    await handleDecodedPayload(manualCode.trim());
  };

  return (
    <div className="max-w-2xl mx-auto space-y-5 animate-fade-in">
      <div>
        <h1 className="text-2xl font-extrabold text-[#09090B]">Scan Location QR</h1>
        <p className="text-xs text-[#71717A] mt-0.5">
          Point your camera at the printed PRAKit QR sign at the parking site, or enter the location code manually.
        </p>
      </div>

      {!isOnline && (
        <div className="p-4 rounded-2xl bg-yellow-50 border border-yellow-300 text-xs text-yellow-950 flex items-start gap-2.5">
          <WifiOff className="w-4 h-4 text-yellow-700 shrink-0 mt-0.5" />
          <div>
            <strong className="block">You are offline</strong>
            <span>Opening a scanned location, viewing live slots, and paying require an internet connection.</span>
          </div>
        </div>
      )}

      {/* Camera Viewfinder Card */}
      <div className="bg-white p-4 sm:p-5 rounded-[20px] border border-[#E5E7EB] shadow-xs space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 text-xs font-bold text-[#09090B]">
            <Camera className="w-4 h-4" />
            <span>Camera Scanner</span>
          </div>
          <Button type="button" variant="outline" size="sm" icon={RefreshCw} onClick={startCamera}>
            Retry Camera
          </Button>
        </div>

        <div className="relative w-full aspect-[4/3] max-h-[340px] rounded-2xl overflow-hidden bg-[#172B46] flex items-center justify-center border border-[#D6E6FF]">
          <video
            ref={videoRef}
            playsInline
            muted
            className={`w-full h-full object-cover ${cameraState === 'active' ? 'block' : 'hidden'}`}
          />
          <canvas ref={canvasRef} className="hidden" />

          {cameraState === 'active' && (
            <div className="absolute inset-0 pointer-events-none flex items-center justify-center">
              <div className="w-48 h-48 border-2 border-[#1769D2] rounded-[20px] shadow-[0_0_0_9999px_rgba(20,38,63,0.45)]" />
            </div>
          )}

          {cameraState !== 'active' && (
            <div className="p-6 text-center text-white space-y-2 max-w-xs">
              {cameraState === 'initializing' ? (
                <>
                  <QrCode className="w-10 h-10 mx-auto text-zinc-300 animate-pulse" />
                  <p className="text-xs font-semibold">Starting camera...</p>
                </>
              ) : (
                <>
                  <CameraOff className="w-10 h-10 mx-auto text-zinc-400" />
                  <p className="text-xs font-semibold">
                    {cameraState === 'denied'
                      ? 'Camera Permission Denied'
                      : cameraState === 'no_camera'
                      ? 'No Camera Available'
                      : 'Camera Unavailable'}
                  </p>
                  <p className="text-[11px] text-zinc-400">
                    Use manual location code entry below to continue.
                  </p>
                </>
              )}
            </div>
          )}
        </div>

        {errorMsg && (
          <div className="p-3.5 rounded-xl bg-red-50 border border-red-200 text-xs text-red-800 flex items-start gap-2">
            <AlertCircle className="w-4 h-4 text-red-600 shrink-0 mt-0.5" />
            <span>{errorMsg}</span>
          </div>
        )}
      </div>

      {/* Manual Location Code Entry */}
      <form
        onSubmit={handleManualSubmit}
        className="bg-white p-4 sm:p-5 rounded-[20px] border border-[#E5E7EB] shadow-xs space-y-4"
      >
        <div className="flex items-center gap-2">
          <KeyRound className="w-4 h-4 text-[#09090B]" />
          <h3 className="text-sm font-bold text-[#09090B]">Enter Location Code Manually</h3>
        </div>

        <p className="text-xs text-[#71717A]">
          Type the location code printed beneath the site QR sign (for example <code className="bg-[#F3F4F6] px-1.5 py-0.5 rounded font-mono text-[#09090B]">loc_mys_01</code>) or paste the site QR link.
        </p>

        <div className="flex flex-col sm:flex-row gap-2.5">
          <div className="flex-1">
            <Input
              name="locationCode"
              value={manualCode}
              onChange={(e) => setManualCode(e.target.value)}
              placeholder="e.g. loc_mys_01"
              disabled={validating}
            />
          </div>
          <Button type="submit" variant="primary" loading={validating} disabled={!isOnline}>
            <span>Open Location</span>
            <ArrowRight className="w-4 h-4" />
          </Button>
        </div>
      </form>
    </div>
  );
}

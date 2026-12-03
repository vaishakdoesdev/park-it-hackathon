import { useState, useEffect } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { usePwa } from '../../context/PwaContext';
import { locationService } from '../../services/locationService';
import { useParkingStatus } from '../../hooks/useParkingStatus';
import CameraStatus from '../../components/parking/CameraStatus';
import AvailabilitySummary from '../../components/parking/AvailabilitySummary';
import SlotGrid from '../../components/parking/SlotGrid';
import Loader from '../../components/common/Loader';
import Button from '../../components/common/Button';
import { MapPin, Navigation, CreditCard, QrCode, LogIn, UserPlus, WifiOff, AlertTriangle, ArrowLeft } from 'lucide-react';
import { formatCurrency } from '../../utils/formatters';
import { getDirectionsUrl } from '../../utils/locationData';
import { SLOT_STATUS, LOGO_PATH } from '../../utils/constants';

export default function LocationEntry() {
  const { locationId } = useParams();
  const navigate = useNavigate();
  const { isAuthenticated } = useAuth();
  const { isOnline } = usePwa();

  const [location, setLocation] = useState(null);
  const [selectedSlot, setSelectedSlot] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const { status, emptyCount, occupiedCount, uncertainCount, totalSlots, refetch } =
    useParkingStatus(isOnline ? locationId : null);

  useEffect(() => {
    const loadLocation = async () => {
      if (!isOnline) {
        setLoading(false);
        setError('offline');
        return;
      }
      setLoading(true);
      setError(null);
      try {
        const res = await locationService.validateScannedLocation(locationId);
        if (res.isOffline) {
          setError('offline');
          return;
        }
        if (!res.data) {
          setError('unknown');
          return;
        }
        setLocation(res.data);
        const firstEmpty = res.data.slots?.find((s) => s.status === SLOT_STATUS.EMPTY) || null;
        setSelectedSlot(firstEmpty);
      } catch {
        setError('unknown');
      } finally {
        setLoading(false);
      }
    };
    loadLocation();
  }, [locationId, isOnline]);

  const handleAuthRedirect = (authPath) => {
    const target = `/location/${locationId}`;
    sessionStorage.setItem('parkit_post_auth_redirect', target);
    navigate(authPath, { state: { from: { pathname: target } } });
  };

  const handleBookSlot = (slotArg) => {
    const slot = slotArg || selectedSlot;
    const checkoutPath =
      slot && slot.status === SLOT_STATUS.EMPTY
        ? `/checkout/${location.id}?slot=${encodeURIComponent(slot.number)}`
        : `/checkout/${location.id}`;

    if (!isAuthenticated) {
      sessionStorage.setItem('parkit_post_auth_redirect', `/location/${locationId}`);
      navigate('/login', { state: { from: { pathname: `/location/${locationId}` } } });
      return;
    }

    navigate(checkoutPath);
  };

  const renderContent = () => {
    if (loading) {
      return <Loader text="Validating parking location..." />;
    }

    if (error === 'offline') {
      return (
        <div className="max-w-lg mx-auto bg-white p-8 rounded-2xl border border-[#E5E7EB] text-center space-y-4">
          <div className="w-12 h-12 rounded-full bg-yellow-50 text-yellow-700 mx-auto flex items-center justify-center">
            <WifiOff className="w-6 h-6" />
          </div>
          <h2 className="text-lg font-extrabold text-[#09090B]">Internet Required</h2>
          <p className="text-xs text-[#71717A] leading-relaxed">
            You are currently offline. Viewing live slot availability, booking a slot, and paying require an active internet connection.
          </p>
          <div className="flex justify-center gap-2 pt-2">
            <Button variant="outline" size="sm" onClick={() => navigate('/parking-history')}>
              View Saved History
            </Button>
          </div>
        </div>
      );
    }

    if (error === 'unknown' || !location) {
      return (
        <div className="max-w-lg mx-auto bg-white p-8 rounded-2xl border border-[#E5E7EB] text-center space-y-4">
          <div className="w-12 h-12 rounded-full bg-red-50 text-red-600 mx-auto flex items-center justify-center">
            <AlertTriangle className="w-6 h-6" />
          </div>
          <h2 className="text-lg font-extrabold text-[#09090B]">Unknown Parking Location</h2>
          <p className="text-xs text-[#71717A] leading-relaxed">
            Location code <strong className="font-mono text-[#09090B]">{locationId}</strong> was not found in registered PRAKit hubs.
          </p>
          <div className="flex justify-center gap-2 pt-2">
            <Button variant="primary" size="sm" icon={QrCode} onClick={() => navigate('/scan')}>
              Scan Another QR
            </Button>
            <Button variant="outline" size="sm" onClick={() => navigate('/home')}>
              Home
            </Button>
          </div>
        </div>
      );
    }

    const mapsUrl = getDirectionsUrl(location);

    return (
      <div className="space-y-6 animate-fade-in">
        {isAuthenticated && (
          <div className="flex items-center justify-between">
            <Link
              to="/home"
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#71717A] hover:text-[#09090B]"
            >
              <ArrowLeft className="w-4 h-4" />
              <span>Back to Nearby Hubs</span>
            </Link>
            <Link
              to="/scan"
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#09090B] hover:underline"
            >
              <QrCode className="w-3.5 h-3.5" />
              <span>Scan Another Site</span>
            </Link>
          </div>
        )}

        {!isAuthenticated && (
          <div className="bg-white p-4 rounded-2xl border border-[#E5E7EB] shadow-xs flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="text-xs">
              <strong className="text-[#09090B] block">Sign in to reserve a slot &amp; pay</strong>
              <span className="text-[#71717A]">After signing in or registering, you will return straight to this location.</span>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              <Button variant="outline" size="sm" icon={UserPlus} onClick={() => handleAuthRedirect('/register')}>
                Register
              </Button>
              <Button variant="primary" size="sm" icon={LogIn} onClick={() => handleAuthRedirect('/login')}>
                Log In
              </Button>
            </div>
          </div>
        )}

        <div className="bg-white p-6 sm:p-7 rounded-2xl border border-[#E5E7EB] shadow-xs space-y-5">
          <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4">
            <div>
              <div className="flex items-center gap-2 flex-wrap">
                <span className="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-[#F3F4F6] text-[#09090B]">
                  Scanned Location
                </span>
                {location.locality && (
                  <span className="px-2.5 py-0.5 rounded-full text-[11px] font-medium bg-[#F6F6F6] text-[#52525B] border border-[#E5E7EB]">
                    {location.locality}, Mysore
                  </span>
                )}
              </div>

              <h1 className="text-2xl sm:text-3xl font-extrabold text-[#09090B] mt-2.5">
                {location.name}
              </h1>

              <p className="text-xs sm:text-sm text-[#71717A] flex items-center gap-1.5 mt-1.5">
                <MapPin className="w-4 h-4 text-[#09090B] shrink-0" />
                <span>{location.address}</span>
              </p>
            </div>

            <div className="sm:text-right space-y-3 shrink-0">
              <div className="tabular-nums">
                <span className="text-2xl sm:text-3xl font-extrabold text-[#09090B]">
                  {formatCurrency(location.hourlyRate)}
                </span>
                <span className="text-xs text-[#71717A] font-medium"> / hour</span>
              </div>

              <div className="flex items-center gap-2">
                <a
                  href={mapsUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl text-xs font-semibold bg-[#F3F4F6] hover:bg-zinc-200 text-[#09090B] transition-colors"
                >
                  <Navigation className="w-3.5 h-3.5" />
                  <span>Directions</span>
                </a>

                <Button variant="primary" size="md" icon={CreditCard} onClick={() => handleBookSlot()}>
                  {!isAuthenticated
                    ? 'Log In & Pay'
                    : selectedSlot && selectedSlot.status === SLOT_STATUS.EMPTY
                    ? `Book ${selectedSlot.number}`
                    : 'Choose Slot & Pay'}
                </Button>
              </div>
            </div>
          </div>

          <CameraStatus camera={status?.camera || location.camera} onRecalibrate={refetch} />
        </div>

        <AvailabilitySummary
          emptyCount={emptyCount}
          occupiedCount={occupiedCount}
          uncertainCount={uncertainCount}
          totalSlots={totalSlots || location.slots?.length}
        />

        <SlotGrid
          slots={location.slots || []}
          selectedSlotId={selectedSlot?.id}
          onSelectSlot={(slot) => setSelectedSlot(slot)}
          onProceedWithSlot={(slot) => handleBookSlot(slot)}
        />
      </div>
    );
  };

  if (isAuthenticated) {
    return renderContent();
  }

  return (
    <div className="min-h-screen bg-[#F6F6F6] text-[#09090B]">
      <header className="sticky top-0 z-30 h-16 bg-white/95 backdrop-blur-md border-b border-[#E5E7EB] px-4 sm:px-6 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-white border border-[#E5E7EB] p-0.5 flex items-center justify-center">
            <img src={LOGO_PATH} alt="PRAKit" className="w-full h-full object-contain" />
          </div>
          <span className="font-extrabold text-base tracking-tight text-[#09090B]">PRAKit</span>
        </div>

        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" onClick={() => handleAuthRedirect('/register')}>
            Register
          </Button>
          <Button variant="primary" size="sm" onClick={() => handleAuthRedirect('/login')}>
            Log In
          </Button>
        </div>
      </header>

      <main className="max-w-5xl mx-auto px-4 sm:px-6 py-6">{renderContent()}</main>
    </div>
  );
}

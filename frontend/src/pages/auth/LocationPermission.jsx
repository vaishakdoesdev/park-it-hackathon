import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { reverseGeocode, DEFAULT_USER_LOCATION } from '../../utils/locationData';
import CascadingLocationPicker from '../../components/common/CascadingLocationPicker';
import Button from '../../components/common/Button';
import Loader from '../../components/common/Loader';
import { Navigation, Compass, AlertCircle, CheckCircle2 } from 'lucide-react';
import { LOGO_PATH } from '../../utils/constants';

export default function LocationPermission() {
  const { updateLocation, user } = useAuth();
  const navigate = useNavigate();

  const [detecting, setDetecting] = useState(false);
  const [showManual, setShowManual] = useState(false);
  const [manualLocation, setManualLocation] = useState(DEFAULT_USER_LOCATION);
  const [errorNotice, setErrorNotice] = useState('');

  const proceedToDriverProfile = (finalLocation) => {
    updateLocation(finalLocation);
    if (user?.onboardingComplete) {
      const redirectTarget = sessionStorage.getItem('parkit_post_auth_redirect');
      if (redirectTarget) {
        sessionStorage.removeItem('parkit_post_auth_redirect');
        navigate(redirectTarget, { replace: true });
      } else {
        navigate('/home', { replace: true });
      }
    } else {
      navigate('/onboarding/profile', { replace: true });
    }
  };

  const handleUseCurrentLocation = () => {
    if (!navigator.geolocation) {
      setErrorNotice('Geolocation is not supported by your browser. Please select your location manually below.');
      setShowManual(true);
      return;
    }

    setDetecting(true);
    setErrorNotice('');

    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        const { latitude, longitude } = pos.coords;
        try {
          const resolved = await reverseGeocode(latitude, longitude);
          proceedToDriverProfile({
            ...resolved,
            coordinates: { lat: latitude, lng: longitude },
            isDetected: true,
          });
        } catch (e) {
          proceedToDriverProfile({
            country: 'India',
            state: 'Karnataka',
            district: 'Mysore (Mysuru)',
            locality: 'Vijayanagar',
            coordinates: { lat: latitude, lng: longitude },
            isDetected: true,
          });
        } finally {
          setDetecting(false);
        }
      },
      () => {
        setDetecting(false);
        setErrorNotice('Location access was denied or timed out. Select your location manually below.');
        setShowManual(true);
      },
      { timeout: 10000, enableHighAccuracy: true }
    );
  };

  const handleManualConfirm = (confirmedLoc) => {
    proceedToDriverProfile({
      ...confirmedLoc,
      coordinates: confirmedLoc.coordinates || { lat: 12.3051, lng: 76.6554 },
      isDetected: false,
    });
  };

  return (
    <div className="min-h-screen bg-[#F6F6F6] text-[#09090B] flex flex-col justify-center items-center p-4 sm:p-6 transition-colors">
      <div className="max-w-lg w-full space-y-6">
        <div className="text-center">
          <div className="w-16 h-16 mx-auto flex items-center justify-center p-2 rounded-2xl bg-white border border-[#E5E7EB] shadow-xs overflow-hidden">
            <img src={LOGO_PATH} alt="PARKit Official Logo" className="w-full h-full object-contain" />
          </div>
        </div>

        <div className="bg-white p-6 sm:p-8 rounded-2xl border border-[#E5E7EB] shadow-sm space-y-6">
          <div className="text-center space-y-2">
            <div className="w-14 h-14 mx-auto rounded-full bg-[#F3F4F6] text-[#09090B] flex items-center justify-center">
              <Navigation className="w-6 h-6" />
            </div>

            <h2 className="text-xl sm:text-2xl font-extrabold text-[#09090B]">
              Where are you parking?
            </h2>
            <p className="text-xs text-[#71717A] max-w-sm mx-auto">
              PARKit locates overhead-camera monitored parking hubs in your neighborhood.
            </p>
          </div>

          {errorNotice && (
            <div className="p-3 rounded-xl bg-yellow-50 border border-yellow-300 text-xs text-yellow-900 flex items-start gap-2">
              <AlertCircle className="w-4 h-4 text-yellow-600 shrink-0 mt-0.5" />
              <span>{errorNotice}</span>
            </div>
          )}

          <div className="space-y-3">
            <Button
              type="button"
              variant="primary"
              size="lg"
              fullWidth
              disabled={detecting}
              onClick={handleUseCurrentLocation}
            >
              {detecting ? (
                <>
                  <Loader size="sm" text="" />
                  <span>Detecting GPS...</span>
                </>
              ) : (
                <>
                  <Navigation className="w-4 h-4" />
                  <span>Use Current Location</span>
                </>
              )}
            </Button>

            <button
              type="button"
              onClick={() => setShowManual(!showManual)}
              className="w-full text-center text-xs font-semibold text-[#09090B] hover:underline py-2 cursor-pointer"
            >
              {showManual ? 'Hide Manual Picker' : 'Enter Location Manually'}
            </button>
          </div>

          {showManual && (
            <div className="pt-4 border-t border-[#E5E7EB] space-y-4">
              <div className="flex items-center gap-2 text-xs font-bold text-[#09090B]">
                <Compass className="w-4 h-4" />
                <span>Select Location</span>
              </div>
              <CascadingLocationPicker
                value={manualLocation}
                onChange={setManualLocation}
                onConfirm={handleManualConfirm}
                showConfirmButton={true}
              />
            </div>
          )}

          <div className="pt-3 text-center text-[11px] text-[#71717A] flex items-center justify-center gap-1.5 border-t border-[#E5E7EB]">
            <CheckCircle2 className="w-3.5 h-3.5 text-[#16A34A] shrink-0" />
            <span>Live across 10 hubs in Mysuru.</span>
          </div>
        </div>
      </div>
    </div>
  );
}

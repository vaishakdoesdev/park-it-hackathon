import { useState } from 'react';
import { Menu, MapPin, ChevronDown, Download, Smartphone, Share2 } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { usePwa } from '../../context/PwaContext';
import NotificationBell from '../common/NotificationBell';
import ProfileDrawer from '../profile/ProfileDrawer';
import Modal from '../common/Modal';
import CascadingLocationPicker from '../common/CascadingLocationPicker';
import Button from '../common/Button';
import { LOGO_PATH, APP_NAME } from '../../utils/constants';
import { MYSORE_LOCALITIES } from '../../utils/locationData';

export default function Topbar({ onToggleSidebar }) {
  const { user, currentLocation, updateLocation } = useAuth();
  const { isInstalled, canInstall, promptInstall, showInstallHelp, setShowInstallHelp } = usePwa();
  const [isProfileOpen, setIsProfileOpen] = useState(false);
  const [isLocationModalOpen, setIsLocationModalOpen] = useState(false);
  const [tempLocation, setTempLocation] = useState(currentLocation);

  const handleSaveLocation = (e) => {
    e.preventDefault();
    const matchedLocality = MYSORE_LOCALITIES.find(
      (l) => l.name.toLowerCase() === tempLocation?.locality?.toLowerCase()
    );
    updateLocation({
      ...tempLocation,
      coordinates: matchedLocality?.coordinates || tempLocation?.coordinates,
      isDetected: false,
    });
    setIsLocationModalOpen(false);
  };

  return (
    <>
      <header className="sticky top-0 z-30 w-full h-16 bg-white/95 backdrop-blur-md border-b border-[#E5EAF1] px-4 sm:px-6 transition-colors flex items-center">
        <div className="flex items-center justify-between gap-3 max-w-7xl w-full mx-auto">
          {/* Left: Hamburger + PRAKit Wordmark */}
          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={onToggleSidebar}
              className="md:hidden p-2 -ml-1 rounded-full text-[#172B46] hover:bg-[#EAF3FF] transition-colors cursor-pointer"
              aria-label="Toggle navigation menu"
            >
              <Menu className="w-5 h-5" />
            </button>

            <div className="flex items-center gap-2 md:hidden">
              <div className="w-8 h-8 rounded-lg bg-[#EAF3FF] border border-[#D6E6FF] p-0.5 overflow-hidden flex items-center justify-center shrink-0">
                <img
                  src={LOGO_PATH}
                  alt={APP_NAME}
                  className="w-full h-full object-contain"
                />
              </div>
              <span className="font-extrabold text-base tracking-tight text-[#172B46]">
                {APP_NAME}
              </span>
            </div>
          </div>

          {/* Center: Operating Area Pill */}
          <button
            type="button"
            onClick={() => {
              setTempLocation(currentLocation);
              setIsLocationModalOpen(true);
            }}
            className="flex items-center gap-2 px-3.5 py-2 rounded-full bg-[#EAF3FF] hover:bg-[#D6E6FF] border border-[#D6E6FF] transition-all cursor-pointer max-w-[230px] sm:max-w-sm text-left"
            title="Click to change operating area"
          >
            <MapPin className="w-3.5 h-3.5 text-[#1769D2] shrink-0" />
            <span className="text-xs font-semibold text-[#172B46] truncate">
              {currentLocation?.locality ? `${currentLocation.locality}, ` : ''}
              {currentLocation?.district || 'Mysore'}
            </span>
            <ChevronDown className="w-3.5 h-3.5 text-[#526580] shrink-0" />
          </button>

          {/* Right: Install App, Notifications & Profile Trigger */}
          <div className="flex items-center gap-2 sm:gap-2.5">
            {!isInstalled && (
              <button
                type="button"
                onClick={promptInstall}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-[#1769D2] text-white hover:bg-[#1456A0] text-[11px] font-semibold transition-colors cursor-pointer"
                title={canInstall ? `Install ${APP_NAME}` : `How to install ${APP_NAME}`}
              >
                <Download className="w-3.5 h-3.5" />
                <span className="hidden sm:inline">{canInstall ? 'Install App' : 'Install'}</span>
              </button>
            )}
            <NotificationBell />

            <button
              type="button"
              onClick={() => setIsProfileOpen(true)}
              className="flex items-center gap-2 p-1 pr-1.5 sm:pr-3 rounded-full bg-[#EAF3FF] hover:bg-[#D6E6FF] transition-colors cursor-pointer"
              title="Open driver profile"
            >
              {user?.avatar ? (
                <img
                  src={user.avatar}
                  alt={user.name}
                  className="w-7 h-7 rounded-full object-cover border border-white"
                />
              ) : (
                <div className="w-7 h-7 rounded-full bg-[#1769D2] text-white font-bold text-xs flex items-center justify-center">
                  {user?.name?.charAt(0) || 'D'}
                </div>
              )}
              <span className="hidden md:inline text-xs font-semibold text-[#172B46] max-w-[110px] truncate">
                {user?.name || 'Profile'}
              </span>
            </button>
          </div>
        </div>
      </header>

      <ProfileDrawer
        isOpen={isProfileOpen}
        onClose={() => setIsProfileOpen(false)}
      />

      <Modal
        isOpen={isLocationModalOpen}
        onClose={() => setIsLocationModalOpen(false)}
        title="Select City & Locality"
      >
        <form onSubmit={handleSaveLocation} className="space-y-4 text-xs">
          <CascadingLocationPicker
            value={tempLocation}
            onChange={setTempLocation}
            includeLocality={true}
          />

          <div className="pt-3 flex justify-end gap-2 border-t border-[#E5E7EB]">
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => setIsLocationModalOpen(false)}
            >
              Cancel
            </Button>
            <Button type="submit" variant="primary" size="sm">
              Update Location
            </Button>
          </div>
        </form>
      </Modal>

      <Modal
        isOpen={showInstallHelp}
        onClose={() => setShowInstallHelp(false)}
        title={`Install ${APP_NAME} App`}
      >
        <div className="space-y-4 text-xs text-[#52525B]">
          <p className="leading-relaxed">
            Install {APP_NAME} on your phone or desktop for fast launch, home-screen icon, and offline access to your saved bookings and history.
          </p>

          <div className="p-3.5 rounded-xl bg-[#F6F6F6] border border-[#E5E7EB] space-y-1.5">
            <div className="flex items-center gap-2 font-bold text-[#09090B]">
              <Smartphone className="w-4 h-4" />
              <span>Android (Chrome / Edge)</span>
            </div>
            <p className="leading-relaxed">
              Open the browser menu (<strong>⋮</strong>) and tap <strong>Install app</strong> or <strong>Add to Home screen</strong>.
            </p>
          </div>

          <div className="p-3.5 rounded-xl bg-[#F6F6F6] border border-[#E5E7EB] space-y-1.5">
            <div className="flex items-center gap-2 font-bold text-[#09090B]">
              <Share2 className="w-4 h-4" />
              <span>iPhone / iPad (Safari)</span>
            </div>
            <p className="leading-relaxed">
              Tap the <strong>Share</strong> icon in Safari and select <strong>Add to Home Screen</strong>.
            </p>
          </div>

          <div className="flex justify-end pt-2 border-t border-[#E5E7EB]">
            <Button type="button" variant="primary" size="sm" onClick={() => setShowInstallHelp(false)}>
              Got it
            </Button>
          </div>
        </div>
      </Modal>
    </>
  );
}

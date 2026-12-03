import { useState, useRef } from 'react';
import { createPortal } from 'react-dom';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import Modal from '../common/Modal';
import Input from '../common/Input';
import Button from '../common/Button';
import CascadingLocationPicker from '../common/CascadingLocationPicker';
import {
  X,
  Camera,
  QrCode,
  MapPin,
  CreditCard,
  Clock,
  Bell,
  Shield,
  HelpCircle,
  Info,
  LogOut,
  ChevronRight,
  CheckCircle2,
  Edit2,
} from 'lucide-react';
import { APP_NAME, APP_TAGLINE, APP_IDENTIFIER } from '../../utils/constants';

export default function ProfileDrawer({ isOpen, onClose }) {
  const { user, currentLocation, updateProfile, updateLocation, logout } = useAuth();
  const navigate = useNavigate();
  const fileInputRef = useRef(null);

  const [isEditProfileOpen, setIsEditProfileOpen] = useState(false);
  const [isLocationModalOpen, setIsLocationModalOpen] = useState(false);
  const [isPaymentMethodsOpen, setIsPaymentMethodsOpen] = useState(false);
  const [isAboutModalOpen, setIsAboutModalOpen] = useState(false);

  const [name, setName] = useState(user?.name || '');
  const [phone, setPhone] = useState(user?.phone || '');
  const [email, setEmail] = useState(user?.email || '');
  const [tempLocation, setTempLocation] = useState(currentLocation);
  const [upiId, setUpiId] = useState(localStorage.getItem('parkit_user_upi') || 'driver@upi');
  const [upiSaved, setUpiSaved] = useState(false);

  if (!isOpen) return null;

  const handleAvatarChange = (e) => {
    const file = e.target.files?.[0];
    if (file) {
      const reader = new FileReader();
      reader.onloadend = () => {
        updateProfile({ avatar: reader.result });
      };
      reader.readAsDataURL(file);
    }
  };

  const handleSaveProfile = (e) => {
    e.preventDefault();
    updateProfile({ name, phone, email });
    setIsEditProfileOpen(false);
  };

  const handleSaveLocation = (e) => {
    e.preventDefault();
    updateLocation(tempLocation);
    setIsLocationModalOpen(false);
  };

  const handleSavePaymentMethod = (e) => {
    e.preventDefault();
    localStorage.setItem('parkit_user_upi', upiId);
    setUpiSaved(true);
    setTimeout(() => {
      setUpiSaved(false);
      setIsPaymentMethodsOpen(false);
    }, 1000);
  };

  const handleNavigate = (path) => {
    onClose();
    navigate(path);
  };

  const menuItems = [
    { icon: QrCode, title: 'Scan Location QR', desc: 'Scan parking site QR code', action: () => handleNavigate('/scan') },
    {
      icon: MapPin,
      title: 'Saved Location',
      desc: 'Change city or neighborhood',
      action: () => {
        setTempLocation(currentLocation);
        setIsLocationModalOpen(true);
      },
    },
    { icon: CreditCard, title: 'Payment Methods', desc: 'Manage UPI ID and cards', action: () => setIsPaymentMethodsOpen(true) },
    { icon: Clock, title: 'My Orders & History', desc: 'Past sessions and booking receipts', action: () => handleNavigate('/parking-history') },
    { icon: Bell, title: 'Notifications', desc: 'Slot & camera alert settings', action: () => handleNavigate('/settings') },
    { icon: Shield, title: 'Privacy & Security', desc: 'Password & vision data privacy', action: () => handleNavigate('/settings') },
    { icon: HelpCircle, title: 'Help & Support', desc: 'FAQs & driver support', action: () => handleNavigate('/support') },
    { icon: Info, title: 'About PARKit', desc: 'Version & architecture', action: () => setIsAboutModalOpen(true) },
  ];

  return createPortal(
    <div className="fixed inset-0 z-[100] overflow-hidden" role="dialog" aria-modal="true" aria-label="Driver Account">
      <div
        className="fixed inset-0 z-[90] bg-[#172B46]/40 backdrop-blur-xs transition-opacity"
        onClick={onClose}
        aria-hidden="true"
      />

      <div className="fixed inset-y-0 right-0 z-[100] max-w-full flex pl-8 sm:pl-10">
        <div className="w-screen max-w-sm h-full max-h-[100dvh] bg-white shadow-2xl flex flex-col animate-slide-in">
          {/* Header */}
          <div className="p-5 border-b border-[#D6E6FF] bg-[#EAF3FF] shrink-0">
            <div className="flex items-center justify-between pb-3">
              <span className="text-xs font-bold uppercase tracking-wider text-[#1769D2]">
                Driver Account
              </span>
              <button
                type="button"
                onClick={onClose}
                className="p-1.5 rounded-full text-[#526580] hover:text-[#172B46] hover:bg-white transition-colors cursor-pointer"
                aria-label="Close drawer"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="flex items-center gap-3.5 pt-1">
              <div className="relative">
                {user?.avatar ? (
                  <img
                    src={user.avatar}
                    alt={user.name}
                    className="w-14 h-14 rounded-full object-cover border border-[#D6E6FF]"
                  />
                ) : (
                  <div className="w-14 h-14 rounded-full bg-[#1769D2] text-white font-bold text-xl flex items-center justify-center">
                    {user?.name?.charAt(0) || 'D'}
                  </div>
                )}
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  className="absolute -bottom-1 -right-1 p-1.5 rounded-full bg-[#1769D2] text-white shadow-sm hover:bg-[#1456A0] transition-colors cursor-pointer"
                  title="Upload profile picture"
                >
                  <Camera className="w-3 h-3" />
                </button>
                <input
                  type="file"
                  ref={fileInputRef}
                  onChange={handleAvatarChange}
                  accept="image/*"
                  className="hidden"
                />
              </div>

              <div className="flex-1 min-w-0">
                <div className="flex items-center justify-between gap-1">
                  <h3 className="font-bold text-base text-[#172B46] truncate">
                    {user?.name || 'Driver User'}
                  </h3>
                  <button
                    type="button"
                    onClick={() => {
                      setName(user?.name || '');
                      setPhone(user?.phone || '');
                      setEmail(user?.email || '');
                      setIsEditProfileOpen(true);
                    }}
                    className="text-xs font-semibold text-[#1769D2] hover:underline flex items-center gap-1 cursor-pointer"
                  >
                    <Edit2 className="w-3 h-3" />
                    <span>Edit</span>
                  </button>
                </div>
                <p className="text-xs text-[#526580] truncate mt-0.5">
                  {user?.phone || '+91 98450 00000'}
                </p>
                <p className="text-[11px] text-[#526580] truncate">
                  {user?.email}
                </p>
              </div>
            </div>

            <button
              type="button"
              onClick={() => {
                setTempLocation(currentLocation);
                setIsLocationModalOpen(true);
              }}
              className="w-full mt-4 p-3 rounded-2xl bg-white border border-[#D6E6FF] hover:border-[#1769D2] transition-colors cursor-pointer flex items-center justify-between text-xs text-left"
            >
              <div className="flex items-center gap-2.5 truncate">
                <MapPin className="w-4 h-4 text-[#1769D2] shrink-0" />
                <div className="truncate">
                  <span className="text-[10px] text-[#526580] font-medium block leading-none">
                    {currentLocation?.isDetected ? 'GPS Detected' : 'Selected Area'}
                  </span>
                  <span className="font-semibold text-[#172B46] text-xs truncate block mt-0.5">
                    {currentLocation?.locality || 'Mysore City'}, {currentLocation?.district || 'Mysore'}
                  </span>
                </div>
              </div>
              <ChevronRight className="w-4 h-4 text-[#526580] shrink-0" />
            </button>
          </div>

          {/* Scrollable Menu Items */}
          <div className="flex-1 min-h-0 overflow-y-auto py-3 px-3 space-y-1">
            {menuItems.map((item) => {
              const Icon = item.icon;
              return (
                <button
                  key={item.title}
                  type="button"
                  onClick={item.action}
                  className="w-full flex items-center justify-between p-3 rounded-2xl hover:bg-[#EAF3FF] text-left transition-colors cursor-pointer"
                >
                  <div className="flex items-center gap-3">
                    <div className="p-2 rounded-xl bg-[#EAF3FF] text-[#1769D2]">
                      <Icon className="w-4 h-4" />
                    </div>
                    <div>
                      <h4 className="font-semibold text-xs text-[#172B46]">{item.title}</h4>
                      <p className="text-[11px] text-[#526580]">{item.desc}</p>
                    </div>
                  </div>
                  <ChevronRight className="w-4 h-4 text-[#94A3B8]" />
                </button>
              );
            })}
          </div>

          {/* Footer Logout */}
          <div className="p-4 border-t border-[#D6E6FF] bg-white shrink-0">
            <button
              type="button"
              onClick={() => {
                onClose();
                logout();
                navigate('/login');
              }}
              className="w-full py-2.5 px-4 rounded-full text-xs font-semibold text-red-600 hover:bg-red-50 border border-red-200 transition-colors cursor-pointer flex items-center justify-center gap-2"
            >
              <LogOut className="w-4 h-4" />
              <span>Log Out</span>
            </button>
          </div>
        </div>
      </div>

      {/* Edit Profile Modal */}
      <Modal
        isOpen={isEditProfileOpen}
        onClose={() => setIsEditProfileOpen(false)}
        title="Edit Profile"
      >
        <form onSubmit={handleSaveProfile} className="space-y-4 text-xs">
          <Input
            label="Full Name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Driver Name"
            required
          />
          <Input
            label="Mobile Number"
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            placeholder="+91 98450 00000"
            required
          />
          <Input
            label="Email Address"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="driver@example.com"
            required
          />
          <div className="pt-3 flex justify-end gap-2 border-t border-[#E5E7EB]">
            <Button type="button" variant="ghost" size="sm" onClick={() => setIsEditProfileOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" size="sm">
              Save Changes
            </Button>
          </div>
        </form>
      </Modal>

      {/* Change Location Modal */}
      <Modal
        isOpen={isLocationModalOpen}
        onClose={() => setIsLocationModalOpen(false)}
        title="Change Operating Region"
      >
        <form onSubmit={handleSaveLocation} className="space-y-4 text-xs">
          <CascadingLocationPicker
            value={tempLocation}
            onChange={setTempLocation}
            includeLocality={true}
          />
          <div className="pt-3 flex justify-end gap-2 border-t border-[#E5E7EB]">
            <Button type="button" variant="ghost" size="sm" onClick={() => setIsLocationModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" size="sm">
              Update Location
            </Button>
          </div>
        </form>
      </Modal>

      {/* Payment Methods Modal */}
      <Modal
        isOpen={isPaymentMethodsOpen}
        onClose={() => setIsPaymentMethodsOpen(false)}
        title="Manage Payment Methods"
      >
        <form onSubmit={handleSavePaymentMethod} className="space-y-4 text-xs">
          <p className="text-[#71717A]">
            Configure your preferred UPI Virtual Payment Address (VPA) for fast parking checkout.
          </p>
          <Input
            label="UPI ID / VPA (Google Pay / PhonePe / Paytm)"
            value={upiId}
            onChange={(e) => setUpiId(e.target.value)}
            placeholder="e.g. mobile@oksbi, username@upi"
            required
          />
          {upiSaved && (
            <div className="p-2.5 rounded-xl bg-emerald-50 text-emerald-800 font-semibold flex items-center gap-1.5 border border-emerald-200">
              <CheckCircle2 className="w-4 h-4 text-emerald-600" />
              <span>UPI Payment Method Saved!</span>
            </div>
          )}
          <div className="pt-3 flex justify-end gap-2 border-t border-[#E5E7EB]">
            <Button type="button" variant="ghost" size="sm" onClick={() => setIsPaymentMethodsOpen(false)}>
              Close
            </Button>
            <Button type="submit" variant="primary" size="sm">
              Save UPI ID
            </Button>
          </div>
        </form>
      </Modal>

      {/* About PARKit Modal */}
      <Modal
        isOpen={isAboutModalOpen}
        onClose={() => setIsAboutModalOpen(false)}
        title="About PARKit"
      >
        <div className="space-y-3 text-xs">
          <div className="p-3.5 rounded-xl bg-[#F6F6F6] border border-[#E5E7EB] space-y-2">
            <div className="flex justify-between">
              <span className="text-[#71717A]">Application</span>
              <strong className="text-[#172B46]">{APP_NAME} – Smart Parking</strong>
            </div>
            <div className="flex justify-between">
              <span className="text-[#71717A]">Tagline</span>
              <strong className="text-[#172B46]">{APP_TAGLINE}</strong>
            </div>
            <div className="flex justify-between">
              <span className="text-[#71717A]">Identifier</span>
              <strong className="font-mono text-[#172B46]">{APP_IDENTIFIER}</strong>
            </div>
            <div className="flex justify-between">
              <span className="text-[#71717A]">Version</span>
              <strong className="text-[#172B46]">v2.0.0 (Driver App)</strong>
            </div>
          </div>
          <p className="text-[#71717A] leading-relaxed text-[11px]">
            PARKit connects private parking hubs with drivers using automated computer vision telemetry across Mysuru.
          </p>
          <div className="pt-2 flex justify-end">
            <Button variant="primary" size="sm" onClick={() => setIsAboutModalOpen(false)}>
              Close
            </Button>
          </div>
        </div>
      </Modal>
    </div>,
    document.body
  );
}

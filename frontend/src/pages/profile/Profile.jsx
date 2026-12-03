import { useState, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import Button from '../../components/common/Button';
import Input from '../../components/common/Input';
import Modal from '../../components/common/Modal';
import CascadingLocationPicker from '../../components/common/CascadingLocationPicker';
import {
  Mail,
  Phone,
  QrCode,
  Edit2,
  LogOut,
  MapPin,
  Camera,
  CreditCard,
  Clock,
  ChevronRight,
} from 'lucide-react';
import { useNotification } from '../../context/NotificationContext';

export default function Profile() {
  const { user, currentLocation, updateProfile, updateLocation, logout, isSampleMode, sampleProfile } = useAuth();
  const { addToast } = useNotification();
  const navigate = useNavigate();
  const fileInputRef = useRef(null);

  const [isEditing, setIsEditing] = useState(false);
  const [isLocationModalOpen, setIsLocationModalOpen] = useState(false);
  const [formData, setFormData] = useState({
    name: user?.name || '',
    phone: user?.phone || '',
    email: user?.email || '',
  });
  const [tempLocation, setTempLocation] = useState(currentLocation);

  const handleAvatarChange = (e) => {
    const file = e.target.files?.[0];
    if (file) {
      const reader = new FileReader();
      reader.onloadend = () => {
        updateProfile({ avatar: reader.result });
        addToast('Profile photograph updated', 'success');
      };
      reader.readAsDataURL(file);
    }
  };

  const handleSave = (e) => {
    e.preventDefault();
    updateProfile(formData);
    setIsEditing(false);
    addToast('Profile updated successfully', 'success');
  };

  const handleSaveLocation = (e) => {
    e.preventDefault();
    updateLocation(tempLocation);
    setIsLocationModalOpen(false);
    addToast('Operating location updated', 'success');
  };

  return (
    <div className="max-w-3xl mx-auto space-y-6 animate-fade-in">
      <div className="bg-white p-6 sm:p-8 rounded-2xl border border-[#E5E7EB] shadow-xs space-y-6">
        <div className="flex flex-col sm:flex-row items-center sm:items-start gap-5 text-center sm:text-left">
          <div className="relative">
            {user?.avatar ? (
              <img
                src={user.avatar}
                alt={user.name}
                className="w-20 h-20 rounded-full object-cover border border-[#E5E7EB]"
              />
            ) : (
              <div className="w-20 h-20 rounded-full bg-[#1769D2] text-white text-2xl font-bold flex items-center justify-center">
                {user?.name?.charAt(0) || 'D'}
              </div>
            )}
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              className="absolute -bottom-1 -right-1 p-1.5 rounded-full bg-[#1769D2] text-white shadow-md hover:bg-zinc-800 transition-colors cursor-pointer"
              title="Upload profile picture"
            >
              <Camera className="w-4 h-4" />
            </button>
            <input
              type="file"
              ref={fileInputRef}
              onChange={handleAvatarChange}
              accept="image/*"
              className="hidden"
            />
          </div>

          <div className="flex-1 space-y-1.5">
            <div className="flex items-center justify-center sm:justify-start gap-2 flex-wrap">
              <h2 className="text-xl sm:text-2xl font-extrabold text-[#172B46]">
                {user?.name || 'Driver User'}
              </h2>
              {isSampleMode && (
                <span className="px-2.5 py-0.5 rounded-full text-[10px] font-semibold bg-[#F3F4F6] text-[#172B46]">
                  Demo ({sampleProfile?.name})
                </span>
              )}
            </div>

            <p className="text-xs text-[#71717A] flex items-center justify-center sm:justify-start gap-1.5">
              <Mail className="w-3.5 h-3.5 text-[#172B46]" />
              <span>{user?.email}</span>
            </p>
            <p className="text-xs text-[#71717A] flex items-center justify-center sm:justify-start gap-1.5">
              <Phone className="w-3.5 h-3.5 text-[#172B46]" />
              <span>{user?.phone || '+91 98450 00000'}</span>
            </p>
            <p className="text-xs text-[#172B46] font-semibold flex items-center justify-center sm:justify-start gap-1.5 mt-1">
              <MapPin className="w-3.5 h-3.5" />
              <span>
                {currentLocation?.locality ? `${currentLocation.locality}, ` : ''}
                {currentLocation?.district || 'Mysore'}, {currentLocation?.state || 'Karnataka'}
              </span>
            </p>
          </div>

          <Button
            variant="outline"
            size="sm"
            icon={Edit2}
            onClick={() => {
              setFormData({
                name: user?.name || '',
                phone: user?.phone || '',
                email: user?.email || '',
              });
              setIsEditing(true);
            }}
          >
            Edit Profile
          </Button>
        </div>

        {/* Quick Actions */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-4 border-t border-[#E5E7EB]">
          <button
            type="button"
            onClick={() => navigate('/scan')}
            className="p-4 rounded-xl bg-[#F6F6F6] hover:bg-[#F3F4F6] border border-[#E5E7EB] hover:border-black transition-all cursor-pointer flex items-center justify-between text-left"
          >
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-xl bg-white text-[#172B46] border border-[#E5E7EB]">
                <QrCode className="w-4 h-4" />
              </div>
              <div>
                <h4 className="font-bold text-xs text-[#172B46]">Scan Location QR</h4>
                <p className="text-[11px] text-[#71717A]">Scan parking site QR code</p>
              </div>
            </div>
            <ChevronRight className="w-4 h-4 text-[#A1A1AA]" />
          </button>

          <button
            type="button"
            onClick={() => {
              setTempLocation(currentLocation);
              setIsLocationModalOpen(true);
            }}
            className="p-4 rounded-xl bg-[#F6F6F6] hover:bg-[#F3F4F6] border border-[#E5E7EB] hover:border-black transition-all cursor-pointer flex items-center justify-between text-left"
          >
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-xl bg-white text-[#172B46] border border-[#E5E7EB]">
                <MapPin className="w-4 h-4" />
              </div>
              <div>
                <h4 className="font-bold text-xs text-[#172B46]">Saved Location</h4>
                <p className="text-[11px] text-[#71717A]">Change city or locality</p>
              </div>
            </div>
            <ChevronRight className="w-4 h-4 text-[#A1A1AA]" />
          </button>

          <button
            type="button"
            onClick={() => navigate('/parking-history')}
            className="p-4 rounded-xl bg-[#F6F6F6] hover:bg-[#F3F4F6] border border-[#E5E7EB] hover:border-black transition-all cursor-pointer flex items-center justify-between text-left"
          >
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-xl bg-white text-[#172B46] border border-[#E5E7EB]">
                <Clock className="w-4 h-4" />
              </div>
              <div>
                <h4 className="font-bold text-xs text-[#172B46]">My Orders &amp; History</h4>
                <p className="text-[11px] text-[#71717A]">QR passes &amp; receipts</p>
              </div>
            </div>
            <ChevronRight className="w-4 h-4 text-[#A1A1AA]" />
          </button>

          <button
            type="button"
            onClick={() => navigate('/payments')}
            className="p-4 rounded-xl bg-[#F6F6F6] hover:bg-[#F3F4F6] border border-[#E5E7EB] hover:border-black transition-all cursor-pointer flex items-center justify-between text-left"
          >
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-xl bg-white text-[#172B46] border border-[#E5E7EB]">
                <CreditCard className="w-4 h-4" />
              </div>
              <div>
                <h4 className="font-bold text-xs text-[#172B46]">Payments</h4>
                <p className="text-[11px] text-[#71717A]">Transaction logs</p>
              </div>
            </div>
            <ChevronRight className="w-4 h-4 text-[#A1A1AA]" />
          </button>
        </div>

        <div className="pt-3 flex justify-between items-center border-t border-[#E5E7EB]">
          <span className="text-xs text-[#71717A]">
            Signed in as <strong className="text-[#172B46]">{user?.name}</strong>
          </span>

          <Button variant="danger" size="sm" icon={LogOut} onClick={logout}>
            Log Out
          </Button>
        </div>
      </div>

      <Modal isOpen={isEditing} onClose={() => setIsEditing(false)} title="Edit Driver Profile">
        <form onSubmit={handleSave} className="space-y-4 text-xs">
          <Input
            label="Full Name"
            value={formData.name}
            onChange={(e) => setFormData({ ...formData, name: e.target.value })}
            placeholder="Driver Name"
            required
          />
          <Input
            label="Mobile Number"
            value={formData.phone}
            onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
            placeholder="+91 98450 00000"
            required
          />
          <Input
            label="Email Address"
            type="email"
            value={formData.email}
            onChange={(e) => setFormData({ ...formData, email: e.target.value })}
            placeholder="driver@example.com"
            required
          />
          <div className="flex justify-end gap-2 pt-3 border-t border-[#E5E7EB]">
            <Button type="button" variant="ghost" size="sm" onClick={() => setIsEditing(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" size="sm">
              Save Changes
            </Button>
          </div>
        </form>
      </Modal>

      <Modal isOpen={isLocationModalOpen} onClose={() => setIsLocationModalOpen(false)} title="Select Operating Location">
        <form onSubmit={handleSaveLocation} className="space-y-4 text-xs">
          <CascadingLocationPicker value={tempLocation} onChange={setTempLocation} includeLocality={true} />
          <div className="flex justify-end gap-2 pt-3 border-t border-[#E5E7EB]">
            <Button type="button" variant="ghost" size="sm" onClick={() => setIsLocationModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" size="sm">
              Confirm Location
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

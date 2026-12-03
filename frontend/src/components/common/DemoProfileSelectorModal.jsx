import { useState } from 'react';
import Modal from './Modal';
import Button from './Button';
import { useAuth, FIVE_DEMO_DRIVERS } from '../../context/AuthContext';
import { Car, MapPin, Check, ShieldAlert } from 'lucide-react';

export default function DemoProfileSelectorModal({ isOpen, onClose }) {
  const { loadSampleProfile, sampleProfile } = useAuth();
  const [selectedId, setSelectedId] = useState(
    sampleProfile?.id || FIVE_DEMO_DRIVERS[0].id
  );

  const handleSelectAndLoad = () => {
    loadSampleProfile(selectedId);
    onClose();
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title="Select Demo Driver Profile"
    >
      <div className="space-y-4 text-xs">
        <p className="text-xs text-[#71717A] leading-relaxed">
          Choose one of five Mysore driver profiles to populate nearby parking hubs, sessions, and INR receipts.
        </p>

        <div className="space-y-2">
          {FIVE_DEMO_DRIVERS.map((profile, index) => {
            const isSelected = selectedId === profile.id;
            return (
              <div
                key={profile.id}
                onClick={() => setSelectedId(profile.id)}
                className={`p-3.5 rounded-xl border transition-all cursor-pointer flex items-center justify-between gap-3 ${
                  isSelected
                    ? 'border-black bg-[#F6F6F6] ring-1 ring-black'
                    : 'border-[#E5E7EB] bg-white hover:border-[#D4D4D8]'
                }`}
              >
                <div className="flex items-center gap-3 min-w-0">
                  <div className="relative shrink-0">
                    <img
                      src={profile.avatar}
                      alt={profile.name}
                      className="w-10 h-10 rounded-full object-cover border border-[#E5E7EB]"
                    />
                    <span className="absolute -top-1 -left-1 w-4 h-4 rounded-full bg-[#1769D2] text-white text-[9px] font-bold flex items-center justify-center">
                      {index + 1}
                    </span>
                  </div>

                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <h5 className="font-bold text-sm text-[#172B46]">
                        {profile.name}
                      </h5>
                      <span className="px-1.5 py-0.5 rounded-md text-[9px] font-semibold bg-[#F3F4F6] text-[#52525B] uppercase tracking-wider">
                        Demo
                      </span>
                    </div>

                    <div className="flex flex-wrap items-center gap-x-3 gap-y-0.5 text-[11px] text-[#71717A] mt-0.5">
                      <span>{profile.email}</span>
                      <span className="flex items-center gap-1">
                        <MapPin className="w-3 h-3" />
                        <span>{profile.location.locality}, Mysuru</span>
                      </span>
                    </div>
                  </div>
                </div>

                <div className="shrink-0">
                  {isSelected ? (
                    <div className="w-5 h-5 rounded-full bg-[#1769D2] text-white flex items-center justify-center">
                      <Check className="w-3 h-3" />
                    </div>
                  ) : (
                    <div className="w-5 h-5 rounded-full border border-[#D4D4D8]" />
                  )}
                </div>
              </div>
            );
          })}
        </div>

        <div className="flex items-center gap-1.5 text-[11px] text-[#71717A] pt-1">
          <ShieldAlert className="w-3.5 h-3.5 text-[#52525B] shrink-0" />
          <span>Demo records remain isolated from production accounts.</span>
        </div>

        <div className="pt-3 flex justify-end gap-2 border-t border-[#E5E7EB]">
          <Button variant="ghost" size="sm" onClick={onClose}>
            Cancel
          </Button>
          <Button variant="primary" size="sm" onClick={handleSelectAndLoad}>
            Load Selected Profile
          </Button>
        </div>
      </div>
    </Modal>
  );
}

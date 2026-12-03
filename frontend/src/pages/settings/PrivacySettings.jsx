import { useState } from 'react';
import Input from '../../components/common/Input';
import Button from '../../components/common/Button';
import { ShieldCheck, Lock } from 'lucide-react';
import { useNotification } from '../../context/NotificationContext';

export default function PrivacySettings() {
  const { addToast } = useNotification();
  const [oldPassword, setOldPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');

  const handlePasswordChange = (e) => {
    e.preventDefault();
    if (newPassword !== confirmPassword) {
      addToast('New passwords do not match', 'error');
      return;
    }
    addToast('Password updated', 'success');
    setOldPassword('');
    setNewPassword('');
    setConfirmPassword('');
  };

  return (
    <div className="space-y-6">
      <div>
        <h3 className="text-base font-bold text-[#09090B]">Security &amp; Privacy</h3>
        <p className="text-xs text-[#71717A] mt-0.5">
          Manage your password and view camera vision data privacy guarantees.
        </p>
      </div>

      <form onSubmit={handlePasswordChange} className="bg-[#F6F6F6] p-5 rounded-2xl border border-[#E5E7EB] space-y-4">
        <h4 className="font-bold text-xs text-[#09090B] uppercase tracking-wider flex items-center gap-2">
          <Lock className="w-4 h-4" />
          Change Password
        </h4>

        <Input
          label="Current Password"
          type="password"
          value={oldPassword}
          onChange={(e) => setOldPassword(e.target.value)}
          placeholder="••••••••"
          required
        />

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <Input
            label="New Password"
            type="password"
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
            placeholder="••••••••"
            required
          />
          <Input
            label="Confirm New Password"
            type="password"
            value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)}
            placeholder="••••••••"
            required
          />
        </div>

        <div className="flex justify-end pt-1">
          <Button type="submit" variant="primary" size="sm">
            Update Password
          </Button>
        </div>
      </form>

      <div className="p-4 rounded-xl bg-[#F6F6F6] border border-[#E5E7EB] space-y-1.5 text-xs">
        <div className="flex items-center gap-2 text-[#09090B] font-bold">
          <ShieldCheck className="w-4 h-4" />
          <span>PARKit Data Privacy</span>
        </div>
        <p className="text-[#71717A] leading-relaxed">
          Overhead computer vision feeds strictly compute slot occupancy coordinates. Card numbers are never stored on frontend instances.
        </p>
      </div>
    </div>
  );
}

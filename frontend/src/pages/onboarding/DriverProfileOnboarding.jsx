import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import Input from '../../components/common/Input';
import Button from '../../components/common/Button';
import { User, Phone, Mail, ShieldCheck, ArrowRight } from 'lucide-react';
import { LOGO_PATH } from '../../utils/constants';

export default function DriverProfileOnboarding() {
  const { user, updateProfile } = useAuth();
  const navigate = useNavigate();

  const initialName = user?.name && !/^\d+$/.test(user.name) && user.name !== 'Driver' ? user.name : '';
  const initialPhone = user?.phone && user.phone !== '+91 98000 00000' ? user.phone : '';

  const [name, setName] = useState(initialName);
  const [phone, setPhone] = useState(initialPhone);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!name.trim()) {
      setError('Please enter your full name.');
      return;
    }
    if (!phone.trim()) {
      setError('Please enter a valid mobile number.');
      return;
    }

    setLoading(true);
    setError('');

    try {
      updateProfile({
        name: name.trim(),
        phone: phone.trim(),
        onboardingComplete: true,
      });
      const redirectTarget = sessionStorage.getItem('parkit_post_auth_redirect');
      if (redirectTarget) {
        sessionStorage.removeItem('parkit_post_auth_redirect');
        navigate(redirectTarget, { replace: true });
      } else {
        navigate('/home', { replace: true });
      }
    } catch (err) {
      setError('Failed to update driver profile. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F6F6F6] text-[#09090B] flex flex-col justify-center items-center p-4 sm:p-6 transition-colors">
      <div className="max-w-md w-full space-y-6">
        <div className="text-center space-y-2">
          <div className="w-16 h-16 mx-auto flex items-center justify-center p-2 rounded-2xl bg-white border border-[#E5E7EB] shadow-xs overflow-hidden">
            <img src={LOGO_PATH} alt="PRAKit Official Logo" className="w-full h-full object-contain" />
          </div>
          <span className="inline-block px-3 py-1 rounded-full bg-white text-[#09090B] border border-[#E5E7EB] text-xs font-semibold">
            Step 2 of 2 · Driver Details
          </span>
        </div>

        <div className="bg-white p-6 sm:p-8 rounded-2xl border border-[#E5E7EB] shadow-sm space-y-5">
          <div className="text-center space-y-1">
            <h2 className="text-xl sm:text-2xl font-extrabold text-[#09090B]">
              Tell us your name
            </h2>
            <p className="text-xs text-[#71717A]">
              Used on your parking bookings and INR receipts.
            </p>
          </div>

          {error && (
            <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-xs text-red-700 font-medium">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <Input
              label="Driver Full Name"
              name="name"
              type="text"
              placeholder="e.g. Anusha Rao"
              value={name}
              onChange={(e) => {
                setName(e.target.value);
                if (error) setError('');
              }}
              icon={User}
              required
            />

            <Input
              label="Mobile Number"
              name="phone"
              type="tel"
              placeholder="+91 98450 12345"
              value={phone}
              onChange={(e) => {
                setPhone(e.target.value);
                if (error) setError('');
              }}
              icon={Phone}
              required
            />

            <div className="space-y-1.5">
              <label className="block text-xs font-semibold text-[#09090B]">
                Registered Email
              </label>
              <div className="relative">
                <div className="absolute inset-y-0 left-0 pl-3.5 flex items-center pointer-events-none text-[#71717A]">
                  <Mail className="w-4 h-4" />
                </div>
                <input
                  type="email"
                  value={user?.email || 'driver@parkit.in'}
                  readOnly
                  disabled
                  className="w-full pl-10 pr-4 py-2.5 rounded-xl text-xs bg-[#F3F4F6] border border-[#E5E7EB] text-[#71717A] cursor-not-allowed"
                />
              </div>
            </div>

            <div className="pt-2">
              <Button type="submit" variant="primary" size="lg" fullWidth disabled={loading}>
                <span>Continue to Parking</span>
                <ArrowRight className="w-4 h-4" />
              </Button>
            </div>
          </form>

          <div className="pt-3 border-t border-[#E5E7EB] flex items-center justify-center gap-1.5 text-[11px] text-[#71717A]">
            <ShieldCheck className="w-3.5 h-3.5 text-[#16A34A]" />
            <span>Profile saved securely.</span>
          </div>
        </div>
      </div>
    </div>
  );
}

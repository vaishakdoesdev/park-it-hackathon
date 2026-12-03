import { useState, useEffect } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import Input from '../../components/common/Input';
import Button from '../../components/common/Button';
import CascadingLocationPicker from '../../components/common/CascadingLocationPicker';
import { Mail, Lock, User, Phone, AlertCircle } from 'lucide-react';
import { LOGO_PATH } from '../../utils/constants';
import { DEFAULT_USER_LOCATION } from '../../utils/locationData';

export default function Register() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  useEffect(() => {
    const fromPath = location.state?.from?.pathname;
    if (fromPath) {
      sessionStorage.setItem('parkit_post_auth_redirect', fromPath + (location.state?.from?.search || ''));
    }
  }, [location.state]);

  const [formData, setFormData] = useState({
    name: '',
    email: '',
    phone: '',
    password: '',
    confirmPassword: '',
    location: DEFAULT_USER_LOCATION,
  });

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData((prev) => ({ ...prev, [name]: value }));
  };

  const handleLocationChange = (loc) => {
    setFormData((prev) => ({ ...prev, location: loc }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');

    if (!formData.name.trim() || !formData.email.trim() || !formData.phone.trim() || !formData.password) {
      setError('Please fill in all required fields.');
      return;
    }
    if (formData.password.length < 6) {
      setError('Password must be at least 6 characters.');
      return;
    }
    if (formData.password !== formData.confirmPassword) {
      setError('Passwords do not match.');
      return;
    }

    setLoading(true);
    try {
      await register({
        name: formData.name,
        email: formData.email,
        phone: formData.phone,
        location: formData.location,
      });
      navigate('/location-permission', { replace: true });
    } catch (err) {
      setError('Failed to create account. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F6F6F6] text-[#09090B] flex flex-col justify-center items-center p-4 sm:p-6 transition-colors">
      <div className="max-w-xl w-full space-y-6">
        <div className="text-center space-y-2">
          <div className="w-16 h-16 mx-auto flex items-center justify-center p-2 rounded-2xl bg-white border border-[#E5E7EB] shadow-xs overflow-hidden">
            <img src={LOGO_PATH} alt="PARKit Official Logo" className="w-full h-full object-contain" />
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-[#09090B]">
            Create Driver Account
          </h1>
          <p className="text-xs sm:text-sm text-[#71717A]">
            Register to discover parking spaces and manage sessions
          </p>
        </div>

        <div className="bg-white p-6 sm:p-8 rounded-2xl border border-[#E5E7EB] shadow-sm space-y-5">
          {error && (
            <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-xs text-red-700 font-medium flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              <Input
                label="Full Name"
                name="name"
                type="text"
                placeholder="e.g. Ramesh Kumar"
                value={formData.name}
                onChange={handleChange}
                icon={User}
                required
              />
              <Input
                label="Mobile Number"
                name="phone"
                type="tel"
                placeholder="+91 98450 00000"
                value={formData.phone}
                onChange={handleChange}
                icon={Phone}
                required
              />
            </div>

            <Input
              label="Email Address"
              name="email"
              type="email"
              placeholder="ramesh@example.com"
              value={formData.email}
              onChange={handleChange}
              icon={Mail}
              required
            />

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              <Input
                label="Password"
                name="password"
                type="password"
                placeholder="••••••••"
                value={formData.password}
                onChange={handleChange}
                icon={Lock}
                required
              />
              <Input
                label="Confirm Password"
                name="confirmPassword"
                type="password"
                placeholder="••••••••"
                value={formData.confirmPassword}
                onChange={handleChange}
                icon={Lock}
                required
              />
            </div>

            <div className="pt-2 border-t border-[#E5E7EB]">
              <CascadingLocationPicker
                value={formData.location}
                onChange={handleLocationChange}
                includeLocality={true}
              />
            </div>

            <Button type="submit" variant="primary" size="lg" loading={loading} className="w-full mt-2">
              Register &amp; Continue
            </Button>
          </form>
        </div>

        <p className="text-center text-xs text-[#71717A]">
          Already have an account?{' '}
          <Link to="/login" className="text-[#09090B] font-bold hover:underline">
            Sign In
          </Link>
        </p>
      </div>
    </div>
  );
}

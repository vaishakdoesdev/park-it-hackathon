import React, { useState } from 'react';
import { useOwner } from '../context/OwnerContext';

export default function LoginPage() {
  const { login } = useOwner();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (!username.trim() || !password) {
      setError('Please enter your admin username and password.');
      return;
    }

    setSubmitting(true);
    try {
      await login(username.trim(), password);
    } catch (err) {
      setError(err.message || 'Invalid admin username or password.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-paper dark:bg-midnight flex items-center justify-center p-4">
      <div className="w-full max-w-[420px] bg-white dark:bg-darkCard border border-borderLight dark:border-darkBorder rounded-card p-8">
        <div className="flex flex-col items-center text-center mb-8">
          <div className="h-20 w-20 rounded-xl overflow-hidden bg-paper mb-4 flex items-center justify-center">
            <img
              src="/parkit-logo.jpg"
              alt="PARKit official logo"
              className="h-full w-full object-contain scale-[1.12]"
            />
          </div>
          <h1 className="font-heading font-extrabold text-[26px] leading-[32px] text-navy dark:text-white">
            PARKit Admin Portal
          </h1>
          <p className="text-sm text-textSoft dark:text-darkTextSoft mt-1">
            Find your spot. Skip the search.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4" noValidate>
          <div>
            <label
              htmlFor="admin-username"
              className="block text-[13px] font-semibold text-midnight dark:text-white mb-1.5"
            >
              Admin username
            </label>
            <input
              id="admin-username"
              type="text"
              autoComplete="username"
              required
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="admin"
              className="w-full h-11 px-3.5 rounded-button bg-soft dark:bg-darkSoft border border-borderLight dark:border-darkBorder text-sm text-midnight dark:text-white placeholder:text-textFaint"
            />
          </div>

          <div>
            <label
              htmlFor="admin-password"
              className="block text-[13px] font-semibold text-midnight dark:text-white mb-1.5"
            >
              Password
            </label>
            <input
              id="admin-password"
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="w-full h-11 px-3.5 rounded-button bg-soft dark:bg-darkSoft border border-borderLight dark:border-darkBorder text-sm text-midnight dark:text-white placeholder:text-textFaint"
            />
          </div>

          {error && (
            <div
              role="alert"
              className="p-3 rounded-xl bg-error-fill border border-error/40 text-xs font-medium text-error"
            >
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="w-full h-11 rounded-button bg-navy hover:bg-midnight text-white font-heading font-semibold text-sm transition-colors duration-150 disabled:opacity-50 mt-2"
          >
            {submitting ? 'Logging in…' : 'Log in'}
          </button>
        </form>
      </div>
    </div>
  );
}

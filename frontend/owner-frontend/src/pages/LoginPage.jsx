import React, { useState } from 'react';
import { useOwner } from '../context/OwnerContext';

export default function LoginPage() {
  const { login } = useOwner();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  // Forgot password state
  const [forgotMode, setForgotMode] = useState(false);
  const [resetEmail, setResetEmail] = useState('');
  const [resetSent, setResetSent] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (!email.trim() || !password) {
      setError('Please enter your email address and password.');
      return;
    }

    setSubmitting(true);
    try {
      await login(email.trim(), password);
    } catch (err) {
      setError(err.message || 'Unable to log in. Please check your credentials.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleForgotSubmit = (e) => {
    e.preventDefault();
    setError('');
    if (!resetEmail.trim()) {
      setError('Please enter your email address.');
      return;
    }
    setResetSent(true);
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
            PARKit Owner Portal
          </h1>
          <p className="text-sm text-textSoft dark:text-darkTextSoft mt-1">
            Find your spot. Skip the search.
          </p>
        </div>

        {forgotMode ? (
          <form onSubmit={handleForgotSubmit} className="space-y-4" noValidate>
            <div>
              <h2 className="font-heading font-bold text-base text-midnight dark:text-white">
                Reset your password
              </h2>
              <p className="text-xs text-textSoft dark:text-darkTextSoft mt-1">
                Enter your registered email address and we will send you a password reset link.
              </p>
            </div>

            <div>
              <label
                htmlFor="reset-email"
                className="block text-[13px] font-semibold text-midnight dark:text-white mb-1.5"
              >
                Email address
              </label>
              <input
                id="reset-email"
                type="email"
                autoComplete="email"
                required
                value={resetEmail}
                onChange={(e) => {
                  setResetEmail(e.target.value);
                  setResetSent(false);
                }}
                placeholder="owner@facility.com"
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

            {resetSent && (
              <div
                role="status"
                className="p-3 rounded-xl bg-success-fill border border-success/40 text-xs font-medium text-success"
              >
                If an account exists for {resetEmail}, a password reset link has been sent.
              </div>
            )}

            <button
              type="submit"
              className="w-full h-11 rounded-button bg-navy hover:bg-midnight text-white font-heading font-semibold text-sm transition-colors duration-150"
            >
              Send reset link
            </button>

            <button
              type="button"
              onClick={() => {
                setForgotMode(false);
                setError('');
                setResetSent(false);
              }}
              className="w-full text-center text-xs font-semibold text-signal hover:underline pt-1"
            >
              Back to log in
            </button>
          </form>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-4" noValidate>
            <div>
              <label
                htmlFor="owner-email"
                className="block text-[13px] font-semibold text-midnight dark:text-white mb-1.5"
              >
                Email address
              </label>
              <input
                id="owner-email"
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="owner@facility.com"
                className="w-full h-11 px-3.5 rounded-button bg-soft dark:bg-darkSoft border border-borderLight dark:border-darkBorder text-sm text-midnight dark:text-white placeholder:text-textFaint"
              />
            </div>

            <div>
              <div className="flex items-center justify-between mb-1.5">
                <label
                  htmlFor="owner-password"
                  className="block text-[13px] font-semibold text-midnight dark:text-white"
                >
                  Password
                </label>
                <button
                  type="button"
                  onClick={() => {
                    setForgotMode(true);
                    setResetEmail(email);
                    setError('');
                    setResetSent(false);
                  }}
                  className="text-xs font-semibold text-signal hover:underline"
                >
                  Forgot password?
                </button>
              </div>
              <input
                id="owner-password"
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
        )}
      </div>
    </div>
  );
}

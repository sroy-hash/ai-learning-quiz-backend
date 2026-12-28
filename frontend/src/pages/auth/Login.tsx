import React, { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { AuthLayout } from '@/layouts/AuthLayout';
import { Icon } from '@/components/common/Icon';
import { useAuth } from '@/context/AuthContext';
import { useToast } from '@/context/ToastContext';
import { LIVE } from '@/config';
import { auth, errorText } from '@/services/apiClient';

export function Login() {
  const { login } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from ?? '/';

  const [email, setEmail] = useState(LIVE ? '' : 'sana@meridian.io');
  const [password, setPassword] = useState(LIVE ? '' : 'password123');
  const [showPw, setShowPw] = useState(false);
  const [error, setError] = useState('');
  const [forgotMode, setForgotMode] = useState(false);
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (busy) return;
    if (forgotMode) {
      if (!email.includes('@')) {
        setError('Enter a valid work email address.');
        return;
      }
      setError('');
      if (LIVE) {
        setBusy(true);
        try {
          await auth.forgotPassword(email.trim());
        } catch (err) {
          setError(errorText(err));
          return;
        } finally {
          setBusy(false);
        }
        showToast('If an account exists for this address, a reset link is on its way.', 'success');
        setForgotMode(false);
        return;
      }
      showToast(`Password reset instructions sent to ${email}.`, 'success');
      setForgotMode(false);
      return;
    }

    setBusy(true);
    const res = await login(email, password);
    setBusy(false);
    if (!res.ok) {
      setError(res.error ?? 'Unable to log in.');
      return;
    }
    setError('');
    if (res.redirectTo === '/platform') {
      navigate('/platform', { replace: true });
      return;
    }
    navigate(
      from === '/login' || from === '/signup' || from === '/platform' ? '/' : from,
      { replace: true }
    );
  };

  return (
    <AuthLayout backLabel="Back to Main page" backTo="/welcome" watermark>
      <section className="w-full bg-surface-container-lowest/85 backdrop-blur-[2px] border border-outline-variant rounded-md p-gutter-lg sm:p-gutter-xl flex flex-col gap-gutter-lg shadow-sm">
        <header className="flex flex-col gap-gutter-xs">
          <h1 className="font-headline text-headline-lg text-on-surface text-balance">
            {forgotMode ? 'Reset your password' : 'Welcome back'}
          </h1>
          <p className="font-body text-body-md text-on-surface-variant text-pretty">
            {forgotMode
              ? 'Enter your work email and we will send password reset instructions.'
              : 'Log in to access your courses, quizzes, and AI tutor.'}
          </p>
        </header>

        {error && (
          <div
            role="alert"
            className="rounded bg-error-container text-on-error-container p-gutter-md flex items-start gap-gutter-sm"
          >
            <Icon name="error" className="text-title-md shrink-0" />
            <p className="font-body text-body-sm">{error}</p>
          </div>
        )}

        <form onSubmit={handleSubmit} className="flex flex-col gap-gutter-md" noValidate>
          <div className="flex flex-col gap-gutter-xs">
            <label htmlFor="login-email" className="font-label text-label-md text-on-surface">
              Work email
            </label>
            <input
              id="login-email"
              name="email"
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@company.com"
              className="w-full rounded border border-outline-variant bg-surface/75 text-on-surface px-gutter-md py-gutter-sm font-body text-body-md placeholder:text-on-surface-variant focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none"
            />
          </div>

          {!forgotMode && (
            <div className="flex flex-col gap-gutter-xs">
              <div className="flex items-center justify-between gap-gutter-sm">
                <label htmlFor="login-password" className="font-label text-label-md text-on-surface">
                  Password
                </label>
                <button
                  type="button"
                  onClick={() => setForgotMode(true)}
                  className="font-label text-label-sm text-primary hover:underline cursor-pointer"
                >
                  Forgot password?
                </button>
              </div>
              <div className="relative">
                <input
                  id="login-password"
                  name="password"
                  type={showPw ? 'text' : 'password'}
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full rounded border border-outline-variant bg-surface/75 text-on-surface pl-gutter-md pr-10 py-gutter-sm font-body text-body-md focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none"
                />
                <button
                  type="button"
                  onClick={() => setShowPw((s) => !s)}
                  aria-label={showPw ? 'Hide password' : 'Show password'}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 text-on-surface-variant hover:text-on-surface cursor-pointer"
                >
                  <Icon name={showPw ? 'visibility_off' : 'visibility'} className="text-[20px]" />
                </button>
              </div>
            </div>
          )}

          <button
            type="submit"
            disabled={busy}
            className="w-full rounded bg-primary text-on-primary py-2.5 px-gutter-md font-label text-label-lg hover:bg-on-primary-container cursor-pointer shadow-sm"
          >
            {busy ? 'Please wait…' : forgotMode ? 'Send reset link' : 'Log in'}
          </button>

          {forgotMode && (
            <button
              type="button"
              onClick={() => setForgotMode(false)}
              className="font-label text-label-md text-on-surface-variant hover:text-primary cursor-pointer"
            >
              Back to log in
            </button>
          )}
        </form>

        <p className="text-center font-body text-body-sm text-on-surface-variant">
          New to Meridian Learn?{' '}
          {LIVE ? (
            'Ask your administrator for an invitation.'
          ) : (
            <Link to="/signup" className="font-label text-primary hover:underline">
              Create an account
            </Link>
          )}
        </p>
      </section>
    </AuthLayout>
  );
}

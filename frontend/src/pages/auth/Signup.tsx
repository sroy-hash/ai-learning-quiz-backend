import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { AuthLayout } from '@/layouts/AuthLayout';
import { Icon } from '@/components/common/Icon';
import { useAuth } from '@/context/AuthContext';

export function Signup() {
  const { signup } = useAuth();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await signup(fullName, email, password);
    if (!res.ok) {
      setError(res.error ?? 'Unable to create account.');
      return;
    }
    setError('');
    navigate('/', { replace: true });
  };

  return (
    <AuthLayout backLabel="Back to Main page" backTo="/welcome" watermark>
      <section className="w-full bg-surface-container-lowest/85 backdrop-blur-[2px] border border-outline-variant rounded-md p-gutter-lg sm:p-gutter-xl flex flex-col gap-gutter-lg shadow-sm">
        <header className="flex flex-col gap-gutter-xs">
          <h1 className="font-headline text-headline-lg text-on-surface">Create your account</h1>
          <p className="font-body text-body-md text-on-surface-variant">
            Start learning, teaching, or managing your training workspace in seconds.
          </p>
        </header>

        {error && (
          <div role="alert" className="rounded bg-error-container text-on-error-container p-gutter-md flex items-start gap-2">
            <Icon name="error" className="text-title-md shrink-0" />
            <p className="font-body text-body-sm">{error}</p>
          </div>
        )}

        <form onSubmit={handleSubmit} className="flex flex-col gap-gutter-md" noValidate>
          <div className="flex flex-col gap-1">
            <label htmlFor="signup-name" className="font-label text-label-md text-on-surface">Full name</label>
            <input
              id="signup-name"
              name="fullName"
              type="text"
              required
              autoComplete="name"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="Priya Sharma"
              className="w-full rounded border border-outline-variant bg-surface/75 px-gutter-md py-gutter-sm font-body text-body-md focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none"
            />
          </div>

          <div className="flex flex-col gap-1">
            <label htmlFor="signup-email" className="font-label text-label-md text-on-surface">Work email</label>
            <input
              id="signup-email"
              name="email"
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="priya@company.com"
              className="w-full rounded border border-outline-variant bg-surface/75 px-gutter-md py-gutter-sm font-body text-body-md focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none"
            />
          </div>

          <div className="flex flex-col gap-1">
            <label htmlFor="signup-password" className="font-label text-label-md text-on-surface">
              Password (8+ characters)
            </label>
            <input
              id="signup-password"
              name="password"
              type="password"
              required
              autoComplete="new-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full rounded border border-outline-variant bg-surface/75 px-gutter-md py-gutter-sm font-body text-body-md focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none"
            />
          </div>

          <button
            type="submit"
            className="w-full rounded bg-primary text-on-primary py-2.5 px-gutter-md font-label text-label-lg hover:bg-on-primary-container cursor-pointer shadow-sm"
          >
            Create account
          </button>
        </form>

        <p className="text-center font-body text-body-sm text-on-surface-variant">
          Already have an account?{' '}
          <Link to="/login" className="font-label text-primary hover:underline">Log in</Link>
        </p>
      </section>
    </AuthLayout>
  );
}

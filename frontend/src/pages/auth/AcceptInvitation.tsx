import React, { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { AuthLayout } from '@/layouts/AuthLayout';
import { Icon } from '@/components/common/Icon';
import { useAppData } from '@/context/AppDataContext';
import { useAuth } from '@/context/AuthContext';
import { LIVE, MIN_PASSWORD } from '@/config';

export function AcceptInvitation() {
  const { token = 'inv-demo-learner-2026' } = useParams();
  const { data } = useAppData();
  const { acceptInvite } = useAuth();
  const navigate = useNavigate();

  const invite = data.invitations.find((i) => i.token === token);
  const [fullName, setFullName] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    const res = await acceptInvite(token, fullName, password);
    setBusy(false);
    if (!res.ok) {
      setError(res.error ?? 'Could not accept invitation.');
      return;
    }
    setError('');
    navigate('/', { replace: true });
  };

  return (
    <AuthLayout backLabel="Back to Login" backTo="/login" watermark>
      <section className="w-full bg-surface-container-lowest/85 backdrop-blur-[2px] border border-outline-variant rounded-md p-gutter-lg sm:p-gutter-xl flex flex-col gap-gutter-lg shadow-sm">
        <header className="flex flex-col gap-2">
          <span className="inline-flex items-center gap-1.5 self-start px-2.5 py-0.5 rounded-full bg-secondary-container text-on-secondary-container font-label text-label-sm">
            <Icon name="mail" className="text-[14px]" />
            Workspace Invitation
          </span>
          <h1 className="font-headline text-headline-md text-on-surface">
            Join {LIVE ? 'Meridian Learn' : invite?.orgName ?? 'Nisum Consulting Pvt Ltd'}
          </h1>
          <p className="font-body text-body-md text-on-surface-variant">
            {LIVE
              ? 'Enter your name and choose a password to accept your invitation.'
              : invite
              ? `You were invited by ${invite.invitedBy} to join as a ${invite.role} (${invite.email}).`
              : `Invitation token "${token}" — enter your details to join as a demo learner.`}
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
            <label htmlFor="invite-name" className="font-label text-label-md text-on-surface">Full name</label>
            <input
              id="invite-name"
              name="fullName"
              type="text"
              required
              autoComplete="name"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="Your full name"
              className="w-full rounded border border-outline-variant bg-surface/75 px-gutter-md py-gutter-sm font-body text-body-md focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none"
            />
          </div>

          <div className="flex flex-col gap-1">
            <label htmlFor="invite-password" className="font-label text-label-md text-on-surface">
              Create password ({MIN_PASSWORD}+ characters)
            </label>
            <input
              id="invite-password"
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
            disabled={busy}
            className="w-full rounded bg-primary text-on-primary py-2.5 px-gutter-md font-label text-label-lg hover:bg-on-primary-container cursor-pointer shadow-sm"
          >
            Accept invitation &amp; enter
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

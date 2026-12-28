import React, { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Icon } from '@/components/common/Icon';
import { useAppData } from '@/context/AppDataContext';
import { useAuth } from '@/context/AuthContext';
import type { UserRole } from '@/types';

export function TeamInvitations() {
  const {
    orgMembers,
    orgInvitations,
    updateMemberRole,
    createInvitation,
    deleteInvitation,
    isReadOnly,
  } = useAppData();
  const { currentUser } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const activeTab = searchParams.get('tab') === 'invitations' ? 'invitations' : 'members';

  const [email, setEmail] = useState('');
  const [inviteRole, setInviteRole] = useState<UserRole>('learner');

  const handleInvite = (e: React.FormEvent) => {
    e.preventDefault();
    if (isReadOnly || !email.trim() || !email.includes('@')) return;
    createInvitation(email, inviteRole, currentUser?.name ?? 'Admin');
    setEmail('');
  };

  return (
    <div className="meridian-enter max-w-[1400px] mx-auto px-4 sm:px-6 lg:px-8 py-6 md:py-8 flex flex-col gap-6">
      <section className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-headline text-headline-md md:text-headline-lg text-on-surface">
            Team &amp; Invitations
          </h1>
          <p className="font-body text-body-md text-on-surface-variant">
            Manage organisation members, role permissions, and pending workspace invitations.
          </p>
        </div>
        <div className="inline-flex rounded-md border border-outline-variant bg-surface-container-lowest p-1 gap-1">
          <button
            type="button"
            onClick={() => setSearchParams({})}
            className={`px-3.5 py-1.5 rounded font-label text-label-md cursor-pointer ${
              activeTab === 'members'
                ? 'bg-primary text-on-primary'
                : 'text-on-surface-variant hover:text-on-surface'
            }`}
          >
            Members ({orgMembers.length})
          </button>
          <button
            type="button"
            onClick={() => setSearchParams({ tab: 'invitations' })}
            className={`px-3.5 py-1.5 rounded font-label text-label-md cursor-pointer ${
              activeTab === 'invitations'
                ? 'bg-primary text-on-primary'
                : 'text-on-surface-variant hover:text-on-surface'
            }`}
          >
            Invitations ({orgInvitations.length})
          </button>
        </div>
      </section>

      {activeTab === 'members' ? (
        <section className="bg-surface-container-lowest border border-outline-variant rounded-md overflow-hidden shadow-sm">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[640px] text-left border-collapse">
              <thead>
                <tr className="bg-surface-container-low border-b border-outline-variant font-label text-label-sm text-on-surface-variant">
                  <th className="px-5 py-3">Member</th>
                  <th className="px-5 py-3">Email</th>
                  <th className="px-5 py-3">Role</th>
                  <th className="px-5 py-3">Courses</th>
                  <th className="px-5 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-outline-variant">
                {orgMembers.length === 0 ? (
                  <tr>
                    <td
                      colSpan={5}
                      className="px-5 py-10 text-center font-body text-body-md text-on-surface-variant"
                    >
                      No members in this organisation yet.
                    </td>
                  </tr>
                ) : (
                  orgMembers.map((m) => (
                    <tr key={m.id} className="hover:bg-surface-container-low/40">
                      <td className="px-5 py-3.5">
                        <div className="flex items-center gap-2.5">
                          <span className="w-8 h-8 rounded-full bg-primary-container text-on-primary-container font-label text-label-sm flex items-center justify-center shrink-0">
                            {m.initials}
                          </span>
                          <div>
                            <p className="font-label text-label-md text-on-surface">{m.name}</p>
                            <p className="font-body text-[11px] text-on-surface-variant">
                              Joined {m.joinedAt}
                            </p>
                          </div>
                        </div>
                      </td>
                      <td className="px-5 py-3.5 font-body text-body-sm text-on-surface-variant">
                        {m.email}
                      </td>
                      <td className="px-5 py-3.5">
                        <select
                          id={`member-role-${m.id}`}
                          name={`memberRole-${m.id}`}
                          value={m.orgRole}
                          disabled={isReadOnly}
                          aria-label={`Role for ${m.name}`}
                          onChange={(e) => updateMemberRole(m.id, e.target.value as UserRole)}
                          className="rounded border border-outline-variant bg-surface px-2.5 py-1 font-label text-label-sm text-on-surface focus:border-primary focus:outline-none disabled:opacity-60"
                        >
                          <option value="admin">Admin</option>
                          <option value="trainer">Trainer</option>
                          <option value="learner">Learner</option>
                        </select>
                      </td>
                      <td className="px-5 py-3.5 font-body text-body-sm text-on-surface tabular-nums">
                        {m.enrolledCourseIds.length}
                      </td>
                      <td className="px-5 py-3.5">
                        <span
                          className={`px-2 py-0.5 rounded-full font-label text-[11px] ${
                            m.accountStatus === 'Inactive'
                              ? 'bg-error-container text-on-error-container'
                              : 'bg-success-container text-on-success-container'
                          }`}
                        >
                          {m.accountStatus ?? m.status}
                        </span>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </section>
      ) : (
        <div className="flex flex-col gap-5">
          <section className="bg-surface-container-lowest border border-outline-variant rounded-md p-5 shadow-sm">
            <h2 className="font-title text-title-md text-on-surface mb-3">Send New Invitation</h2>
            <form onSubmit={handleInvite} className="grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
              <div className="md:col-span-6 flex flex-col gap-1">
                <label htmlFor="invite-email" className="font-label text-label-sm text-on-surface-variant">
                  Work email
                </label>
                <input
                  id="invite-email"
                  name="inviteEmail"
                  type="email"
                  required
                  autoComplete="email"
                  disabled={isReadOnly}
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="colleague@company.com"
                  className="rounded border border-outline-variant bg-surface px-3 py-2 font-body text-body-md focus:border-primary focus:outline-none disabled:opacity-60"
                />
              </div>
              <div className="md:col-span-3 flex flex-col gap-1">
                <label htmlFor="invite-role" className="font-label text-label-sm text-on-surface-variant">
                  Role
                </label>
                <select
                  id="invite-role"
                  name="inviteRole"
                  disabled={isReadOnly}
                  value={inviteRole}
                  onChange={(e) => setInviteRole(e.target.value as UserRole)}
                  className="rounded border border-outline-variant bg-surface px-3 py-2 font-body text-body-md focus:border-primary focus:outline-none disabled:opacity-60"
                >
                  <option value="learner">Learner</option>
                  <option value="trainer">Trainer</option>
                  <option value="admin">Admin</option>
                </select>
              </div>
              <div className="md:col-span-3">
                <button
                  type="submit"
                  disabled={isReadOnly}
                  className="w-full inline-flex items-center justify-center gap-1.5 rounded bg-primary text-on-primary px-4 py-2.5 font-label text-label-md hover:bg-on-primary-container cursor-pointer"
                >
                  <Icon name="send" className="text-[18px]" />
                  Send Invite
                </button>
              </div>
            </form>
          </section>

          <section className="bg-surface-container-lowest border border-outline-variant rounded-md overflow-hidden shadow-sm">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[640px] text-left border-collapse">
                <thead>
                  <tr className="bg-surface-container-low border-b border-outline-variant font-label text-label-sm text-on-surface-variant">
                    <th className="px-5 py-3">Email</th>
                    <th className="px-5 py-3">Role</th>
                    <th className="px-5 py-3">Invited By</th>
                    <th className="px-5 py-3">Status</th>
                    <th className="px-5 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-outline-variant">
                  {orgInvitations.length === 0 ? (
                    <tr>
                      <td
                        colSpan={5}
                        className="px-5 py-10 text-center font-body text-body-md text-on-surface-variant"
                      >
                        No invitations sent in this organisation yet.
                      </td>
                    </tr>
                  ) : (
                    orgInvitations.map((inv) => (
                      <tr key={inv.id} className="hover:bg-surface-container-low/40">
                        <td className="px-5 py-3.5">
                          <p className="font-label text-label-md text-on-surface">{inv.email}</p>
                          <p className="font-mono text-[11px] text-on-surface-variant">{inv.token}</p>
                        </td>
                        <td className="px-5 py-3.5 font-body text-body-sm capitalize text-on-surface">
                          {inv.role}
                        </td>
                        <td className="px-5 py-3.5 font-body text-body-sm text-on-surface-variant">
                          {inv.invitedBy}
                        </td>
                        <td className="px-5 py-3.5">
                          <span
                            className={`px-2 py-0.5 rounded-full font-label text-[11px] ${
                              inv.status === 'Accepted'
                                ? 'bg-success-container text-on-success-container'
                                : 'bg-warning-container text-on-warning-container'
                            }`}
                          >
                            {inv.status}
                          </span>
                        </td>
                        <td className="px-5 py-3.5 text-right">
                          <div className="inline-flex items-center gap-3">
                            <Link
                              to={`/invite/${inv.token}`}
                              className="font-label text-label-sm text-primary hover:underline"
                            >
                              Preview Link
                            </Link>
                            <button
                              type="button"
                              disabled={isReadOnly}
                              onClick={() => deleteInvitation(inv.id)}
                              className="font-label text-label-sm text-error hover:underline cursor-pointer disabled:opacity-50"
                            >
                              Revoke
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      )}
    </div>
  );
}

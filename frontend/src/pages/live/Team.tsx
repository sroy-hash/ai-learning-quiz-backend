import { useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Copy, Send } from 'lucide-react';
import { Alert } from '@/components/common/States';
import { useAppData } from '@/context/AppDataContext';
import { useLive } from '@/context/LiveContext';
import { useToast } from '@/context/ToastContext';
import { api, errorText } from '@/services/apiClient';
import type { UserRole } from '@/types';
import { BAD, CARD, GOOD, HEADING, INPUT, LABEL, PAGE, PRIMARY, SECONDARY, SUBTLE, WAIT } from './ui';

export function LiveTeam() {
  const { orgMembers, orgInvitations } = useAppData();
  const { user, reload } = useLive();
  const { showToast } = useToast();
  const [params, setParams] = useSearchParams();
  const tab = params.get('tab') === 'invitations' ? 'invitations' : 'members';
  const isSuper = user?.role === 'super_admin';

  const [search, setSearch] = useState('');
  const [email, setEmail] = useState('');
  const [role, setRole] = useState<UserRole>('learner');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [many, setMany] = useState<string | null>(null);
  const [link, setLink] = useState<{ title: string; note: string; url: string } | null>(null);

  const act = async (action: () => Promise<unknown>, done?: string) => {
    setBusy(true);
    setError('');
    try {
      await action();
      if (done) showToast(done, 'success');
    } catch (err) {
      setError(errorText(err));
    }
    await reload();
    setBusy(false);
  };

  const invite = (e: React.FormEvent) => {
    e.preventDefault();
    const address = email.trim();
    void act(async () => {
      const made = await api.post<{ invite_token: string; email_sent: boolean; email_error: string | null }>('/invitations', { email: address, role });
      setEmail('');
      if (made.email_sent) return showToast(`Invitation sent to ${address}.`, 'success');
      setLink({
        title: `Invitation for ${address}`,
        note: `No email was sent (${made.email_error ?? 'unknown reason'}), so please pass this link on yourself. It is shown only once.`,
        url: `${window.location.origin}/invite/${made.invite_token}`,
      });
    });
  };

  interface Made { invite_token: string; email_sent: boolean; email_error: string | null }
  const inviteLink = (made: Made) => `${window.location.origin}/invite/${made.invite_token}`;

  const inviteMany = (e: React.FormEvent) => {
    e.preventDefault();
    const addresses = [...new Set((many ?? '').split(/[\s,;]+/).map((a) => a.trim().toLowerCase()).filter(Boolean))];
    void act(async () => {
      const failed: string[] = [];
      const links: string[] = [];
      let sent = 0;
      for (const address of addresses) {
        try {
          const made = await api.post<Made>('/invitations', { email: address, role });
          if (made.email_sent) sent += 1;
          else links.push(`${address}  ${inviteLink(made)}`);
        } catch (err) {
          failed.push(`${address}: ${errorText(err)}`);
        }
      }
      // What did not work stays in the box, so it can be corrected and sent again.
      setMany(failed.length ? failed.map((f) => f.split(': ')[0]).join('\n') : null);
      if (sent) showToast(`${sent} invitation(s) sent.`, 'success');
      if (links.length) {
        setLink({ title: `${links.length} invitation link(s)`, note: 'No email was sent, so please pass these links on yourself. They are shown only once.', url: links.join('\n') });
      }
      if (failed.length) throw new Error(failed.join(' '));
    });
  };

  const resend = (invitation: { id: string; email: string }) => act(async () => {
    const made = await api.post<Made>(`/invitations/${invitation.id}/resend`);
    if (made.email_sent) return showToast(`Invitation sent again to ${invitation.email}.`, 'success');
    setLink({
      title: `New invitation link for ${invitation.email}`,
      note: `No email was sent (${made.email_error ?? 'unknown reason'}), so please pass this link on yourself. The old link no longer works.`,
      url: inviteLink(made),
    });
  });

  const words = search.trim().toLowerCase();
  const members = orgMembers.filter((m) => `${m.name} ${m.email}`.toLowerCase().includes(words));
  const cell = 'px-5 py-3.5 font-body text-body-sm text-on-surface-variant';
  const textButton = 'font-label text-label-sm hover:underline cursor-pointer disabled:opacity-50';

  return (
    <div className={PAGE}>
      <section className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className={HEADING}>Team &amp; Invitations</h1>
          <p className={SUBTLE}>Members, their roles, and invitations that are still open.</p>
        </div>
        <div className="inline-flex rounded-md border border-outline-variant bg-surface-container-lowest p-1 gap-1">
          {(['members', 'invitations'] as const).map((t) => (
            <button key={t} type="button" aria-pressed={tab === t} onClick={() => setParams(t === 'members' ? {} : { tab: t })}
              className={`px-3.5 py-1.5 rounded font-label text-label-md cursor-pointer ${tab === t ? 'bg-primary text-on-primary' : 'text-on-surface-variant hover:text-on-surface'}`}>
              {t === 'members' ? `Members (${orgMembers.length})` : `Invitations (${orgInvitations.length})`}
            </button>
          ))}
        </div>
      </section>

      {error && <Alert>{error}</Alert>}
      {link && (
        <section className={`${CARD} !border-primary flex flex-col gap-2`}>
          <h2 className="font-title text-title-md text-on-surface">{link.title}</h2>
          <p className={SUBTLE}>{link.note}</p>
          <div className="flex items-start gap-2">
            {link.url.includes('\n')
              ? <textarea readOnly aria-label="Links" rows={5} className={`${INPUT} font-mono text-mono-sm`} value={link.url} onFocus={(e) => e.target.select()} />
              : <input readOnly aria-label="Link" className={`${INPUT} font-mono text-mono-sm`} value={link.url} onFocus={(e) => e.target.select()} />}
            <button type="button" className={SECONDARY} onClick={() => void navigator.clipboard.writeText(link.url).then(() => showToast('Link copied.', 'success'), () => showToast('Please copy the link by hand.', 'warning'))}><Copy className="w-4 h-4" /> Copy</button>
            <button type="button" className={SECONDARY} onClick={() => setLink(null)}>Done</button>
          </div>
        </section>
      )}

      {tab === 'members' ? (
        <>
          <input type="search" aria-label="Search members" placeholder="Search by name or email…" className={`${INPUT} max-w-md`} value={search} onChange={(e) => setSearch(e.target.value)} />
          <section className={`${CARD} !p-0 overflow-x-auto`}>
            <table className="w-full min-w-[720px] text-left border-collapse">
              <thead>
                <tr className="bg-surface-container-low border-b border-outline-variant font-label text-label-sm text-on-surface-variant">
                  {['Member', 'Role', 'Joined', 'Status'].map((h) => <th key={h} className="px-5 py-3">{h}</th>)}
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-outline-variant">
                {members.map((m) => {
                  // The server applies the same rules; this only hides what would be refused.
                  const mayChange = m.id !== user?.id && m.status === 'Active' && (isSuper || m.orgRole !== 'admin');
                  return (
                    <tr key={m.id}>
                      <td className="px-5 py-3.5">
                        <p className="font-label text-label-md text-on-surface">{m.name}</p>
                        <p className="font-body text-[12px] text-on-surface-variant">{m.email}</p>
                      </td>
                      <td className={cell}>
                        {mayChange && !m.is_superadmin ? (
                          <select aria-label={`Role for ${m.name}`} disabled={busy} value={m.orgRole} className="rounded border border-outline-variant bg-surface px-2.5 py-1 font-label text-label-sm text-on-surface"
                            onChange={(e) => void act(() => api.patch(`/users/${m.id}/role`, { role: e.target.value }), `Role of ${m.name} changed.`)}>
                            {isSuper && <option value="admin">Admin</option>}
                            <option value="trainer">Trainer</option>
                            <option value="learner">Learner</option>
                          </select>
                        ) : m.is_superadmin ? 'Super Admin' : m.orgRole.charAt(0).toUpperCase() + m.orgRole.slice(1)}
                      </td>
                      <td className={cell}>{m.joinedAt}</td>
                      <td className="px-5 py-3.5"><span className={m.status === 'Active' ? GOOD : BAD}>{m.status}</span></td>
                      <td className="px-5 py-3.5 text-right whitespace-nowrap">
                        {mayChange && (
                          <>
                            <button type="button" disabled={busy} className={`${textButton} text-primary mr-3`}
                              onClick={() => void act(async () => {
                                const reset = await api.post<{ reset_token: string }>(`/users/${m.id}/password-reset`);
                                setLink({ title: `Password reset for ${m.name}`, note: 'Pass this link on to them. It is shown only once.', url: `${window.location.origin}/reset-password/${reset.reset_token}` });
                              })}>
                              Reset password
                            </button>
                            <button type="button" disabled={busy} className={`${textButton} text-error`}
                              onClick={() => window.confirm(`Deactivate ${m.name}? They are signed out and can no longer log in.`) && void act(() => api.delete(`/users/${m.id}`), `${m.name} was deactivated.`)}>
                              Deactivate
                            </button>
                          </>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </section>
        </>
      ) : (
        <>
          <form onSubmit={invite} className={`${CARD} grid grid-cols-1 md:grid-cols-12 gap-3 items-end`}>
            <div className="md:col-span-6 flex flex-col gap-1">
              <label htmlFor="invite-email" className={LABEL}>Work email</label>
              <input id="invite-email" type="email" required className={INPUT} value={email} onChange={(e) => setEmail(e.target.value)} placeholder="colleague@company.com" />
            </div>
            <div className="md:col-span-3 flex flex-col gap-1">
              <label htmlFor="invite-role" className={LABEL}>Role</label>
              <select id="invite-role" className={INPUT} value={role} onChange={(e) => setRole(e.target.value as UserRole)}>
                <option value="learner">Learner</option><option value="trainer">Trainer</option>
                {isSuper && <option value="admin">Admin</option>}
              </select>
            </div>
            <button type="submit" disabled={busy} className={`${PRIMARY} md:col-span-3 h-[42px]`}><Send className="w-4 h-4" /> Send Invite</button>
            <button type="button" aria-expanded={many !== null} className="md:col-span-12 justify-self-start font-label text-label-sm text-primary hover:underline cursor-pointer" onClick={() => setMany(many === null ? '' : null)}>{many === null ? 'Invite several people at once' : 'Close the list'}</button>
          </form>
          {many !== null && (
            <form onSubmit={inviteMany} className={`${CARD} flex flex-col gap-2`}>
              <label htmlFor="invite-many" className={LABEL}>Email addresses, separated by spaces, commas or new lines. Everyone gets the role chosen above.</label>
              <textarea id="invite-many" rows={5} required className={INPUT} value={many} onChange={(e) => setMany(e.target.value)} />
              <button type="submit" disabled={busy || !many.trim()} className={`${PRIMARY} self-end`}><Send className="w-4 h-4" /> Send all</button>
            </form>
          )}
          <section className={`${CARD} !p-0 overflow-x-auto`}>
            <table className="w-full min-w-[600px] text-left border-collapse">
              <thead>
                <tr className="bg-surface-container-low border-b border-outline-variant font-label text-label-sm text-on-surface-variant">
                  {['Email', 'Role', 'Invited by', 'Date', 'Status'].map((h) => <th key={h} className="px-5 py-3">{h}</th>)}
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-outline-variant">
                {orgInvitations.length === 0 && <tr><td colSpan={6} className={`px-5 py-10 text-center ${SUBTLE}`}>No invitations yet.</td></tr>}
                {orgInvitations.map((i) => (
                  <tr key={i.id}>
                    <td className="px-5 py-3.5 font-label text-label-md text-on-surface">{i.email}</td>
                    <td className={`${cell} capitalize`}>{i.role}</td>
                    <td className={cell}>{i.invitedBy}</td>
                    <td className={cell}>{i.createdAt}</td>
                    <td className="px-5 py-3.5"><span className={i.status === 'Accepted' ? GOOD : WAIT}>{i.status}</span></td>
                    <td className="px-5 py-3.5 text-right">
                      {i.status === 'Pending' && (isSuper || i.role !== 'admin') && (
                        <>
                        <button type="button" disabled={busy} className={`${textButton} text-primary mr-3`} onClick={() => void resend(i)}>Send again</button>
                        <button type="button" disabled={busy} className={`${textButton} text-error`} onClick={() => window.confirm(`Take back the invitation for ${i.email}?`) && void act(() => api.delete(`/invitations/${i.id}`), 'Invitation taken back.')}>Revoke</button>
                        </>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        </>
      )}
    </div>
  );
}

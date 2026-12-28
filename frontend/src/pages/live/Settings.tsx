import { useState } from 'react';
import { Alert } from '@/components/common/States';
import { useAuth } from '@/context/AuthContext';
import { useLive } from '@/context/LiveContext';
import { useToast } from '@/context/ToastContext';
import { api, auth, errorText, type ApiUser } from '@/services/apiClient';
import { CARD, HEADING, INPUT, LABEL, PAGE, PRIMARY, SUBTLE } from './ui';

export function LiveSettings() {
  const { currentUser } = useAuth();
  const { setUser } = useLive();
  const { showToast } = useToast();
  const [name, setName] = useState(currentUser?.name ?? '');
  const [oldPassword, setOldPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [repeat, setRepeat] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<{ form: 'name' | 'password'; text: string } | null>(null);

  const run = async (form: 'name' | 'password', action: () => Promise<void>) => {
    setBusy(true);
    setError(null);
    try {
      await action();
    } catch (err) {
      setError({ form, text: errorText(err) });
    }
    setBusy(false);
  };

  return (
    <div className={`${PAGE} !max-w-2xl`}>
      <header><h1 className={HEADING}>Settings</h1><p className={SUBTLE}>{currentUser?.email}</p></header>
      <form className={`${CARD} flex flex-col gap-3`} onSubmit={(e) => {
        e.preventDefault();
        void run('name', async () => {
          setUser((await api.patch<{ user: ApiUser }>('/auth/me', { name: name.trim() })).user);
          showToast('Name saved.', 'success');
        });
      }}>
        <label htmlFor="full-name" className={LABEL}>Full name</label>
        <input id="full-name" required minLength={2} maxLength={150} autoComplete="name" className={INPUT} value={name} onChange={(e) => setName(e.target.value)} />
        {error?.form === 'name' && <Alert>{error.text}</Alert>}
        <button type="submit" disabled={busy} className={`${PRIMARY} self-end`}>Save name</button>
      </form>
      <form className={`${CARD} flex flex-col gap-3`} onSubmit={(e) => {
        e.preventDefault();
        if (newPassword !== repeat) return setError({ form: 'password', text: 'The two new passwords are different.' });
        void run('password', async () => {
          await auth.changePassword(oldPassword, newPassword);
          setOldPassword('');
          setNewPassword('');
          setRepeat('');
          showToast('Password changed. Other devices are signed out.', 'success');
        });
      }}>
        <h2 className="font-title text-title-md text-on-surface">Change password</h2>
        <label htmlFor="old-password" className={LABEL}>Current password</label>
        <input id="old-password" type="password" required autoComplete="current-password" className={INPUT} value={oldPassword} onChange={(e) => setOldPassword(e.target.value)} />
        <label htmlFor="new-password" className={LABEL}>New password (10+ characters)</label>
        <input id="new-password" type="password" required minLength={10} maxLength={128} autoComplete="new-password" className={INPUT} value={newPassword} onChange={(e) => setNewPassword(e.target.value)} />
        <label htmlFor="repeat-password" className={LABEL}>New password again</label>
        <input id="repeat-password" type="password" required autoComplete="new-password" className={INPUT} value={repeat} onChange={(e) => setRepeat(e.target.value)} />
        {error?.form === 'password' && <Alert>{error.text}</Alert>}
        <button type="submit" disabled={busy} className={`${PRIMARY} self-end`}>Change password</button>
      </form>
    </div>
  );
}

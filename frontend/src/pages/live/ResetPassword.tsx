import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { AuthLayout } from '@/layouts/AuthLayout';
import { Alert } from '@/components/common/States';
import { useToast } from '@/context/ToastContext';
import { auth, errorText } from '@/services/apiClient';
import { HEADING, INPUT, LABEL, PRIMARY, SUBTLE } from './ui';

/** Opened from the link in the password reset email. */
export function ResetPassword() {
  const { token = '' } = useParams();
  const navigate = useNavigate();
  const { showToast } = useToast();
  const [password, setPassword] = useState('');
  const [repeat, setRepeat] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (password.length < 10) return setError('Password must be at least 10 characters long.');
    if (password !== repeat) return setError('The two passwords are different.');
    setBusy(true);
    setError('');
    try {
      await auth.resetPassword(token, password);
      showToast('Password changed. Please log in.', 'success');
      navigate('/login', { replace: true });
    } catch (err) {
      setError(errorText(err));
      setBusy(false);
    }
  };

  return (
    <AuthLayout backLabel="Back to Login" backTo="/login" watermark>
      <section className="w-full bg-surface-container-lowest/85 border border-outline-variant rounded-md p-gutter-lg sm:p-gutter-xl flex flex-col gap-gutter-lg shadow-sm">
        <header><h1 className={HEADING}>Choose a new password</h1><p className={SUBTLE}>At least 10 characters.</p></header>
        {error && <Alert>{error}</Alert>}
        <form onSubmit={submit} noValidate className="flex flex-col gap-3">
          <label htmlFor="reset-new" className={LABEL}>New password</label>
          <input id="reset-new" type="password" autoComplete="new-password" className={INPUT} value={password} onChange={(e) => setPassword(e.target.value)} />
          <label htmlFor="reset-repeat" className={LABEL}>New password again</label>
          <input id="reset-repeat" type="password" autoComplete="new-password" className={INPUT} value={repeat} onChange={(e) => setRepeat(e.target.value)} />
          <button type="submit" disabled={busy} className={`${PRIMARY} mt-2`}>Save password</button>
        </form>
        <Link to="/login" className="text-center font-label text-label-md text-primary hover:underline">Back to log in</Link>
      </section>
    </AuthLayout>
  );
}

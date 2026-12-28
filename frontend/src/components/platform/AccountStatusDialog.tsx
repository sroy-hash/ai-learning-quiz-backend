import { useEffect, useState } from 'react';
import { Loader2, X } from 'lucide-react';
import type { AccountStatus, UserProfile } from '@/types';

interface AccountStatusDialogProps {
  account: UserProfile | null;
  targetStatus: AccountStatus;
  onClose: () => void;
  onConfirm: () => { ok: boolean; error?: string };
}

export function AccountStatusDialog({
  account,
  targetStatus,
  onClose,
  onConfirm,
}: AccountStatusDialogProps) {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!account) return;
    setSubmitting(false);
    setError('');
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !submitting) onClose();
    };
    document.addEventListener('keydown', onKeyDown);
    return () => document.removeEventListener('keydown', onKeyDown);
  }, [account, onClose, submitting]);

  if (!account) return null;

  const isDeactivating = targetStatus === 'Inactive';

  const handleConfirm = async () => {
    if (submitting) return;
    setSubmitting(true);
    setError('');
    await new Promise((resolve) => window.setTimeout(resolve, 180));
    const res = onConfirm();
    setSubmitting(false);
    if (!res.ok) {
      setError(res.error ?? 'Action could not be completed.');
      return;
    }
    onClose();
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="account-status-dialog-title"
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
    >
      <div
        className="ml-modal-backdrop fixed inset-0 bg-graphite/40 backdrop-blur-[1px]"
        onClick={() => !submitting && onClose()}
        aria-hidden="true"
      />
      <div className="ml-modal-card relative z-10 w-full max-w-md rounded-md border border-outline-variant bg-surface-container-lowest shadow-xl p-6 flex flex-col gap-4">
        <div className="flex items-start justify-between gap-3">
          <h2
            id="account-status-dialog-title"
            className="font-headline text-headline-sm text-on-surface"
          >
            {isDeactivating ? 'Deactivate Account' : 'Reactivate Account'}
          </h2>
          <button
            type="button"
            onClick={onClose}
            disabled={submitting}
            aria-label="Close dialog"
            className="p-1 rounded text-on-surface-variant hover:text-on-surface cursor-pointer"
          >
            <X className="w-4 h-4" aria-hidden="true" />
          </button>
        </div>

        <div className="rounded bg-surface-container-low/70 border border-outline-variant px-3.5 py-2.5">
          <p className="font-label text-label-md text-on-surface">{account.name}</p>
          <p className="font-body text-body-sm text-on-surface-variant">{account.email}</p>
        </div>

        <p className="font-body text-body-md text-on-surface">
          {isDeactivating
            ? 'Are you sure you want to deactivate this account? The user will lose access across all organisations.'
            : 'Are you sure you want to reactivate this account? The user will regain access to their existing organisation memberships.'}
        </p>

        {error && (
          <p role="alert" className="font-body text-body-sm text-error">
            {error}
          </p>
        )}

        <div className="flex items-center justify-end gap-2.5 pt-2">
          <button
            type="button"
            onClick={onClose}
            disabled={submitting}
            className="px-4 py-2 rounded border border-outline-variant font-label text-label-md text-on-surface hover:border-primary cursor-pointer"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={() => void handleConfirm()}
            disabled={submitting}
            className={`inline-flex items-center gap-1.5 px-4 py-2 rounded font-label text-label-md cursor-pointer ${
              isDeactivating
                ? 'bg-error text-on-error hover:opacity-90'
                : 'bg-primary text-on-primary hover:bg-on-primary-container'
            }`}
          >
            {submitting && <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />}
            {isDeactivating ? 'Deactivate Account' : 'Reactivate Account'}
          </button>
        </div>
      </div>
    </div>
  );
}

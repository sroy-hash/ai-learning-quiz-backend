import { useEffect } from 'react';
import { Eye, X } from 'lucide-react';
import type { OrganisationMembership, UserProfile } from '@/types';

interface MembershipSelectionModalProps {
  account: UserProfile | null;
  memberships: Array<{ membership: OrganisationMembership; orgName: string }>;
  onClose: () => void;
  onSelect: (userId: string, membershipId: string) => void;
}

export function MembershipSelectionModal({
  account,
  memberships,
  onClose,
  onSelect,
}: MembershipSelectionModalProps) {
  useEffect(() => {
    if (!account) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    document.addEventListener('keydown', onKeyDown);
    return () => document.removeEventListener('keydown', onKeyDown);
  }, [account, onClose]);

  if (!account) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="select-membership-title"
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
    >
      <div
        className="ml-modal-backdrop fixed inset-0 bg-graphite/40 backdrop-blur-[1px]"
        onClick={onClose}
        aria-hidden="true"
      />
      <div className="ml-modal-card relative z-10 w-full max-w-md rounded-md border border-outline-variant bg-surface-container-lowest shadow-xl p-6 flex flex-col gap-4">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2
              id="select-membership-title"
              className="font-headline text-headline-sm text-on-surface"
            >
              Select Organisation Membership
            </h2>
            <p className="font-body text-body-sm text-on-surface-variant mt-0.5">
              Choose which workspace role to preview for <strong>{account.name}</strong> in read-only mode.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="p-1 rounded text-on-surface-variant hover:text-on-surface cursor-pointer"
          >
            <X className="w-4 h-4" aria-hidden="true" />
          </button>
        </div>

        <ul className="flex flex-col gap-2">
          {memberships.map(({ membership, orgName }) => (
            <li key={membership.id}>
              <button
                type="button"
                onClick={() => onSelect(account.id, membership.id)}
                className="w-full text-left rounded-md border border-outline-variant bg-surface px-4 py-3 flex items-center justify-between gap-3 hover:border-primary hover:bg-primary-container/30 cursor-pointer"
              >
                <div className="min-w-0">
                  <p className="font-label text-label-md text-on-surface truncate">{orgName}</p>
                  <p className="font-body text-body-sm text-on-surface-variant capitalize">
                    Role: {membership.role}
                  </p>
                </div>
                <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-primary text-on-primary font-label text-label-sm shrink-0">
                  <Eye className="w-3.5 h-3.5" aria-hidden="true" />
                  View As
                </span>
              </button>
            </li>
          ))}
        </ul>

        <div className="flex justify-end pt-1">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 rounded border border-outline-variant font-label text-label-md text-on-surface hover:border-primary cursor-pointer"
          >
            Cancel
          </button>
        </div>
      </div>
    </div>
  );
}

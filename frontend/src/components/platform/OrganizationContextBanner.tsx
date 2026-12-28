import { Building2, LogOut } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '@/context/AuthContext';

export function OrganizationContextBanner() {
  const { isSuperAdmin, selectedOrg, isReadOnly, leaveOrganization } = useAuth();
  const navigate = useNavigate();

  if (!isSuperAdmin || !selectedOrg || isReadOnly) return null;

  return (
    <div
      role="status"
      className="bg-primary-container border-b border-primary/25 px-4 sm:px-6 lg:px-8 py-2.5 flex flex-wrap items-center justify-between gap-2 text-on-primary-container"
    >
      <div className="flex items-center gap-2 min-w-0">
        <Building2 className="w-4 h-4 shrink-0 text-primary" aria-hidden="true" />
        <p className="font-body text-body-sm min-w-0">
          <strong className="font-label">Working in {selectedOrg.name}</strong>
          <span className="mx-1.5 opacity-60">·</span>
          <span>You are acting as Admin in this organisation. Changes affect the demo data.</span>
        </p>
      </div>
      <button
        type="button"
        onClick={() => {
          leaveOrganization();
          navigate('/platform');
        }}
        className="inline-flex items-center gap-1.5 px-3 py-1 rounded border border-primary/40 bg-surface-container-lowest font-label text-label-sm text-primary hover:bg-primary hover:text-on-primary cursor-pointer shrink-0"
      >
        <LogOut className="w-3.5 h-3.5" aria-hidden="true" />
        Leave
      </button>
    </div>
  );
}

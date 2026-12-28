import { AlertTriangle, LogOut } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '@/context/AuthContext';

export function ViewAsBanner() {
  const { isSuperAdmin, viewAs, effectiveUser, viewAsOrg, leaveViewAs } = useAuth();
  const navigate = useNavigate();

  if (!isSuperAdmin || !viewAs || !effectiveUser) return null;

  const roleLabel = viewAs.role.charAt(0).toUpperCase() + viewAs.role.slice(1);

  return (
    <div
      role="alert"
      className="bg-warning-container border-b border-warning/40 px-4 sm:px-6 lg:px-8 py-2.5 flex flex-wrap items-center justify-between gap-2 text-on-warning-container"
    >
      <div className="flex items-center gap-2 min-w-0">
        <AlertTriangle className="w-4 h-4 shrink-0 text-warning" aria-hidden="true" />
        <p className="font-body text-body-sm min-w-0">
          <strong className="font-label">
            Viewing {effectiveUser.name} as {roleLabel}
          </strong>
          {viewAsOrg && <span className="ml-1.5 opacity-80">({viewAsOrg.name})</span>}
          <span className="mx-1.5 opacity-60">·</span>
          <span>Read-only mode. Changes are disabled.</span>
        </p>
      </div>
      <button
        type="button"
        onClick={() => {
          leaveViewAs();
          navigate('/platform');
        }}
        className="inline-flex items-center gap-1.5 px-3 py-1 rounded border border-warning/50 bg-surface-container-lowest font-label text-label-sm text-warning hover:bg-warning hover:text-on-warning cursor-pointer shrink-0"
      >
        <LogOut className="w-3.5 h-3.5" aria-hidden="true" />
        Leave View As
      </button>
    </div>
  );
}

import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ChevronDown, LogOut, Settings, Shield, User } from 'lucide-react';
import { useAuth } from '@/context/AuthContext';

export function ProfileDropdown() {
  const {
    authenticatedUser,
    effectiveUser,
    effectiveRole,
    isSuperAdmin,
    selectedOrgId,
    isReadOnly,
    logout,
    leaveOrganization,
    leaveViewAs,
  } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener('click', onDocClick);
    return () => document.removeEventListener('click', onDocClick);
  }, []);

  const displayUser = isReadOnly ? effectiveUser : authenticatedUser;
  if (!displayUser) return null;

  const isPlatformOnly = isSuperAdmin && !selectedOrgId && !isReadOnly;
  const isLiveSuperAdmin = displayUser.designation === 'Super admin' && !isReadOnly;
  const roleLabel =
    isPlatformOnly || isLiveSuperAdmin
      ? 'Super Admin'
      : effectiveRole
      ? effectiveRole.charAt(0).toUpperCase() + effectiveRole.slice(1)
      : 'Member';

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        aria-label="Open profile menu"
        className="flex items-center gap-2 rounded-full border border-outline-variant bg-surface-container-lowest pl-1.5 pr-2.5 py-1 hover:border-outline cursor-pointer"
      >
        <span className="w-7 h-7 rounded-full bg-primary text-on-primary font-label text-label-sm flex items-center justify-center shrink-0">
          {displayUser.initials}
        </span>
        <span className="hidden sm:flex flex-col text-left leading-tight">
          <span className="font-label text-label-sm text-on-surface truncate max-w-[130px]">
            {displayUser.name}
          </span>
          <span className="font-body text-[11px] text-on-surface-variant">{roleLabel}</span>
        </span>
        <ChevronDown className="w-3.5 h-3.5 text-on-surface-variant shrink-0" aria-hidden="true" />
      </button>

      {open && (
        <div className="meridian-surface-in absolute right-0 mt-2 w-64 rounded-md border border-outline-variant bg-surface-container-lowest shadow-xl z-40 overflow-hidden">
          <div className="px-4 py-3 border-b border-outline-variant bg-surface-container-low/50">
            <p className="font-label text-label-md text-on-surface truncate">{displayUser.name}</p>
            <p className="font-body text-body-sm text-on-surface-variant truncate">
              {displayUser.email}
            </p>
            <div className="flex flex-wrap items-center gap-1.5 mt-1.5">
              {(isSuperAdmin || isLiveSuperAdmin) && !isReadOnly && (
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-primary-container text-on-primary-container font-label text-[11px]">
                  <Shield className="w-3 h-3" aria-hidden="true" />
                  Super Admin
                </span>
              )}
              {isReadOnly && (
                <span className="inline-block px-2 py-0.5 rounded-full bg-warning-container text-on-warning-container font-label text-[11px]">
                  View As ({roleLabel} · Read-Only)
                </span>
              )}
              {!isSuperAdmin && !isLiveSuperAdmin && !isReadOnly && (
                <span className="inline-block px-2 py-0.5 rounded-full bg-primary-container text-on-primary-container font-label text-[11px]">
                  {roleLabel} Account
                </span>
              )}
            </div>
          </div>

          <div className="p-1.5 flex flex-col gap-0.5">
            {isSuperAdmin && selectedOrgId && !isReadOnly && (
              <button
                type="button"
                onClick={() => {
                  setOpen(false);
                  leaveOrganization();
                  navigate('/platform');
                }}
                className="w-full flex items-center gap-2 px-3 py-2 rounded font-label text-label-md text-primary hover:bg-primary-container/40 cursor-pointer"
              >
                <Shield className="w-4 h-4" aria-hidden="true" />
                Back to Platform Console
              </button>
            )}
            {isReadOnly && (
              <button
                type="button"
                onClick={() => {
                  setOpen(false);
                  leaveViewAs();
                  navigate('/platform');
                }}
                className="w-full flex items-center gap-2 px-3 py-2 rounded font-label text-label-md text-warning hover:bg-warning-container/60 cursor-pointer"
              >
                <LogOut className="w-4 h-4" aria-hidden="true" />
                Leave View As
              </button>
            )}
            {!isPlatformOnly && effectiveRole === 'trainer' && (
              <button
                type="button"
                onClick={() => {
                  setOpen(false);
                  navigate('/profile');
                }}
                className="w-full flex items-center gap-2 px-3 py-2 rounded font-label text-label-md text-on-surface hover:bg-surface-container-low cursor-pointer"
              >
                <User className="w-4 h-4 text-on-surface-variant" aria-hidden="true" />
                Trainer Profile
              </button>
            )}
            {!isPlatformOnly && (
              <button
                type="button"
                onClick={() => {
                  setOpen(false);
                  navigate('/settings');
                }}
                className="w-full flex items-center gap-2 px-3 py-2 rounded font-label text-label-md text-on-surface hover:bg-surface-container-low cursor-pointer"
              >
                <Settings className="w-4 h-4 text-on-surface-variant" aria-hidden="true" />
                Settings
              </button>
            )}
            <button
              type="button"
              onClick={() => {
                setOpen(false);
                logout();
                navigate('/login');
              }}
              className="w-full flex items-center gap-2 px-3 py-2 rounded font-label text-label-md text-error hover:bg-error-container cursor-pointer"
            >
              <LogOut className="w-4 h-4" aria-hidden="true" />
              Log out
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Building2, Check, ChevronDown, Search, X } from 'lucide-react';
import { useAppData } from '@/context/AppDataContext';
import { useAuth } from '@/context/AuthContext';

export function OrganizationSwitcher() {
  const { data } = useAppData();
  const { isSuperAdmin, isReadOnly, selectedOrg, enterOrganization, leaveOrganization } = useAuth();
  const navigate = useNavigate();

  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState('');
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false);
    };
    document.addEventListener('click', onDocClick);
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('click', onDocClick);
      document.removeEventListener('keydown', onKeyDown);
    };
  }, []);

  if (!isSuperAdmin || isReadOnly) return null;

  const filtered = data.organisations.filter((o) =>
    o.name.toLowerCase().includes(query.trim().toLowerCase())
  );

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        aria-label="Switch organisation context"
        className="inline-flex items-center gap-2 rounded border border-outline-variant bg-surface-container-lowest px-2.5 sm:px-3 py-1.5 font-label text-label-sm text-on-surface hover:border-primary cursor-pointer max-w-[180px] sm:max-w-[240px]"
      >
        <Building2 className="w-4 h-4 text-primary shrink-0" aria-hidden="true" />
        <span className="truncate">
          {selectedOrg ? selectedOrg.name : 'No organisation selected'}
        </span>
        <ChevronDown className="w-3.5 h-3.5 text-on-surface-variant shrink-0" aria-hidden="true" />
      </button>

      {open && (
        <div className="meridian-surface-in absolute right-0 mt-2 w-72 sm:w-80 rounded-md border border-outline-variant bg-surface-container-lowest shadow-xl z-40 overflow-hidden">
          <div className="p-2.5 border-b border-outline-variant">
            <div className="relative">
              <Search
                className="w-3.5 h-3.5 text-on-surface-variant absolute left-2.5 top-1/2 -translate-y-1/2"
                aria-hidden="true"
              />
              <input
                id="org-switcher-search"
                name="orgSwitcherSearch"
                type="search"
                aria-label="Search organisations"
                autoComplete="off"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search organisations..."
                className="w-full rounded border border-outline-variant bg-surface pl-8 pr-7 py-1.5 font-body text-body-sm focus:border-primary focus:outline-none"
              />
              {query && (
                <button
                  type="button"
                  onClick={() => setQuery('')}
                  aria-label="Clear organisation search"
                  className="absolute right-2 top-1/2 -translate-y-1/2 text-on-surface-variant hover:text-on-surface cursor-pointer"
                >
                  <X className="w-3.5 h-3.5" aria-hidden="true" />
                </button>
              )}
            </div>
          </div>

          <div className="max-h-64 overflow-y-auto py-1">
            {selectedOrg && (
              <button
                type="button"
                onClick={() => {
                  setOpen(false);
                  setQuery('');
                  leaveOrganization();
                  navigate('/platform');
                }}
                className="w-full text-left px-3.5 py-2 font-label text-label-sm text-secondary hover:bg-surface-container-low border-b border-outline-variant cursor-pointer"
              >
                Return to Platform Console (No org)
              </button>
            )}

            {filtered.length === 0 ? (
              <p className="px-4 py-5 text-center font-body text-body-sm text-on-surface-variant">
                No matching organisations.
              </p>
            ) : (
              filtered.map((org) => {
                const isSelected = selectedOrg?.id === org.id;
                return (
                  <button
                    key={org.id}
                    type="button"
                    onClick={() => {
                      setOpen(false);
                      setQuery('');
                      if (enterOrganization(org.id)) {
                        navigate('/');
                      }
                    }}
                    className={`w-full text-left px-3.5 py-2.5 flex items-center justify-between gap-2 hover:bg-surface-container-low cursor-pointer ${
                      isSelected ? 'bg-primary-container/35' : ''
                    }`}
                  >
                    <div className="flex items-center gap-2.5 min-w-0">
                      <span className="w-7 h-7 rounded bg-primary-container text-on-primary-container font-label text-[11px] flex items-center justify-center shrink-0">
                        {org.initials}
                      </span>
                      <div className="min-w-0">
                        <p className="font-label text-label-sm text-on-surface truncate">
                          {org.name}
                        </p>
                        <p className="font-mono text-[11px] text-on-surface-variant truncate">
                          {org.workspace}
                        </p>
                      </div>
                    </div>
                    {isSelected && <Check className="w-4 h-4 text-primary shrink-0" aria-hidden="true" />}
                  </button>
                );
              })
            )}
          </div>
        </div>
      )}
    </div>
  );
}

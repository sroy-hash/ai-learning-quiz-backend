import { useState } from 'react';
import { ArrowUpRight, Plus, RefreshCw, Search, X } from 'lucide-react';
import type { OrganizationRow } from '@/services/platformService';

interface OrganizationsTableProps {
  rows: OrganizationRow[];
  loading: boolean;
  error: string | null;
  search: string;
  onSearchChange: (value: string) => void;
  onRetry: () => void;
  onOpenNewOrg: () => void;
  onOpenOrg: (orgId: string) => void;
}

const PAGE_SIZE = 5;

export function OrganizationsTable({
  rows,
  loading,
  error,
  search,
  onSearchChange,
  onRetry,
  onOpenNewOrg,
  onOpenOrg,
}: OrganizationsTableProps) {
  const [page, setPage] = useState(1);
  const totalPages = Math.max(1, Math.ceil(rows.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const paginated = rows.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);

  return (
    <section
      id="organizations"
      className="scroll-mt-20 bg-surface-container-lowest border border-outline-variant rounded-md overflow-hidden shadow-sm"
    >
      <div className="px-5 py-4 border-b border-outline-variant flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="font-headline text-headline-sm text-on-surface">Organisations</h2>
          <p className="font-body text-body-sm text-on-surface-variant">
            Open any organisation to act as its Admin or create a new isolated workspace.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <div className="relative">
            <Search
              className="w-4 h-4 text-on-surface-variant absolute left-3 top-1/2 -translate-y-1/2"
              aria-hidden="true"
            />
            <input
              id="platform-org-search"
              name="platformOrgSearch"
              type="search"
              aria-label="Search organisations"
              autoComplete="off"
              value={search}
              onChange={(e) => {
                onSearchChange(e.target.value);
                setPage(1);
              }}
              placeholder="Search organisations..."
              className="w-56 sm:w-64 rounded border border-outline-variant bg-surface pl-9 pr-8 py-1.5 font-body text-body-sm focus:border-primary focus:outline-none"
            />
            {search && (
              <button
                type="button"
                onClick={() => {
                  onSearchChange('');
                  setPage(1);
                }}
                aria-label="Clear search"
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-on-surface-variant hover:text-on-surface cursor-pointer"
              >
                <X className="w-3.5 h-3.5" aria-hidden="true" />
              </button>
            )}
          </div>

          <button
            type="button"
            onClick={onOpenNewOrg}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-sm hover:bg-on-primary-container cursor-pointer whitespace-nowrap"
          >
            <Plus className="w-4 h-4" aria-hidden="true" />
            New Organisation
          </button>
        </div>
      </div>

      {error ? (
        <div role="alert" className="px-5 py-10 flex flex-col items-center gap-3 text-center">
          <p className="font-body text-body-md text-error">{error}</p>
          <button
            type="button"
            onClick={onRetry}
            className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded border border-error text-error font-label text-label-sm hover:bg-error-container cursor-pointer"
          >
            <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
            Retry
          </button>
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[560px] text-left border-collapse">
            <thead>
              <tr className="bg-surface-container-low/70 border-b border-outline-variant font-label text-label-sm text-on-surface-variant">
                <th className="px-5 py-3">Organisation Name</th>
                <th className="px-5 py-3">Members Count</th>
                <th className="px-5 py-3">Courses Count</th>
                <th className="px-5 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-outline-variant">
              {loading ? (
                Array.from({ length: 3 }).map((_, idx) => (
                  <tr key={idx}>
                    <td colSpan={4} className="px-5 py-4">
                      <div className="h-5 w-full rounded bg-surface-container animate-pulse" />
                    </td>
                  </tr>
                ))
              ) : paginated.length === 0 ? (
                <tr>
                  <td
                    colSpan={4}
                    className="px-5 py-10 text-center font-body text-body-md text-on-surface-variant"
                  >
                    {search.trim()
                      ? `No organisations match "${search.trim()}".`
                      : 'No organisations exist yet. Click "New Organisation" to create one.'}
                  </td>
                </tr>
              ) : (
                paginated.map((org) => (
                  <tr key={org.id} className="hover:bg-surface-container-low/40">
                    <td className="px-5 py-3.5">
                      <div className="flex items-center gap-3">
                        <span className="w-8 h-8 rounded bg-primary-container text-on-primary-container font-label text-label-sm flex items-center justify-center shrink-0">
                          {org.initials}
                        </span>
                        <div className="min-w-0">
                          <p className="font-label text-label-md text-on-surface truncate">
                            {org.name}
                          </p>
                          <p className="font-mono text-[11px] text-on-surface-variant truncate">
                            {org.workspace}
                          </p>
                        </div>
                      </div>
                    </td>
                    <td className="px-5 py-3.5 font-body text-body-sm text-on-surface tabular-nums">
                      {org.membersCount}
                    </td>
                    <td className="px-5 py-3.5 font-body text-body-sm text-on-surface tabular-nums">
                      {org.coursesCount}
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <button
                        type="button"
                        onClick={() => onOpenOrg(org.id)}
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded border border-outline-variant bg-surface-container-lowest font-label text-label-sm text-primary hover:border-primary hover:bg-primary-container/30 cursor-pointer"
                      >
                        Open
                        <ArrowUpRight className="w-3.5 h-3.5" aria-hidden="true" />
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      )}

      {!error && rows.length > PAGE_SIZE && (
        <div className="px-5 py-3 border-t border-outline-variant bg-surface-container-low/40 flex items-center justify-between gap-2 text-body-sm text-on-surface-variant">
          <span className="tabular-nums">
            Page {safePage} of {totalPages} · {rows.length} organisations
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={safePage <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              className="px-3 py-1 rounded border border-outline-variant bg-surface-container-lowest font-label text-label-sm text-on-surface cursor-pointer"
            >
              Previous
            </button>
            <button
              type="button"
              disabled={safePage >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              className="px-3 py-1 rounded border border-outline-variant bg-surface-container-lowest font-label text-label-sm text-on-surface cursor-pointer"
            >
              Next
            </button>
          </div>
        </div>
      )}
    </section>
  );
}

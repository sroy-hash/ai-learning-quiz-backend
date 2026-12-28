import { useState } from 'react';
import { Eye, RefreshCw, Search, Shield, UserCheck, UserX, X } from 'lucide-react';
import type { PlatformAccountRow } from '@/services/platformService';
import type { AccountStatus } from '@/types';

interface PlatformAccountsTableProps {
  rows: PlatformAccountRow[];
  loading: boolean;
  error: string | null;
  search: string;
  onSearchChange: (value: string) => void;
  onRetry: () => void;
  onViewAs: (row: PlatformAccountRow) => void;
  onRequestStatusChange: (row: PlatformAccountRow, targetStatus: AccountStatus) => void;
}

const PAGE_SIZE = 6;

export function PlatformAccountsTable({
  rows,
  loading,
  error,
  search,
  onSearchChange,
  onRetry,
  onViewAs,
  onRequestStatusChange,
}: PlatformAccountsTableProps) {
  const [page, setPage] = useState(1);
  const totalPages = Math.max(1, Math.ceil(rows.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const paginated = rows.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);

  return (
    <section
      id="accounts"
      className="scroll-mt-20 bg-surface-container-lowest border border-outline-variant rounded-md overflow-hidden shadow-sm"
    >
      <div className="px-5 py-4 border-b border-outline-variant flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="font-headline text-headline-sm text-on-surface">Platform Accounts</h2>
          <p className="font-body text-body-sm text-on-surface-variant">
            Manage account status across organisations and inspect eligible accounts in read-only View As mode.
          </p>
        </div>

        <div className="relative">
          <Search
            className="w-4 h-4 text-on-surface-variant absolute left-3 top-1/2 -translate-y-1/2"
            aria-hidden="true"
          />
          <input
            id="platform-account-search"
            name="platformAccountSearch"
            type="search"
            aria-label="Search platform accounts by name or email"
            autoComplete="off"
            value={search}
            onChange={(e) => {
              onSearchChange(e.target.value);
              setPage(1);
            }}
            placeholder="Search by name or email..."
            className="w-60 sm:w-72 rounded border border-outline-variant bg-surface pl-9 pr-8 py-1.5 font-body text-body-sm focus:border-primary focus:outline-none"
          />
          {search && (
            <button
              type="button"
              onClick={() => {
                onSearchChange('');
                setPage(1);
              }}
              aria-label="Clear account search"
              className="absolute right-2.5 top-1/2 -translate-y-1/2 text-on-surface-variant hover:text-on-surface cursor-pointer"
            >
              <X className="w-3.5 h-3.5" aria-hidden="true" />
            </button>
          )}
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
          <table className="w-full min-w-[820px] text-left border-collapse">
            <thead>
              <tr className="bg-surface-container-low/70 border-b border-outline-variant font-label text-label-sm text-on-surface-variant">
                <th className="px-5 py-3">User Name</th>
                <th className="px-5 py-3">Email Address</th>
                <th className="px-5 py-3">Organisation Memberships</th>
                <th className="px-5 py-3">Organisation Roles</th>
                <th className="px-5 py-3">Account Status</th>
                <th className="px-5 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-outline-variant">
              {loading ? (
                Array.from({ length: 4 }).map((_, idx) => (
                  <tr key={idx}>
                    <td colSpan={6} className="px-5 py-4">
                      <div className="h-5 w-full rounded bg-surface-container animate-pulse" />
                    </td>
                  </tr>
                ))
              ) : paginated.length === 0 ? (
                <tr>
                  <td
                    colSpan={6}
                    className="px-5 py-10 text-center font-body text-body-md text-on-surface-variant"
                  >
                    {search.trim()
                      ? `No accounts match "${search.trim()}".`
                      : 'No platform accounts found.'}
                  </td>
                </tr>
              ) : (
                paginated.map((row) => {
                  const { account, memberships, status, canViewAs, canToggleStatus } = row;
                  return (
                    <tr key={account.id} className="hover:bg-surface-container-low/40 align-top">
                      <td className="px-5 py-3.5">
                        <div className="flex items-center gap-2.5">
                          <span className="w-8 h-8 rounded-full bg-primary text-on-primary font-label text-label-sm flex items-center justify-center shrink-0">
                            {account.initials}
                          </span>
                          <div className="min-w-0">
                            <p className="font-label text-label-md text-on-surface whitespace-nowrap">
                              {account.name}
                            </p>
                            {account.is_superadmin && (
                              <span className="inline-flex items-center gap-1 mt-0.5 px-2 py-0.5 rounded-full bg-primary-container text-on-primary-container font-label text-[11px]">
                                <Shield className="w-3 h-3" aria-hidden="true" />
                                Super Admin
                              </span>
                            )}
                          </div>
                        </div>
                      </td>

                      <td className="px-5 py-3.5 font-body text-body-sm text-on-surface-variant whitespace-nowrap">
                        {account.email}
                      </td>

                      <td className="px-5 py-3.5">
                        {memberships.length === 0 ? (
                          <span className="font-body text-body-sm text-on-surface-variant italic">
                            No organisation membership
                          </span>
                        ) : (
                          <div className="flex flex-col gap-1">
                            {memberships.map(({ membership, orgName }) => (
                              <span
                                key={membership.id}
                                className="font-body text-body-sm text-on-surface whitespace-nowrap"
                              >
                                {orgName}
                              </span>
                            ))}
                          </div>
                        )}
                      </td>

                      <td className="px-5 py-3.5">
                        {memberships.length === 0 ? (
                          <span className="font-body text-body-sm text-on-surface-variant">—</span>
                        ) : (
                          <div className="flex flex-col gap-1">
                            {memberships.map(({ membership }) => (
                              <span
                                key={membership.id}
                                className="inline-flex self-start px-2 py-0.5 rounded-full bg-secondary-container/70 text-on-secondary-container font-label text-[11px] capitalize"
                              >
                                {membership.role}
                              </span>
                            ))}
                          </div>
                        )}
                      </td>

                      <td className="px-5 py-3.5">
                        <span
                          className={`inline-flex px-2.5 py-0.5 rounded-full font-label text-[11px] ${
                            status === 'Active'
                              ? 'bg-success-container text-on-success-container'
                              : 'bg-error-container text-on-error-container'
                          }`}
                        >
                          {status}
                        </span>
                      </td>

                      <td className="px-5 py-3.5 text-right whitespace-nowrap">
                        {!canViewAs && !canToggleStatus ? (
                          <span className="font-body text-[12px] text-on-surface-variant">
                            Protected
                          </span>
                        ) : (
                          <div className="inline-flex items-center gap-2">
                            {canViewAs && (
                              <button
                                type="button"
                                onClick={() => onViewAs(row)}
                                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded border border-outline-variant bg-surface-container-lowest font-label text-label-sm text-primary hover:border-primary hover:bg-primary-container/30 cursor-pointer"
                              >
                                <Eye className="w-3.5 h-3.5" aria-hidden="true" />
                                View As
                              </button>
                            )}
                            {canToggleStatus && status === 'Active' && (
                              <button
                                type="button"
                                onClick={() => onRequestStatusChange(row, 'Inactive')}
                                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded border border-error/40 text-error font-label text-label-sm hover:bg-error-container cursor-pointer"
                              >
                                <UserX className="w-3.5 h-3.5" aria-hidden="true" />
                                Deactivate
                              </button>
                            )}
                            {canToggleStatus && status === 'Inactive' && (
                              <button
                                type="button"
                                onClick={() => onRequestStatusChange(row, 'Active')}
                                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded border border-primary/40 text-primary font-label text-label-sm hover:bg-primary-container/40 cursor-pointer"
                              >
                                <UserCheck className="w-3.5 h-3.5" aria-hidden="true" />
                                Reactivate
                              </button>
                            )}
                          </div>
                        )}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      )}

      {!error && rows.length > PAGE_SIZE && (
        <div className="px-5 py-3 border-t border-outline-variant bg-surface-container-low/40 flex items-center justify-between gap-2 text-body-sm text-on-surface-variant">
          <span className="tabular-nums">
            Page {safePage} of {totalPages} · {rows.length} accounts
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

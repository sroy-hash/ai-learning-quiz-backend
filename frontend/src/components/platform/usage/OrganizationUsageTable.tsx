import { useMemo, useState } from 'react';
import { ArrowUpDown, Search, X } from 'lucide-react';
import {
  formatCompactTokens,
  formatCurrencyUSD,
  formatFullNumber,
  type OrganizationUsageRow,
} from '@/services/aiUsageService';

interface OrganizationUsageTableProps {
  rows: OrganizationUsageRow[];
}

type SortKey = 'orgName' | 'requests' | 'inputTokens' | 'outputTokens' | 'totalTokens' | 'estimatedCost';
const PAGE_SIZE = 6;

export function OrganizationUsageTable({ rows }: OrganizationUsageTableProps) {
  const [search, setSearch] = useState('');
  const [sortKey, setSortKey] = useState<SortKey>('estimatedCost');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc');
  const [page, setPage] = useState(1);

  const toggleSort = (key: SortKey) => {
    if (sortKey === key) {
      setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortKey(key);
      setSortDir(key === 'orgName' ? 'asc' : 'desc');
    }
    setPage(1);
  };

  const processed = useMemo(() => {
    const q = search.trim().toLowerCase();
    const filtered = q
      ? rows.filter(
          (r) => r.orgName.toLowerCase().includes(q) || r.workspace.toLowerCase().includes(q)
        )
      : rows;
    return [...filtered].sort((a, b) => {
      const mul = sortDir === 'asc' ? 1 : -1;
      if (sortKey === 'orgName') return a.orgName.localeCompare(b.orgName) * mul;
      return (a[sortKey] - b[sortKey]) * mul;
    });
  }, [rows, search, sortDir, sortKey]);

  const totalPages = Math.max(1, Math.ceil(processed.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const paginated = processed.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);

  const headers: Array<{ key: SortKey; label: string; align?: 'right' }> = [
    { key: 'orgName', label: 'Organisation Name' },
    { key: 'requests', label: 'AI Requests', align: 'right' },
    { key: 'inputTokens', label: 'Input Tokens', align: 'right' },
    { key: 'outputTokens', label: 'Output Tokens', align: 'right' },
    { key: 'totalTokens', label: 'Total Tokens', align: 'right' },
    { key: 'estimatedCost', label: 'Estimated Cost', align: 'right' },
  ];

  return (
    <section className="bg-surface-container-lowest border border-outline-variant rounded-md overflow-hidden shadow-sm">
      <div className="px-5 py-4 border-b border-outline-variant flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="font-headline text-headline-sm text-on-surface">
            Organisation-wise AI Usage
          </h2>
          <p className="font-body text-body-sm text-on-surface-variant">
            Consumption and simulated cost breakdown scoped strictly by each record&apos;s organisation.
          </p>
        </div>

        <div className="relative">
          <Search
            className="w-4 h-4 text-on-surface-variant absolute left-3 top-1/2 -translate-y-1/2"
            aria-hidden="true"
          />
          <input
            id="org-usage-search"
            name="orgUsageSearch"
            type="search"
            aria-label="Search organisations in usage table"
            autoComplete="off"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            placeholder="Search organisations..."
            className="w-56 sm:w-64 rounded border border-outline-variant bg-surface pl-9 pr-8 py-1.5 font-body text-body-sm focus:border-primary focus:outline-none"
          />
          {search && (
            <button
              type="button"
              onClick={() => {
                setSearch('');
                setPage(1);
              }}
              aria-label="Clear search"
              className="absolute right-2.5 top-1/2 -translate-y-1/2 text-on-surface-variant hover:text-on-surface cursor-pointer"
            >
              <X className="w-3.5 h-3.5" aria-hidden="true" />
            </button>
          )}
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full min-w-[740px] text-left border-collapse">
          <thead>
            <tr className="bg-surface-container-low/70 border-b border-outline-variant font-label text-label-sm text-on-surface-variant">
              {headers.map((h) => (
                <th
                  key={h.key}
                  className={`px-5 py-3 ${h.align === 'right' ? 'text-right' : 'text-left'}`}
                >
                  <button
                    type="button"
                    onClick={() => toggleSort(h.key)}
                    className={`inline-flex items-center gap-1 hover:text-primary cursor-pointer ${
                      sortKey === h.key ? 'text-primary' : ''
                    }`}
                  >
                    <span>{h.label}</span>
                    <ArrowUpDown className="w-3 h-3 opacity-70" aria-hidden="true" />
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-outline-variant">
            {paginated.length === 0 ? (
              <tr>
                <td
                  colSpan={6}
                  className="px-5 py-10 text-center font-body text-body-md text-on-surface-variant"
                >
                  {search.trim()
                    ? `No organisations match "${search.trim()}".`
                    : 'No organisations available for the selected filters.'}
                </td>
              </tr>
            ) : (
              paginated.map((r) => (
                <tr key={r.orgId} className="hover:bg-surface-container-low/40">
                  <td className="px-5 py-3.5">
                    <div className="flex items-center gap-2.5">
                      <span className="w-8 h-8 rounded bg-primary-container text-on-primary-container font-label text-[11px] flex items-center justify-center shrink-0">
                        {r.initials}
                      </span>
                      <div className="min-w-0">
                        <p className="font-label text-label-md text-on-surface truncate">
                          {r.orgName}
                        </p>
                        <p className="font-mono text-[11px] text-on-surface-variant truncate">
                          {r.workspace}
                        </p>
                      </div>
                    </div>
                  </td>
                  <td className="px-5 py-3.5 text-right font-body text-body-sm tabular-nums text-on-surface">
                    {formatFullNumber(r.requests)}
                  </td>
                  <td className="px-5 py-3.5 text-right font-mono text-mono-sm tabular-nums text-on-surface-variant">
                    {formatCompactTokens(r.inputTokens)}
                  </td>
                  <td className="px-5 py-3.5 text-right font-mono text-mono-sm tabular-nums text-on-surface-variant">
                    {formatCompactTokens(r.outputTokens)}
                  </td>
                  <td className="px-5 py-3.5 text-right font-mono text-mono-sm tabular-nums text-on-surface">
                    {formatCompactTokens(r.totalTokens)}
                  </td>
                  <td className="px-5 py-3.5 text-right font-label text-label-md tabular-nums text-primary">
                    {formatCurrencyUSD(r.estimatedCost)}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {processed.length > PAGE_SIZE && (
        <div className="px-5 py-3 border-t border-outline-variant bg-surface-container-low/40 flex items-center justify-between gap-2 text-body-sm text-on-surface-variant">
          <span className="tabular-nums">
            Page {safePage} of {totalPages} · {processed.length} organisations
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

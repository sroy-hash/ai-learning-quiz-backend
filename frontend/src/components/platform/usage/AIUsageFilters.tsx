import { RotateCcw } from 'lucide-react';
import type { Organisation } from '@/types';
import type { DateRangeFilter, DateRangePreset } from '@/services/aiUsageService';

interface AIUsageFiltersProps {
  dateFilter: DateRangeFilter;
  dateError?: string;
  orgFilter: string;
  organisations: Organisation[];
  onDateFilterChange: (next: DateRangeFilter) => void;
  onOrgFilterChange: (orgId: string) => void;
  onClearFilters: () => void;
}

const PRESETS: Array<{ id: DateRangePreset; label: string }> = [
  { id: 'today', label: 'Today' },
  { id: '7d', label: 'Last 7 Days' },
  { id: '30d', label: 'Last 30 Days' },
  { id: 'this_month', label: 'This Month' },
  { id: 'custom', label: 'Custom Date Range' },
];

export function AIUsageFilters({
  dateFilter,
  dateError,
  orgFilter,
  organisations,
  onDateFilterChange,
  onOrgFilterChange,
  onClearFilters,
}: AIUsageFiltersProps) {
  const hasNonDefault = dateFilter.preset !== 'this_month' || orgFilter !== 'all';

  return (
    <section
      aria-label="Analytics filters"
      className="bg-surface-container-lowest border border-outline-variant rounded-md p-4 sm:p-5 flex flex-col gap-4 shadow-sm"
    >
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="flex flex-wrap items-end gap-3 flex-1 min-w-0">
          <div className="flex flex-col gap-1 min-w-[180px]">
            <label
              htmlFor="usage-date-preset"
              className="font-label text-label-sm text-on-surface-variant"
            >
              Date Range
            </label>
            <select
              id="usage-date-preset"
              name="usageDatePreset"
              value={dateFilter.preset}
              onChange={(e) => {
                const preset = e.target.value as DateRangePreset;
                onDateFilterChange({
                  ...dateFilter,
                  preset,
                });
              }}
              className="rounded border border-outline-variant bg-surface px-3 py-2 font-body text-body-sm text-on-surface focus:border-primary focus:outline-none"
            >
              {PRESETS.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.label}
                </option>
              ))}
            </select>
          </div>

          <div className="flex flex-col gap-1 min-w-[210px] flex-1 max-w-xs">
            <label
              htmlFor="usage-org-filter"
              className="font-label text-label-sm text-on-surface-variant"
            >
              Organisation Filter
            </label>
            <select
              id="usage-org-filter"
              name="usageOrgFilter"
              value={orgFilter}
              onChange={(e) => onOrgFilterChange(e.target.value)}
              className="rounded border border-outline-variant bg-surface px-3 py-2 font-body text-body-sm text-on-surface focus:border-primary focus:outline-none"
            >
              <option value="all">All Organisations</option>
              {organisations.map((org) => (
                <option key={org.id} value={org.id}>
                  {org.name}
                </option>
              ))}
            </select>
          </div>

          {dateFilter.preset === 'custom' && (
            <>
              <div className="flex flex-col gap-1">
                <label
                  htmlFor="usage-custom-start"
                  className="font-label text-label-sm text-on-surface-variant"
                >
                  Start Date
                </label>
                <input
                  id="usage-custom-start"
                  name="usageCustomStart"
                  type="date"
                  value={dateFilter.customStart ?? ''}
                  onChange={(e) =>
                    onDateFilterChange({ ...dateFilter, customStart: e.target.value })
                  }
                  className="rounded border border-outline-variant bg-surface px-3 py-2 font-body text-body-sm text-on-surface focus:border-primary focus:outline-none"
                />
              </div>
              <div className="flex flex-col gap-1">
                <label
                  htmlFor="usage-custom-end"
                  className="font-label text-label-sm text-on-surface-variant"
                >
                  End Date
                </label>
                <input
                  id="usage-custom-end"
                  name="usageCustomEnd"
                  type="date"
                  value={dateFilter.customEnd ?? ''}
                  onChange={(e) =>
                    onDateFilterChange({ ...dateFilter, customEnd: e.target.value })
                  }
                  className="rounded border border-outline-variant bg-surface px-3 py-2 font-body text-body-sm text-on-surface focus:border-primary focus:outline-none"
                />
              </div>
            </>
          )}
        </div>

        {hasNonDefault && (
          <button
            type="button"
            onClick={onClearFilters}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded border border-outline-variant bg-surface-container-lowest font-label text-label-sm text-on-surface hover:border-primary hover:text-primary cursor-pointer"
          >
            <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
            Clear Filters
          </button>
        )}
      </div>

      {dateError && (
        <p role="alert" className="font-body text-body-sm text-error">
          {dateError}
        </p>
      )}
    </section>
  );
}

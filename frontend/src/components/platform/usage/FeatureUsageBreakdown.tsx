import {
  formatCompactTokens,
  formatCurrencyUSD,
  formatFullNumber,
  type FeatureUsageRow,
} from '@/services/aiUsageService';

interface FeatureUsageBreakdownProps {
  rows: FeatureUsageRow[];
}

export function FeatureUsageBreakdown({ rows }: FeatureUsageBreakdownProps) {
  const hasAny = rows.some((r) => r.requests > 0);

  return (
    <section className="bg-surface-container-lowest border border-outline-variant rounded-md p-5 flex flex-col gap-4 shadow-sm">
      <div>
        <h2 className="font-headline text-headline-sm text-on-surface">AI Usage by Feature</h2>
        <p className="font-body text-body-sm text-on-surface-variant">
          Share of simulated AI requests, token consumption, and estimated cost by workflow.
        </p>
      </div>

      {!hasAny ? (
        <div className="rounded border border-dashed border-outline-variant bg-surface-container-low/40 py-8 text-center font-body text-body-sm text-on-surface-variant">
          No feature usage recorded for the selected filters.
        </div>
      ) : (
        <div className="flex flex-col gap-3.5">
          {rows.map((row) => (
            <div key={row.feature} className="flex flex-col gap-1.5">
              <div className="flex flex-wrap items-center justify-between gap-2 text-body-sm">
                <div className="flex items-center gap-2 min-w-0">
                  <span className="font-label text-on-surface">{row.label}</span>
                  <span className="px-2 py-0.5 rounded-full bg-surface-container-low font-mono text-[11px] text-on-surface-variant tabular-nums">
                    {formatFullNumber(row.requests)} req
                  </span>
                </div>
                <div className="flex items-center gap-3 tabular-nums">
                  <span className="font-mono text-[12px] text-on-surface-variant">
                    {formatCompactTokens(row.totalTokens)} tok
                  </span>
                  <span className="font-label text-label-sm text-primary">
                    {formatCurrencyUSD(row.estimatedCost)}
                  </span>
                  <span className="font-mono text-[11px] text-secondary w-12 text-right">
                    {row.costSharePct.toFixed(1)}%
                  </span>
                </div>
              </div>
              <div className="h-2.5 rounded-full bg-surface-container overflow-hidden">
                <div
                  className="h-full rounded-full bg-primary ml-progress-fill"
                  style={{ width: `${Math.max(row.requests > 0 ? 1.5 : 0, Math.min(100, row.costSharePct))}%` }}
                />
              </div>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}

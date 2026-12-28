import {
  formatCompactTokens,
  formatCurrencyUSD,
  formatFullNumber,
  type ModelUsageRow,
} from '@/services/aiUsageService';

interface ModelUsageBreakdownProps {
  rows: ModelUsageRow[];
}

export function ModelUsageBreakdown({ rows }: ModelUsageBreakdownProps) {
  return (
    <section className="bg-surface-container-lowest border border-outline-variant rounded-md overflow-hidden shadow-sm">
      <div className="px-5 py-4 border-b border-outline-variant flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="font-headline text-headline-sm text-on-surface">AI Usage by Model</h2>
          <p className="font-body text-body-sm text-on-surface-variant">
            Fictional demonstration model tiers and illustrative USD rates per 1M tokens.
          </p>
        </div>
        <span className="px-2.5 py-0.5 rounded-full bg-surface-container-low font-label text-[11px] text-on-surface-variant">
          Illustrative mock pricing
        </span>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full min-w-[680px] text-left border-collapse">
          <thead>
            <tr className="bg-surface-container-low/70 border-b border-outline-variant font-label text-label-sm text-on-surface-variant">
              <th className="px-5 py-3">Model Name</th>
              <th className="px-5 py-3 text-right">Total Requests</th>
              <th className="px-5 py-3 text-right">Input Tokens</th>
              <th className="px-5 py-3 text-right">Output Tokens</th>
              <th className="px-5 py-3 text-right">Demo Rate (In / Out per 1M)</th>
              <th className="px-5 py-3 text-right">Estimated Cost</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-outline-variant">
            {rows.map((r) => (
              <tr key={r.modelId} className="hover:bg-surface-container-low/40">
                <td className="px-5 py-3.5 font-mono text-mono-sm text-on-surface">{r.label}</td>
                <td className="px-5 py-3.5 text-right font-body text-body-sm tabular-nums text-on-surface">
                  {formatFullNumber(r.requests)}
                </td>
                <td className="px-5 py-3.5 text-right font-mono text-mono-sm tabular-nums text-on-surface-variant">
                  {formatCompactTokens(r.inputTokens)}
                </td>
                <td className="px-5 py-3.5 text-right font-mono text-mono-sm tabular-nums text-on-surface-variant">
                  {formatCompactTokens(r.outputTokens)}
                </td>
                <td className="px-5 py-3.5 text-right font-mono text-[12px] text-on-surface-variant tabular-nums">
                  ${r.inputRatePerMillion.toFixed(2)} / ${r.outputRatePerMillion.toFixed(2)}
                </td>
                <td className="px-5 py-3.5 text-right font-label text-label-md tabular-nums text-primary">
                  {formatCurrencyUSD(r.estimatedCost)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

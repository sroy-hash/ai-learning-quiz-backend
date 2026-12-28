import { useState } from 'react';
import { Loading, LoadError } from '@/components/common/States';
import { useLoad } from '@/hooks/useLoad';
import { api } from '@/services/apiClient';
import { CARD, HEADING, INPUT, LABEL, PAGE, SUBTLE } from './ui';

interface Numbers { calls: number; input_tokens: number; output_tokens: number; cost_usd: number }
interface Usage { month: string; total: Numbers; by_kind: (Numbers & { kind: string })[]; by_day: (Numbers & { day: string })[] }

const number = new Intl.NumberFormat('en-US');
const money = (value: number) => `$${value.toFixed(value > 0 && value < 1 ? 4 : 2)}`;
const thisMonth = () => new Date().toISOString().slice(0, 7);

export function LiveUsage() {
  const [month, setMonth] = useState(thisMonth);
  const { data, error, reload } = useLoad(month, () => api.get<Usage>(`/analytics/usage?month=${month}`));
  const tokens = (n: Numbers) => n.input_tokens + n.output_tokens;
  const top = Math.max(1, ...(data?.by_day.map(tokens) ?? []));

  return (
    <div className={PAGE}>
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className={HEADING}>AI Usage &amp; Cost</h1>
          <p className={SUBTLE}>What the AI features used, by month. Days are in UTC.</p>
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor="month" className={LABEL}>Month</label>
          <input id="month" type="month" min="2020-01" max={thisMonth()} className={INPUT} value={month} onChange={(e) => e.target.value && setMonth(e.target.value)} />
        </div>
      </header>
      {error && !data && <LoadError message={error} onRetry={() => void reload()} />}
      {!data && !error && <Loading />}
      {data && (
        <>
          <section className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            {[
              ['AI requests', number.format(data.total.calls)], ['Tokens read', number.format(data.total.input_tokens)],
              ['Tokens written', number.format(data.total.output_tokens)], ['Cost', money(data.total.cost_usd)],
            ].map(([label, value]) => (
              <div key={label} className={CARD}><span className={LABEL}>{label}</span><p className="font-display text-headline-md text-on-surface tabular-nums mt-1">{value}</p></div>
            ))}
          </section>
          {data.total.calls > 0 && data.total.cost_usd === 0 && <p className={SUBTLE}>The cost is 0 because the AI runs on your own computer, or no price is set for the model (LLM_PRICES).</p>}
          <section className={`${CARD} flex flex-col gap-3`}>
            <h2 className="font-title text-title-md text-on-surface">Tokens per day</h2>
            {data.by_day.length === 0 && <p className={SUBTLE}>No AI use in this month.</p>}
            {data.by_day.map((d) => (
              <div key={d.day} className="grid grid-cols-[6rem_1fr_11rem] items-center gap-3 font-body text-body-sm">
                <span className="font-mono text-mono-sm text-on-surface-variant">{d.day}</span>
                <div className="h-2.5 rounded-full bg-surface-container overflow-hidden"><div className="h-full bg-primary rounded-full" style={{ width: `${(tokens(d) / top) * 100}%` }} /></div>
                <span className="text-right tabular-nums text-on-surface">{number.format(tokens(d))} · {money(d.cost_usd)}</span>
              </div>
            ))}
          </section>
          {data.by_kind.length > 0 && (
            <section className={`${CARD} !p-0 overflow-x-auto`}>
              <table className="w-full min-w-[520px] text-left border-collapse">
                <thead><tr className="bg-surface-container-low border-b border-outline-variant font-label text-label-sm text-on-surface-variant">{['Feature', 'Requests', 'Tokens', 'Cost'].map((h) => <th key={h} className="px-5 py-3">{h}</th>)}</tr></thead>
                <tbody className="divide-y divide-outline-variant font-body text-body-sm text-on-surface">
                  {data.by_kind.map((k) => (
                    <tr key={k.kind}><td className="px-5 py-3 capitalize">{k.kind.replace(/_/g, ' ')}</td><td className="px-5 py-3 tabular-nums">{number.format(k.calls)}</td><td className="px-5 py-3 tabular-nums">{number.format(tokens(k))}</td><td className="px-5 py-3 tabular-nums">{money(k.cost_usd)}</td></tr>
                  ))}
                </tbody>
              </table>
            </section>
          )}
        </>
      )}
    </div>
  );
}

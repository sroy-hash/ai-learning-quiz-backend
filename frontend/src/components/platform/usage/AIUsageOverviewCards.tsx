import { Activity, ArrowDownRight, ArrowUpRight, Cpu, DollarSign, Sparkles } from 'lucide-react';
import {
  formatCompactTokens,
  formatCurrencyUSD,
  formatFullNumber,
  type AIUsageOverview,
} from '@/services/aiUsageService';

interface AIUsageOverviewCardsProps {
  overview: AIUsageOverview;
}

function DeltaPill({ delta }: { delta: number | null }) {
  if (delta === null || !Number.isFinite(delta)) return null;
  const isUp = delta >= 0;
  return (
    <span
      className={`inline-flex items-center gap-0.5 px-2 py-0.5 rounded-full font-label text-[11px] tabular-nums ${
        isUp
          ? 'bg-primary-container text-on-primary-container'
          : 'bg-success-container text-on-success-container'
      }`}
    >
      {isUp ? (
        <ArrowUpRight className="w-3 h-3" aria-hidden="true" />
      ) : (
        <ArrowDownRight className="w-3 h-3" aria-hidden="true" />
      )}
      {Math.abs(delta).toFixed(1)}% vs prior
    </span>
  );
}

export function AIUsageOverviewCards({ overview }: AIUsageOverviewCardsProps) {
  const cards = [
    {
      label: 'Total AI Requests',
      value: formatFullNumber(overview.totalRequests),
      meta: `${formatCompactTokens(overview.totalTokens)} total tokens`,
      delta: overview.previousPeriodAvailable ? overview.requestsDeltaPct : null,
      icon: Activity,
      tone: 'bg-primary-container text-on-primary-container',
    },
    {
      label: 'Total Input Tokens',
      value: formatCompactTokens(overview.inputTokens),
      meta: `${formatFullNumber(overview.inputTokens)} prompt tokens`,
      delta: null,
      icon: Sparkles,
      tone: 'bg-secondary-container text-on-secondary-container',
    },
    {
      label: 'Total Output Tokens',
      value: formatCompactTokens(overview.outputTokens),
      meta: `${formatFullNumber(overview.outputTokens)} generated tokens`,
      delta: null,
      icon: Cpu,
      tone: 'bg-success-container text-on-success-container',
    },
    {
      label: 'Estimated AI Cost',
      value: formatCurrencyUSD(overview.estimatedCost),
      meta: 'Simulated estimate (USD)',
      delta: overview.previousPeriodAvailable ? overview.costDeltaPct : null,
      icon: DollarSign,
      tone: 'bg-warning-container text-on-warning-container',
    },
  ];

  return (
    <section
      aria-label="AI usage summary metrics"
      className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4"
    >
      {cards.map((card) => {
        const IconComp = card.icon;
        return (
          <article
            key={card.label}
            className="bg-surface-container-lowest border border-outline-variant rounded-md p-5 flex flex-col gap-3 shadow-sm"
          >
            <div className="flex items-center justify-between gap-2">
              <span className="font-label text-label-md text-on-surface-variant">{card.label}</span>
              <span className={`w-9 h-9 rounded flex items-center justify-center shrink-0 ${card.tone}`}>
                <IconComp className="w-4 h-4" aria-hidden="true" />
              </span>
            </div>
            <p className="font-display text-headline-lg text-on-surface tabular-nums">
              {card.value}
            </p>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-body text-body-sm text-on-surface-variant">{card.meta}</span>
              <DeltaPill delta={card.delta} />
            </div>
          </article>
        );
      })}
    </section>
  );
}

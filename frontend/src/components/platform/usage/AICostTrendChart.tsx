import { useState } from 'react';
import { formatCurrencyUSD, type AIUsageTrendPoint } from '@/services/aiUsageService';

interface AICostTrendChartProps {
  data: AIUsageTrendPoint[];
}

export function AICostTrendChart({ data }: AICostTrendChartProps) {
  const [activeIdx, setActiveIdx] = useState<number | null>(null);
  const totalCost = data.reduce((sum, d) => sum + d.estimatedCost, 0);
  const maxCost = Math.max(0.01, ...data.map((d) => d.estimatedCost));

  const W = 640;
  const H = 220;
  const PAD_L = 52;
  const PAD_R = 16;
  const PAD_T = 18;
  const PAD_B = 34;
  const innerW = W - PAD_L - PAD_R;
  const innerH = H - PAD_T - PAD_B;
  const labelStride = Math.max(1, Math.ceil(data.length / 7));

  const getX = (idx: number) =>
    data.length <= 1 ? PAD_L + innerW / 2 : PAD_L + (idx / (data.length - 1)) * innerW;
  const getY = (val: number) => PAD_T + innerH - (val / maxCost) * innerH;

  const linePath = data
    .map((pt, idx) => `${idx === 0 ? 'M' : 'L'} ${getX(idx).toFixed(1)} ${getY(pt.estimatedCost).toFixed(1)}`)
    .join(' ');
  const areaPath =
    data.length > 0
      ? `${linePath} L ${getX(data.length - 1).toFixed(1)} ${(PAD_T + innerH).toFixed(1)} L ${getX(0).toFixed(1)} ${(PAD_T + innerH).toFixed(1)} Z`
      : '';

  const activePoint = activeIdx !== null ? data[activeIdx] : null;

  return (
    <article className="bg-surface-container-lowest border border-outline-variant rounded-md p-5 flex flex-col gap-3 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="font-headline text-headline-sm text-on-surface">
            Estimated AI Cost Trends
          </h2>
          <p className="font-body text-body-sm text-on-surface-variant">
            Daily simulated USD cost estimate based on captured model rates
          </p>
        </div>
        {activePoint ? (
          <div className="px-2.5 py-1 rounded bg-secondary-container text-on-secondary-container font-label text-label-sm tabular-nums">
            {activePoint.label}: {formatCurrencyUSD(activePoint.estimatedCost)}
          </div>
        ) : (
          <span className="font-mono text-mono-sm text-secondary tabular-nums">
            {formatCurrencyUSD(totalCost)} total
          </span>
        )}
      </div>

      {data.length === 0 || totalCost === 0 ? (
        <div className="h-[220px] rounded border border-dashed border-outline-variant bg-surface-container-low/40 flex items-center justify-center font-body text-body-sm text-on-surface-variant">
          No estimated AI cost recorded for the selected filters.
        </div>
      ) : (
        <div className="w-full overflow-x-auto">
          <svg
            viewBox={`0 0 ${W} ${H}`}
            className="w-full min-w-[320px] h-[220px]"
            role="img"
            aria-label={`Estimated AI Cost Trends chart showing ${formatCurrencyUSD(totalCost)} total estimated cost across ${data.length} day(s).`}
          >
            <title>Estimated AI Cost Trends</title>
            <desc>Area line chart displaying simulated daily estimated AI cost in USD.</desc>

            {[0, 0.25, 0.5, 0.75, 1].map((frac) => {
              const y = PAD_T + innerH - frac * innerH;
              const tickVal = maxCost * frac;
              return (
                <g key={frac}>
                  <line
                    x1={PAD_L}
                    x2={W - PAD_R}
                    y1={y}
                    y2={y}
                    stroke="#ECEFEF"
                    strokeWidth="1"
                  />
                  <text
                    x={PAD_L - 8}
                    y={y + 4}
                    textAnchor="end"
                    fontSize="10"
                    fill="#5A5F64"
                    className="font-mono"
                  >
                    {tickVal === 0 ? '$0' : `$${tickVal.toFixed(tickVal < 1 ? 2 : 1)}`}
                  </text>
                </g>
              );
            })}

            {areaPath && <path d={areaPath} fill="#3C6E71" fillOpacity="0.14" />}
            {linePath && (
              <path
                d={linePath}
                fill="none"
                stroke="#3C6E71"
                strokeWidth="2.2"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            )}

            {data.map((pt, idx) => {
              const cx = getX(idx);
              const cy = getY(pt.estimatedCost);
              const isActive = activeIdx === idx;
              return (
                <g
                  key={pt.dateKey}
                  tabIndex={0}
                  role="button"
                  aria-label={`${pt.label}: ${formatCurrencyUSD(pt.estimatedCost)}`}
                  onMouseEnter={() => setActiveIdx(idx)}
                  onMouseLeave={() => setActiveIdx(null)}
                  onFocus={() => setActiveIdx(idx)}
                  onBlur={() => setActiveIdx(null)}
                  className="outline-none cursor-pointer"
                >
                  <circle cx={cx} cy={cy} r={10} fill="transparent" />
                  <circle
                    cx={cx}
                    cy={cy}
                    r={isActive ? 5 : 2.8}
                    fill={isActive ? '#284B63' : '#3C6E71'}
                    stroke="#FFFFFF"
                    strokeWidth={isActive ? 2 : 1}
                  />
                  {(idx % labelStride === 0 || idx === data.length - 1) && (
                    <text
                      x={cx}
                      y={H - 12}
                      textAnchor="middle"
                      fontSize="10"
                      fill="#5A5F64"
                    >
                      {pt.label}
                    </text>
                  )}
                </g>
              );
            })}
          </svg>
        </div>
      )}
    </article>
  );
}

import { useState } from 'react';
import { formatFullNumber, type AIUsageTrendPoint } from '@/services/aiUsageService';

interface AIUsageTrendChartProps {
  data: AIUsageTrendPoint[];
}

export function AIUsageTrendChart({ data }: AIUsageTrendChartProps) {
  const [activeIdx, setActiveIdx] = useState<number | null>(null);
  const totalRequests = data.reduce((sum, d) => sum + d.requests, 0);
  const maxRequests = Math.max(1, ...data.map((d) => d.requests));

  const W = 640;
  const H = 220;
  const PAD_L = 40;
  const PAD_R = 16;
  const PAD_T = 18;
  const PAD_B = 34;
  const innerW = W - PAD_L - PAD_R;
  const innerH = H - PAD_T - PAD_B;
  const step = data.length > 0 ? innerW / data.length : innerW;
  const barW = Math.max(4, Math.min(28, step * 0.65));
  const labelStride = Math.max(1, Math.ceil(data.length / 7));

  const activePoint = activeIdx !== null ? data[activeIdx] : null;

  return (
    <article className="bg-surface-container-lowest border border-outline-variant rounded-md p-5 flex flex-col gap-3 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="font-headline text-headline-sm text-on-surface">AI Request Trends</h2>
          <p className="font-body text-body-sm text-on-surface-variant">
            Daily simulated AI requests across the selected range
          </p>
        </div>
        {activePoint ? (
          <div className="px-2.5 py-1 rounded bg-primary-container text-on-primary-container font-label text-label-sm tabular-nums">
            {activePoint.label}: {formatFullNumber(activePoint.requests)} req
          </div>
        ) : (
          <span className="font-mono text-mono-sm text-primary tabular-nums">
            {formatFullNumber(totalRequests)} total
          </span>
        )}
      </div>

      {data.length === 0 || totalRequests === 0 ? (
        <div className="h-[220px] rounded border border-dashed border-outline-variant bg-surface-container-low/40 flex items-center justify-center font-body text-body-sm text-on-surface-variant">
          No AI requests recorded for the selected filters.
        </div>
      ) : (
        <div className="w-full overflow-x-auto">
          <svg
            viewBox={`0 0 ${W} ${H}`}
            className="w-full min-w-[320px] h-[220px]"
            role="img"
            aria-label={`AI Request Trends chart showing ${formatFullNumber(totalRequests)} total requests across ${data.length} day(s).`}
          >
            <title>AI Request Trends</title>
            <desc>Bar chart displaying simulated daily AI request volume.</desc>

            {/* Horizontal grid lines */}
            {[0, 0.25, 0.5, 0.75, 1].map((frac) => {
              const y = PAD_T + innerH - frac * innerH;
              const tickVal = Math.round(maxRequests * frac);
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
                    {tickVal}
                  </text>
                </g>
              );
            })}

            {/* Bars */}
            {data.map((pt, idx) => {
              const barH = pt.requests > 0 ? Math.max(3, (pt.requests / maxRequests) * innerH) : 0;
              const x = PAD_L + idx * step + (step - barW) / 2;
              const y = PAD_T + innerH - barH;
              const isActive = activeIdx === idx;
              return (
                <g
                  key={pt.dateKey}
                  tabIndex={0}
                  role="button"
                  aria-label={`${pt.label}: ${pt.requests} requests`}
                  onMouseEnter={() => setActiveIdx(idx)}
                  onMouseLeave={() => setActiveIdx(null)}
                  onFocus={() => setActiveIdx(idx)}
                  onBlur={() => setActiveIdx(null)}
                  className="outline-none cursor-pointer"
                >
                  <rect
                    x={PAD_L + idx * step}
                    y={PAD_T}
                    width={step}
                    height={innerH}
                    fill="transparent"
                  />
                  <rect
                    x={x}
                    y={y}
                    width={barW}
                    height={barH}
                    rx="3"
                    fill={isActive ? '#3C6E71' : '#284B63'}
                    opacity={activeIdx === null || isActive ? 1 : 0.65}
                  />
                  {(idx % labelStride === 0 || idx === data.length - 1) && (
                    <text
                      x={PAD_L + idx * step + step / 2}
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

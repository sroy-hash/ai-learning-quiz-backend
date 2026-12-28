import type {
  AIModelId,
  AIUsageFeature,
  AIUsageRecord,
  Organisation,
} from '@/types';
import { AI_FEATURE_LABELS, MOCK_MODEL_PRICING } from '@/data/mock/aiUsage';

export type DateRangePreset = 'today' | '7d' | '30d' | 'this_month' | 'custom';

export interface DateRangeFilter {
  preset: DateRangePreset;
  customStart?: string; // YYYY-MM-DD
  customEnd?: string; // YYYY-MM-DD
}

export interface AIUsageOverview {
  totalRequests: number;
  inputTokens: number;
  outputTokens: number;
  totalTokens: number;
  estimatedCost: number;
  previousPeriodAvailable: boolean;
  requestsDeltaPct: number | null;
  costDeltaPct: number | null;
}

export interface AIUsageTrendPoint {
  dateKey: string;
  label: string;
  requests: number;
  inputTokens: number;
  outputTokens: number;
  estimatedCost: number;
}

export interface OrganizationUsageRow {
  orgId: string;
  orgName: string;
  workspace: string;
  initials: string;
  requests: number;
  inputTokens: number;
  outputTokens: number;
  totalTokens: number;
  estimatedCost: number;
}

export interface FeatureUsageRow {
  feature: AIUsageFeature;
  label: string;
  requests: number;
  inputTokens: number;
  outputTokens: number;
  totalTokens: number;
  estimatedCost: number;
  requestSharePct: number;
  costSharePct: number;
}

export interface ModelUsageRow {
  modelId: AIModelId;
  label: string;
  requests: number;
  inputTokens: number;
  outputTokens: number;
  estimatedCost: number;
  inputRatePerMillion: number;
  outputRatePerMillion: number;
}

function safeNonNegative(value: unknown): number {
  if (typeof value !== 'number' || !Number.isFinite(value) || value < 0) return 0;
  return value;
}

/**
 * Single source of truth for simulated cost calculation using captured rates.
 * Formula: (inputTokens / 1e6) * inputRate + (outputTokens / 1e6) * outputRate
 * Retains full floating-point precision; round ONLY when displaying.
 */
export function calculateEstimatedCost(record: {
  inputTokens: number;
  outputTokens: number;
  inputRatePerMillion: number;
  outputRatePerMillion: number;
}): number {
  const inputTokens = safeNonNegative(record.inputTokens);
  const outputTokens = safeNonNegative(record.outputTokens);
  const inputRate = safeNonNegative(record.inputRatePerMillion);
  const outputRate = safeNonNegative(record.outputRatePerMillion);
  const inputCost = (inputTokens / 1_000_000) * inputRate;
  const outputCost = (outputTokens / 1_000_000) * outputRate;
  const total = inputCost + outputCost;
  return Number.isFinite(total) && total >= 0 ? total : 0;
}

export function formatCurrencyUSD(value: number): string {
  const safe = Number.isFinite(value) && value >= 0 ? value : 0;
  if (safe === 0) return '$0.00';
  if (safe < 0.01) return '<$0.01';
  if (safe < 1) return `$${safe.toFixed(4)}`;
  return `$${safe.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

export function formatCompactTokens(value: number): string {
  const safe = safeNonNegative(value);
  if (safe >= 1_000_000) return `${(safe / 1_000_000).toFixed(2)}M`;
  if (safe >= 1_000) return `${(safe / 1_000).toFixed(1)}K`;
  return String(Math.round(safe));
}

export function formatFullNumber(value: number): string {
  return Math.round(safeNonNegative(value)).toLocaleString('en-US');
}

export function toLocalDateKey(date: Date): string {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, '0');
  const d = String(date.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

function parseLocalDateStart(ymd: string): Date | null {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(ymd);
  if (!match) return null;
  const dt = new Date(Number(match[1]), Number(match[2]) - 1, Number(match[3]), 0, 0, 0, 0);
  return Number.isNaN(dt.getTime()) ? null : dt;
}

function startOfLocalDay(date: Date): Date {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate(), 0, 0, 0, 0);
}

function endOfLocalDay(date: Date): Date {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate(), 23, 59, 59, 999);
}

export interface ResolvedDateBounds {
  start: Date;
  end: Date;
  prevStart: Date | null;
  prevEnd: Date | null;
  valid: boolean;
  error?: string;
}

export function resolveDateBounds(
  filter: DateRangeFilter,
  now: Date = new Date()
): ResolvedDateBounds {
  const todayStart = startOfLocalDay(now);
  const todayEnd = endOfLocalDay(now);

  if (filter.preset === 'today') {
    const prev = new Date(todayStart.getTime());
    prev.setDate(prev.getDate() - 1);
    return {
      start: todayStart,
      end: todayEnd,
      prevStart: prev,
      prevEnd: endOfLocalDay(prev),
      valid: true,
    };
  }

  if (filter.preset === '7d') {
    const start = new Date(todayStart.getTime());
    start.setDate(start.getDate() - 6);
    const prevEnd = new Date(start.getTime() - 1);
    const prevStart = startOfLocalDay(new Date(start.getTime()));
    prevStart.setDate(prevStart.getDate() - 7);
    return { start, end: todayEnd, prevStart, prevEnd, valid: true };
  }

  if (filter.preset === '30d') {
    const start = new Date(todayStart.getTime());
    start.setDate(start.getDate() - 29);
    const prevEnd = new Date(start.getTime() - 1);
    const prevStart = startOfLocalDay(new Date(start.getTime()));
    prevStart.setDate(prevStart.getDate() - 30);
    return { start, end: todayEnd, prevStart, prevEnd, valid: true };
  }

  if (filter.preset === 'this_month') {
    const start = new Date(now.getFullYear(), now.getMonth(), 1, 0, 0, 0, 0);
    const dayCount = now.getDate();
    const prevEnd = new Date(start.getTime() - 1);
    const prevStart = new Date(now.getFullYear(), now.getMonth() - 1, 1, 0, 0, 0, 0);
    const prevCappedEnd = new Date(
      prevStart.getFullYear(),
      prevStart.getMonth(),
      Math.min(dayCount, prevEnd.getDate()),
      23,
      59,
      59,
      999
    );
    return { start, end: todayEnd, prevStart, prevEnd: prevCappedEnd, valid: true };
  }

  // Custom date range
  const cs = filter.customStart ? parseLocalDateStart(filter.customStart) : null;
  const ce = filter.customEnd ? parseLocalDateStart(filter.customEnd) : null;
  if (!cs || !ce) {
    return {
      start: todayStart,
      end: todayEnd,
      prevStart: null,
      prevEnd: null,
      valid: false,
      error: 'Select both a valid start date and end date.',
    };
  }
  if (cs.getTime() > ce.getTime()) {
    return {
      start: cs,
      end: endOfLocalDay(ce),
      prevStart: null,
      prevEnd: null,
      valid: false,
      error: 'Start date cannot be after end date.',
    };
  }

  const end = endOfLocalDay(ce);
  const spanDays = Math.round((end.getTime() - cs.getTime()) / 86_400_000) + 1;
  const prevEnd = new Date(cs.getTime() - 1);
  const prevStart = startOfLocalDay(new Date(cs.getTime()));
  prevStart.setDate(prevStart.getDate() - spanDays);

  return { start: cs, end, prevStart, prevEnd, valid: true };
}

export function filterAIUsageRecords(
  records: AIUsageRecord[],
  bounds: ResolvedDateBounds,
  orgId: string | 'all'
): AIUsageRecord[] {
  if (!bounds.valid) return [];
  const startMs = bounds.start.getTime();
  const endMs = bounds.end.getTime();

  return records.filter((r) => {
    if (orgId !== 'all' && r.orgId !== orgId) return false;
    const t = new Date(r.timestamp).getTime();
    if (!Number.isFinite(t)) return false;
    return t >= startMs && t <= endMs;
  });
}

function pctDelta(current: number, previous: number): number | null {
  if (!Number.isFinite(previous) || previous <= 0) return null;
  return Number((((current - previous) / previous) * 100).toFixed(1));
}

export function getAIUsageOverview(
  records: AIUsageRecord[],
  allRecords: AIUsageRecord[],
  bounds: ResolvedDateBounds,
  orgId: string | 'all'
): AIUsageOverview {
  let inputTokens = 0;
  let outputTokens = 0;
  let estimatedCost = 0;

  for (const r of records) {
    inputTokens += safeNonNegative(r.inputTokens);
    outputTokens += safeNonNegative(r.outputTokens);
    estimatedCost += calculateEstimatedCost(r);
  }

  let previousPeriodAvailable = false;
  let requestsDeltaPct: number | null = null;
  let costDeltaPct: number | null = null;

  if (bounds.valid && bounds.prevStart && bounds.prevEnd) {
    const prevRecords = filterAIUsageRecords(
      allRecords,
      { start: bounds.prevStart, end: bounds.prevEnd, prevStart: null, prevEnd: null, valid: true },
      orgId
    );
    if (prevRecords.length > 0) {
      previousPeriodAvailable = true;
      const prevCost = prevRecords.reduce((sum, r) => sum + calculateEstimatedCost(r), 0);
      requestsDeltaPct = pctDelta(records.length, prevRecords.length);
      costDeltaPct = pctDelta(estimatedCost, prevCost);
    }
  }

  return {
    totalRequests: records.length,
    inputTokens,
    outputTokens,
    totalTokens: inputTokens + outputTokens,
    estimatedCost,
    previousPeriodAvailable,
    requestsDeltaPct,
    costDeltaPct,
  };
}

export function getAIUsageTrends(
  records: AIUsageRecord[],
  bounds: ResolvedDateBounds
): AIUsageTrendPoint[] {
  if (!bounds.valid) return [];

  const buckets = new Map<string, AIUsageTrendPoint>();
  const cursor = startOfLocalDay(bounds.start);
  const last = startOfLocalDay(bounds.end);

  // Cap bucket count for very wide custom ranges to keep chart readable
  let guard = 0;
  while (cursor.getTime() <= last.getTime() && guard < 180) {
    const key = toLocalDateKey(cursor);
    const label = cursor.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
    buckets.set(key, {
      dateKey: key,
      label,
      requests: 0,
      inputTokens: 0,
      outputTokens: 0,
      estimatedCost: 0,
    });
    cursor.setDate(cursor.getDate() + 1);
    guard += 1;
  }

  for (const r of records) {
    const dt = new Date(r.timestamp);
    if (Number.isNaN(dt.getTime())) continue;
    const key = toLocalDateKey(dt);
    const bucket = buckets.get(key);
    if (!bucket) continue;
    bucket.requests += 1;
    bucket.inputTokens += safeNonNegative(r.inputTokens);
    bucket.outputTokens += safeNonNegative(r.outputTokens);
    bucket.estimatedCost += calculateEstimatedCost(r);
  }

  return Array.from(buckets.values());
}

export function getOrganizationUsage(
  records: AIUsageRecord[],
  organisations: Organisation[],
  orgFilter: string | 'all'
): OrganizationUsageRow[] {
  const targetOrgs =
    orgFilter === 'all' ? organisations : organisations.filter((o) => o.id === orgFilter);

  const map = new Map<string, OrganizationUsageRow>();
  for (const org of targetOrgs) {
    map.set(org.id, {
      orgId: org.id,
      orgName: org.name,
      workspace: org.workspace,
      initials: org.initials,
      requests: 0,
      inputTokens: 0,
      outputTokens: 0,
      totalTokens: 0,
      estimatedCost: 0,
    });
  }

  for (const r of records) {
    const row = map.get(r.orgId);
    if (!row) continue;
    const input = safeNonNegative(r.inputTokens);
    const output = safeNonNegative(r.outputTokens);
    row.requests += 1;
    row.inputTokens += input;
    row.outputTokens += output;
    row.totalTokens += input + output;
    row.estimatedCost += calculateEstimatedCost(r);
  }

  return Array.from(map.values());
}

export function getFeatureUsage(records: AIUsageRecord[]): FeatureUsageRow[] {
  const features: AIUsageFeature[] = [
    'ai_tutor',
    'quiz_generation',
    'question_regeneration',
    'assignment_generation',
    'ai_grading',
    'ai_quality_evaluation',
  ];

  const map = new Map<AIUsageFeature, Omit<FeatureUsageRow, 'requestSharePct' | 'costSharePct'>>();
  for (const feature of features) {
    map.set(feature, {
      feature,
      label: AI_FEATURE_LABELS[feature],
      requests: 0,
      inputTokens: 0,
      outputTokens: 0,
      totalTokens: 0,
      estimatedCost: 0,
    });
  }

  let totalRequests = 0;
  let totalCost = 0;

  for (const r of records) {
    const entry = map.get(r.feature);
    if (!entry) continue;
    const input = safeNonNegative(r.inputTokens);
    const output = safeNonNegative(r.outputTokens);
    const cost = calculateEstimatedCost(r);
    entry.requests += 1;
    entry.inputTokens += input;
    entry.outputTokens += output;
    entry.totalTokens += input + output;
    entry.estimatedCost += cost;
    totalRequests += 1;
    totalCost += cost;
  }

  return Array.from(map.values())
    .map((entry) => ({
      ...entry,
      requestSharePct: totalRequests > 0 ? (entry.requests / totalRequests) * 100 : 0,
      costSharePct: totalCost > 0 ? (entry.estimatedCost / totalCost) * 100 : 0,
    }))
    .sort((a, b) => b.estimatedCost - a.estimatedCost || b.requests - a.requests);
}

export function getModelUsage(records: AIUsageRecord[]): ModelUsageRow[] {
  const modelIds: AIModelId[] = [
    'meridian-flash-demo',
    'meridian-pro-demo',
    'meridian-eval-demo',
  ];
  const map = new Map<AIModelId, ModelUsageRow>();

  for (const modelId of modelIds) {
    const p = MOCK_MODEL_PRICING[modelId];
    map.set(modelId, {
      modelId,
      label: p.label,
      requests: 0,
      inputTokens: 0,
      outputTokens: 0,
      estimatedCost: 0,
      inputRatePerMillion: p.inputRatePerMillion,
      outputRatePerMillion: p.outputRatePerMillion,
    });
  }

  for (const r of records) {
    const existing = map.get(r.modelId);
    if (existing) {
      existing.requests += 1;
      existing.inputTokens += safeNonNegative(r.inputTokens);
      existing.outputTokens += safeNonNegative(r.outputTokens);
      existing.estimatedCost += calculateEstimatedCost(r);
    }
  }

  return Array.from(map.values()).sort(
    (a, b) => b.estimatedCost - a.estimatedCost || b.requests - a.requests
  );
}

export function createAIUsageRecord(params: {
  operationId: string;
  orgId: string;
  accountId: string;
  courseId?: string;
  feature: AIUsageFeature;
  modelId: AIModelId;
  inputTokens: number;
  outputTokens: number;
  timestamp?: string;
}): AIUsageRecord {
  const pricing = MOCK_MODEL_PRICING[params.modelId];
  return {
    id: `aiu-${params.operationId}`,
    operationId: params.operationId,
    orgId: params.orgId,
    accountId: params.accountId,
    courseId: params.courseId,
    feature: params.feature,
    modelId: params.modelId,
    inputTokens: Math.max(0, Math.round(params.inputTokens)),
    outputTokens: Math.max(0, Math.round(params.outputTokens)),
    timestamp: params.timestamp ?? new Date().toISOString(),
    inputRatePerMillion: pricing.inputRatePerMillion,
    outputRatePerMillion: pricing.outputRatePerMillion,
  };
}

import type { AIModelId, AIModelPricing, AIUsageFeature, AIUsageRecord } from '@/types';

/**
 * Centralized illustrative demonstration pricing (USD per 1M tokens).
 * These rates are fictional mock values — NOT official provider pricing or real billing.
 */
export const MOCK_MODEL_PRICING: Record<AIModelId, AIModelPricing> = {
  'meridian-flash-demo': {
    modelId: 'meridian-flash-demo',
    label: 'meridian-flash-demo',
    inputRatePerMillion: 0.3,
    outputRatePerMillion: 1.2,
    currency: 'USD',
    note: 'Fast conversational & regeneration mock tier',
  },
  'meridian-pro-demo': {
    modelId: 'meridian-pro-demo',
    label: 'meridian-pro-demo',
    inputRatePerMillion: 1.25,
    outputRatePerMillion: 5.0,
    currency: 'USD',
    note: 'Quiz & assignment generation mock tier',
  },
  'meridian-eval-demo': {
    modelId: 'meridian-eval-demo',
    label: 'meridian-eval-demo',
    inputRatePerMillion: 0.6,
    outputRatePerMillion: 2.4,
    currency: 'USD',
    note: 'Evaluation & grading mock tier',
  },
};

export const AI_FEATURE_LABELS: Record<AIUsageFeature, string> = {
  ai_tutor: 'AI Tutor',
  quiz_generation: 'Quiz Generation',
  question_regeneration: 'Question Regeneration',
  assignment_generation: 'Assignment Generation',
  ai_grading: 'AI Grading',
  ai_quality_evaluation: 'AI Quality Evaluation',
};

/**
 * Generates a deterministic historical dataset covering the previous 60 calendar
 * days relative to `referenceDate` (the browser date at first initialization / migration).
 * Never generates future timestamps. Never called again on subsequent refreshes once saved.
 *
 * - `nisum`: rich multi-feature, multi-model historical activity
 * - `meridian`: separate smaller activity
 * - `nova`: intentionally ZERO records
 */
export function buildInitialAIUsageRecords(referenceDate: Date = new Date()): AIUsageRecord[] {
  const nowMs = referenceDate.getTime();
  const baseDay = new Date(
    referenceDate.getFullYear(),
    referenceDate.getMonth(),
    referenceDate.getDate(),
    9,
    0,
    0,
    0
  );

  const records: AIUsageRecord[] = [];
  let seq = 1;

  const pushRecord = (params: {
    daysAgo: number;
    hourOffset: number;
    orgId: string;
    accountId: string;
    courseId: string;
    feature: AIUsageFeature;
    modelId: AIModelId;
    inputTokens: number;
    outputTokens: number;
  }) => {
    const dt = new Date(baseDay.getTime());
    dt.setDate(dt.getDate() - params.daysAgo);
    dt.setHours(Math.min(23, Math.max(0, 8 + params.hourOffset)), (seq * 17) % 59, 0, 0);
    // Guarantee zero future timestamps even for daysAgo === 0
    if (dt.getTime() > nowMs) {
      dt.setTime(Math.max(dt.getTime() - 12 * 3600 * 1000, nowMs - (seq * 90_000) % 3600_000 - 60_000));
    }

    const pricing = MOCK_MODEL_PRICING[params.modelId];
    const id = `aiu-seed-${String(seq).padStart(4, '0')}`;
    records.push({
      id,
      operationId: `op-seed-${params.orgId}-${String(seq).padStart(4, '0')}`,
      orgId: params.orgId,
      accountId: params.accountId,
      courseId: params.courseId,
      feature: params.feature,
      modelId: params.modelId,
      inputTokens: params.inputTokens,
      outputTokens: params.outputTokens,
      timestamp: dt.toISOString(),
      inputRatePerMillion: pricing.inputRatePerMillion,
      outputRatePerMillion: pricing.outputRatePerMillion,
    });
    seq += 1;
  };

  // Deterministic pattern covering days 0..59 (today + last 7 + last 30 + previous 30)
  for (let d = 0; d < 60; d += 1) {
    // Ensure today (d === 0) has meaningful activity for both Nisum & Meridian
    const isToday = d === 0;
    const isRecent = d <= 6;

    // Nisum Consulting Pvt Ltd — AI Tutor (daily active)
    const nisumTutorCount = isToday ? 3 : d % 3 === 0 ? 2 : 1;
    for (let i = 0; i < nisumTutorCount; i += 1) {
      const learnerIds = ['u-learner', 'u-learner-2', 'u-learner-3', 'u-learner-6'];
      const courses = ['c1', 'c2', 'c3'];
      pushRecord({
        daysAgo: d,
        hourOffset: (i * 2) % 8,
        orgId: 'nisum',
        accountId: learnerIds[(d + i) % learnerIds.length],
        courseId: courses[(d + i) % courses.length],
        feature: 'ai_tutor',
        modelId: 'meridian-flash-demo',
        inputTokens: 1800 + ((d * 137 + i * 211) % 2400),
        outputTokens: 680 + ((d * 91 + i * 163) % 1100),
      });
    }

    // Nisum — Quiz Generation (every 3 days + recent)
    if (isToday || d % 3 === 0) {
      pushRecord({
        daysAgo: d,
        hourOffset: 3,
        orgId: 'nisum',
        accountId: d % 2 === 0 ? 'u-trainer' : 'u-trainer-2',
        courseId: d % 2 === 0 ? 'c1' : 'c2',
        feature: 'quiz_generation',
        modelId: 'meridian-pro-demo',
        inputTokens: 14500 + ((d * 431) % 9000),
        outputTokens: 4800 + ((d * 277) % 3400),
      });
    }

    // Nisum — Question Regeneration (every 4 days)
    if (d % 4 === 1 || isToday) {
      pushRecord({
        daysAgo: d,
        hourOffset: 4,
        orgId: 'nisum',
        accountId: 'u-trainer',
        courseId: 'c1',
        feature: 'question_regeneration',
        modelId: 'meridian-flash-demo',
        inputTokens: 3200 + ((d * 199) % 1900),
        outputTokens: 980 + ((d * 113) % 700),
      });
    }

    // Nisum — Assignment Generation (every 6 days)
    if (d % 6 === 2) {
      pushRecord({
        daysAgo: d,
        hourOffset: 5,
        orgId: 'nisum',
        accountId: 'u-trainer-2',
        courseId: 'c3',
        feature: 'assignment_generation',
        modelId: 'meridian-pro-demo',
        inputTokens: 11200 + ((d * 353) % 6200),
        outputTokens: 3900 + ((d * 211) % 2400),
      });
    }

    // Nisum — AI Grading (every 5 days)
    if (d % 5 === 0) {
      pushRecord({
        daysAgo: d,
        hourOffset: 6,
        orgId: 'nisum',
        accountId: 'u-trainer',
        courseId: 'c1',
        feature: 'ai_grading',
        modelId: 'meridian-eval-demo',
        inputTokens: 8600 + ((d * 293) % 4500),
        outputTokens: 2100 + ((d * 149) % 1400),
      });
    }

    // Nisum — AI Quality Evaluation (weekly)
    if (d % 7 === 0) {
      pushRecord({
        daysAgo: d,
        hourOffset: 7,
        orgId: 'nisum',
        accountId: 'u-trainer',
        courseId: 'c1',
        feature: 'ai_quality_evaluation',
        modelId: 'meridian-eval-demo',
        inputTokens: 38000 + ((d * 701) % 18000),
        outputTokens: 9400 + ((d * 307) % 4200),
      });
    }

    // Meridian AI Academy — separate smaller dataset (no records for Nova Learning Labs!)
    if (isToday || d % 2 === 0 || isRecent) {
      pushRecord({
        daysAgo: d,
        hourOffset: 2,
        orgId: 'meridian',
        accountId: d % 2 === 0 ? 'u-learner-2' : 'u-learner-4',
        courseId: d % 3 === 0 ? 'ma-c2' : 'ma-c1',
        feature: 'ai_tutor',
        modelId: 'meridian-flash-demo',
        inputTokens: 1400 + ((d * 109) % 1600),
        outputTokens: 540 + ((d * 73) % 850),
      });
    }

    if (d % 5 === 1 || isToday) {
      pushRecord({
        daysAgo: d,
        hourOffset: 4,
        orgId: 'meridian',
        accountId: 'u-learner', // Asha is trainer in Meridian AI Academy
        courseId: 'ma-c1',
        feature: d % 10 === 1 ? 'ai_quality_evaluation' : 'quiz_generation',
        modelId: d % 10 === 1 ? 'meridian-eval-demo' : 'meridian-pro-demo',
        inputTokens: 9800 + ((d * 251) % 4800),
        outputTokens: 2900 + ((d * 131) % 1800),
      });
    }
  }

  return records;
}

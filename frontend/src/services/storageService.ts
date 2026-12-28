import type { AIUsageRecord, AppDataState, AuthSession, OrganisationMembership, UserProfile } from '@/types';
import { CURRENT_SCHEMA_VERSION, createSeedAppData } from '@/data/mock';
import { buildInitialAIUsageRecords } from '@/data/mock/aiUsage';
import { SEED_MEMBERSHIPS } from '@/data/mock/memberships';
import {
  SEED_MERIDIAN_ACADEMY_ATTEMPTS,
  SEED_MERIDIAN_ACADEMY_COURSES,
  SEED_MERIDIAN_ACADEMY_QUIZZES,
  SEED_PLATFORM_ORGANISATIONS,
} from '@/data/mock/organizations';
import { SEED_USERS } from '@/data/mock/users';

export const APP_DATA_STORAGE_KEY = 'meridian_app_data_v1';
export const AUTH_SESSION_STORAGE_KEY = 'meridian_auth_session_v1';

/**
 * Backward-compatible, idempotent migration from v1 stored mock data to v2.
 * - Preserves all user-created courses, quizzes, attempts, assignments, submissions,
 *   grades, progress, custom profiles, and deactivated account states.
 * - Never grants is_superadmin to an existing unrelated account on ID/email collision.
 * - Never recreates intentionally removed memberships once schemaVersion >= 2.
 */
export function migrateAppData(raw: unknown): AppDataState {
  if (!raw || typeof raw !== 'object') {
    return createSeedAppData();
  }

  const parsed = raw as Partial<AppDataState> & Record<string, unknown>;
  const seed = createSeedAppData();
  const prevVersion = typeof parsed.schemaVersion === 'number' ? parsed.schemaVersion : 1;

  // Strip deprecated AI usage/cost counters cleanly
  const {
    aiRequestsCount: _a,
    aiInputTokens: _b,
    aiOutputTokens: _c,
    ...rest
  } = parsed;
  void _a;
  void _b;
  void _c;

  // Ensure organisations (preserve existing custom orgs)
  const organisations = Array.isArray(rest.organisations) ? [...rest.organisations] : [...seed.organisations];
  const orgIds = new Set(organisations.map((o) => o.id));
  for (const seedOrg of SEED_PLATFORM_ORGANISATIONS) {
    if (!orgIds.has(seedOrg.id)) {
      organisations.push(seedOrg);
      orgIds.add(seedOrg.id);
    }
  }

  // Ensure members & backfill permission/status fields without overwriting existing states
  const rawMembers: UserProfile[] = Array.isArray(rest.members) ? [...rest.members] : [...seed.members];
  const members: UserProfile[] = rawMembers.map((m) => ({
    ...m,
    is_superadmin: m.is_superadmin === true,
    accountStatus:
      m.accountStatus ?? (m.status === 'Inactive' ? 'Inactive' : 'Active'),
    password: m.password ?? 'password123',
  }));

  // Add Super Admin demo account only if neither ID nor email collides with an unrelated account
  const superAdminSeed = SEED_USERS.find((u) => u.id === 'u-superadmin');
  if (superAdminSeed) {
    const idExists = members.some((m) => m.id === superAdminSeed.id);
    const emailExists = members.some(
      (m) => m.email.toLowerCase() === superAdminSeed.email.toLowerCase()
    );
    if (!idExists && !emailExists) {
      members.unshift(superAdminSeed);
    }
  }

  // One-time v1 -> v2 seed additions (never undo removals or reactivate accounts on refresh)
  const courses = Array.isArray(rest.courses) ? [...rest.courses] : [...seed.courses];
  const quizzes = Array.isArray(rest.quizzes) ? [...rest.quizzes] : [...seed.quizzes];
  const attempts = Array.isArray(rest.attempts) ? [...rest.attempts] : [...seed.attempts];
  let memberships: OrganisationMembership[] = Array.isArray(rest.memberships)
    ? [...rest.memberships]
    : [];

  if (prevVersion < 2) {
    // Add inactive demo account if absent
    const inactiveSeed = SEED_USERS.find((u) => u.id === 'u-inactive');
    if (
      inactiveSeed &&
      !members.some(
        (m) =>
          m.id === inactiveSeed.id ||
          m.email.toLowerCase() === inactiveSeed.email.toLowerCase()
      )
    ) {
      members.push(inactiveSeed);
    }

    // Add Meridian AI Academy demo courses/quizzes/attempts if absent
    const courseIds = new Set(courses.map((c) => c.id));
    for (const mc of SEED_MERIDIAN_ACADEMY_COURSES) {
      if (!courseIds.has(mc.id)) {
        courses.push(mc);
        courseIds.add(mc.id);
      }
    }

    const quizIds = new Set(quizzes.map((q) => q.id));
    for (const mq of SEED_MERIDIAN_ACADEMY_QUIZZES) {
      if (!quizIds.has(mq.id)) {
        quizzes.push(mq);
        quizIds.add(mq.id);
      }
    }

    const attemptIds = new Set(attempts.map((a) => a.id));
    for (const ma of SEED_MERIDIAN_ACADEMY_ATTEMPTS) {
      if (!attemptIds.has(ma.id)) {
        attempts.push(ma);
        attemptIds.add(ma.id);
      }
    }

    // Backfill memberships from legacy user.orgId/role + seed multi-org memberships
    const memKey = (userId: string, orgId: string) => `${userId}::${orgId}`;
    const existingKeys = new Set(memberships.map((m) => memKey(m.userId, m.orgId)));
    const existingIds = new Set(memberships.map((m) => m.id));

    for (const m of members) {
      if (m.is_superadmin) continue;
      if (m.orgId && m.role && !existingKeys.has(memKey(m.id, m.orgId))) {
        const id = `mem-${m.id}-${m.orgId}`;
        if (!existingIds.has(id)) {
          memberships.push({
            id,
            userId: m.id,
            orgId: m.orgId,
            role: m.role,
            joinedAt: m.joinedAt || 'Jan 01, 2025',
          });
          existingKeys.add(memKey(m.id, m.orgId));
          existingIds.add(id);
        }
      }
    }

    for (const sm of SEED_MEMBERSHIPS) {
      if (!existingIds.has(sm.id) && !existingKeys.has(memKey(sm.userId, sm.orgId))) {
        // Only add membership if both user and org exist
        if (members.some((u) => u.id === sm.userId) && orgIds.has(sm.orgId)) {
          memberships.push(sm);
          existingIds.add(sm.id);
          existingKeys.add(memKey(sm.userId, sm.orgId));
        }
      }
    }
  } else {
    // Deduplicate only by exact id to stay safe
    const seen = new Set<string>();
    memberships = memberships.filter((m) => {
      if (seen.has(m.id)) return false;
      seen.add(m.id);
      return true;
    });
  }

  // Drop retired /settings/usage notifications safely and tag legacy orgId if absent
  const notifications = (Array.isArray(rest.notifications) ? rest.notifications : seed.notifications)
    .filter((n) => n.targetPath !== '/settings/usage')
    .map((n) => (n.orgId ? n : { ...n, orgId: 'nisum' }));

  const activities = (Array.isArray(rest.activities) ? rest.activities : seed.activities).map((a) =>
    a.orgId ? a : { ...a, orgId: 'nisum' }
  );

  // One-time v1/v2 -> v3 AI usage dataset initialization (relative to initial migration date).
  // Never duplicates or regenerates records on subsequent refreshes.
  const isValidUsageRecord = (rec: unknown): rec is AIUsageRecord => {
    if (!rec || typeof rec !== 'object') return false;
    const r = rec as Partial<AIUsageRecord>;
    return (
      typeof r.id === 'string' &&
      typeof r.operationId === 'string' &&
      typeof r.orgId === 'string' &&
      typeof r.feature === 'string' &&
      typeof r.modelId === 'string' &&
      typeof r.timestamp === 'string' &&
      typeof r.inputTokens === 'number' &&
      Number.isFinite(r.inputTokens) &&
      typeof r.outputTokens === 'number' &&
      Number.isFinite(r.outputTokens) &&
      typeof r.inputRatePerMillion === 'number' &&
      typeof r.outputRatePerMillion === 'number'
    );
  };

  let aiUsageRecords: AIUsageRecord[];
  if (prevVersion < 3 || !Array.isArray(rest.aiUsageRecords)) {
    const existingValid = Array.isArray(rest.aiUsageRecords)
      ? rest.aiUsageRecords.filter(isValidUsageRecord)
      : [];
    const seenOps = new Set(existingValid.map((r) => r.operationId));
    const seeded = buildInitialAIUsageRecords();
    aiUsageRecords = [...existingValid];
    for (const sr of seeded) {
      if (!seenOps.has(sr.operationId)) {
        aiUsageRecords.push(sr);
        seenOps.add(sr.operationId);
      }
    }
  } else {
    const seenOps = new Set<string>();
    aiUsageRecords = [];
    for (const rawRec of rest.aiUsageRecords) {
      if (!isValidUsageRecord(rawRec)) continue;
      if (seenOps.has(rawRec.operationId)) continue;
      seenOps.add(rawRec.operationId);
      aiUsageRecords.push(rawRec);
    }
  }

  return {
    schemaVersion: CURRENT_SCHEMA_VERSION,
    organisations,
    activeOrgId:
      typeof rest.activeOrgId === 'string' && orgIds.has(rest.activeOrgId)
        ? rest.activeOrgId
        : 'nisum',
    memberships,
    members,
    courses,
    topics: Array.isArray(rest.topics) ? rest.topics : seed.topics,
    materials: Array.isArray(rest.materials) ? rest.materials : seed.materials,
    quizzes,
    attempts,
    assignments: Array.isArray(rest.assignments) ? rest.assignments : seed.assignments,
    submissions: Array.isArray(rest.submissions) ? rest.submissions : seed.submissions,
    invitations: Array.isArray(rest.invitations) ? rest.invitations : seed.invitations,
    notifications,
    activities,
    tutorConversations: Array.isArray(rest.tutorConversations)
      ? rest.tutorConversations
      : seed.tutorConversations,
    evaluationRuns: Array.isArray(rest.evaluationRuns) ? rest.evaluationRuns : seed.evaluationRuns,
    weakTopics: Array.isArray(rest.weakTopics) ? rest.weakTopics : seed.weakTopics,
    strongTopics: Array.isArray(rest.strongTopics) ? rest.strongTopics : seed.strongTopics,
    aiUsageRecords,
  };
}

export function loadAppData(): AppDataState | null {
  try {
    const raw = window.localStorage.getItem(APP_DATA_STORAGE_KEY);
    if (!raw) return null;
    return migrateAppData(JSON.parse(raw));
  } catch {
    return null;
  }
}

export function saveAppData(data: AppDataState): void {
  try {
    window.localStorage.setItem(APP_DATA_STORAGE_KEY, JSON.stringify(data));
  } catch {
    // Ignore storage quota errors in demo mode
  }
}

export function loadAuthSession(): AuthSession | null {
  try {
    const raw = window.localStorage.getItem(AUTH_SESSION_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as AuthSession;
    if (!parsed?.isAuthenticated || !parsed?.userId) return null;
    return {
      isAuthenticated: true,
      userId: parsed.userId,
      selectedOrgId: parsed.selectedOrgId ?? null,
      viewAs: parsed.viewAs ?? null,
    };
  } catch {
    return null;
  }
}

export function saveAuthSession(session: AuthSession | null): void {
  try {
    if (session) {
      window.localStorage.setItem(AUTH_SESSION_STORAGE_KEY, JSON.stringify(session));
    } else {
      window.localStorage.removeItem(AUTH_SESSION_STORAGE_KEY);
    }
  } catch {
    // Ignore storage errors
  }
}

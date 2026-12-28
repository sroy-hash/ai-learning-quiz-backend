import type { AppDataState } from '@/types';
import { SEED_ORGANISATIONS, SEED_USERS, SEED_INVITATIONS } from './users';
import { SEED_COURSES } from './courses';
import { SEED_MATERIALS, SEED_TOPICS } from './materials';
import { SEED_ATTEMPTS, SEED_QUIZZES } from './quizzes';
import { SEED_ASSIGNMENTS, SEED_SUBMISSIONS } from './assignments';
import { SEED_MEMBERSHIPS } from './memberships';
import {
  SEED_MERIDIAN_ACADEMY_ATTEMPTS,
  SEED_MERIDIAN_ACADEMY_COURSES,
  SEED_MERIDIAN_ACADEMY_QUIZZES,
} from './organizations';
import {
  SEED_ACTIVITIES,
  SEED_EVALUATION_RUNS,
  SEED_NOTIFICATIONS,
  SEED_STRONG_TOPICS,
  SEED_TUTOR_CONVERSATIONS,
  SEED_WEAK_TOPICS,
} from './extras';

import { buildInitialAIUsageRecords } from './aiUsage';
export { SEED_CITATIONS } from './extras';
export const CURRENT_SCHEMA_VERSION = 3;

export function createSeedAppData(): AppDataState {
  return {
    schemaVersion: CURRENT_SCHEMA_VERSION,
    organisations: SEED_ORGANISATIONS,
    activeOrgId: 'nisum',
    memberships: SEED_MEMBERSHIPS,
    members: SEED_USERS,
    courses: [...SEED_COURSES, ...SEED_MERIDIAN_ACADEMY_COURSES],
    topics: SEED_TOPICS,
    materials: SEED_MATERIALS,
    quizzes: [...SEED_QUIZZES, ...SEED_MERIDIAN_ACADEMY_QUIZZES],
    attempts: [...SEED_ATTEMPTS, ...SEED_MERIDIAN_ACADEMY_ATTEMPTS],
    assignments: SEED_ASSIGNMENTS,
    submissions: SEED_SUBMISSIONS,
    invitations: SEED_INVITATIONS,
    notifications: SEED_NOTIFICATIONS,
    activities: SEED_ACTIVITIES,
    tutorConversations: SEED_TUTOR_CONVERSATIONS,
    evaluationRuns: SEED_EVALUATION_RUNS,
    weakTopics: SEED_WEAK_TOPICS,
    strongTopics: SEED_STRONG_TOPICS,
    aiUsageRecords: buildInitialAIUsageRecords(),
  };
}

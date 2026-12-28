import type { OrganisationMembership } from '@/types';

/**
 * Normalized account-to-organisation memberships.
 * Note: Super Admin (`u-superadmin`) intentionally has ZERO memberships.
 * Multi-org examples:
 * - Rohan Mehta (`u-trainer`): trainer in Nisum, admin in Meridian AI Academy
 * - Asha Kulkarni (`u-learner`): learner in Nisum, trainer in Meridian AI Academy
 * - Vikram Rao (`u-learner-2`): learner in Nisum, learner in Meridian AI Academy
 * - Nova Learning Labs (`nova`): intentionally empty (0 memberships)
 */
export const SEED_MEMBERSHIPS: OrganisationMembership[] = [
  { id: 'mem-admin-nisum', userId: 'u-admin', orgId: 'nisum', role: 'admin', joinedAt: 'Jan 12, 2025' },
  { id: 'mem-trainer-nisum', userId: 'u-trainer', orgId: 'nisum', role: 'trainer', joinedAt: 'Feb 04, 2025' },
  { id: 'mem-trainer-meridian', userId: 'u-trainer', orgId: 'meridian', role: 'admin', joinedAt: 'Mar 04, 2025' },
  { id: 'mem-trainer2-nisum', userId: 'u-trainer-2', orgId: 'nisum', role: 'trainer', joinedAt: 'Mar 19, 2025' },
  { id: 'mem-learner-nisum', userId: 'u-learner', orgId: 'nisum', role: 'learner', joinedAt: 'Aug 18, 2025' },
  { id: 'mem-learner-meridian', userId: 'u-learner', orgId: 'meridian', role: 'trainer', joinedAt: 'Nov 01, 2025' },
  { id: 'mem-learner2-nisum', userId: 'u-learner-2', orgId: 'nisum', role: 'learner', joinedAt: 'Aug 20, 2025' },
  { id: 'mem-learner2-meridian', userId: 'u-learner-2', orgId: 'meridian', role: 'learner', joinedAt: 'Nov 10, 2025' },
  { id: 'mem-learner3-nisum', userId: 'u-learner-3', orgId: 'nisum', role: 'learner', joinedAt: 'Sep 02, 2025' },
  { id: 'mem-learner4-nisum', userId: 'u-learner-4', orgId: 'nisum', role: 'learner', joinedAt: 'Sep 05, 2025' },
  { id: 'mem-learner4-meridian', userId: 'u-learner-4', orgId: 'meridian', role: 'learner', joinedAt: 'Nov 12, 2025' },
  { id: 'mem-learner5-nisum', userId: 'u-learner-5', orgId: 'nisum', role: 'learner', joinedAt: 'Sep 11, 2025' },
  { id: 'mem-learner6-nisum', userId: 'u-learner-6', orgId: 'nisum', role: 'learner', joinedAt: 'Sep 14, 2025' },
  { id: 'mem-inactive-nisum', userId: 'u-inactive', orgId: 'nisum', role: 'learner', joinedAt: 'Jul 02, 2025' },
];

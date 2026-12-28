import type {
  AccountStatus,
  AppDataState,
  Organisation,
  OrganisationMembership,
  QuizAttempt,
  UserProfile,
  ViewAsContext,
} from '@/types';
import { computeInitials, isAccountActive } from './authService';

/**
 * Modular frontend-only mock service for the Super Admin Platform Console.
 * Future backend integration endpoints (for reference only — zero live HTTP calls):
 * - GET    /platform/overview
 * - GET    /platform/organizations?q=
 * - POST   /platform/organizations
 * - GET    /platform/users?q=
 * - PATCH  /platform/users/{id}
 * - Headers: X-Organization-Id, X-View-As
 */

export interface PlatformOverviewStats {
  totalOrganizations: number;
  totalAccounts: number;
  totalCourses: number;
  totalQuizzes: number;
}

export interface OrganizationRow {
  id: string;
  name: string;
  workspace: string;
  initials: string;
  membersCount: number;
  coursesCount: number;
  createdAt?: string;
}

export interface PlatformAccountRow {
  account: UserProfile;
  memberships: Array<{
    membership: OrganisationMembership;
    orgName: string;
  }>;
  status: AccountStatus;
  canViewAs: boolean;
  canToggleStatus: boolean;
}

function wait(ms: number): Promise<void> {
  return new Promise((resolve) => window.setTimeout(resolve, ms));
}

export async function getPlatformOverview(data: AppDataState): Promise<PlatformOverviewStats> {
  await wait(120);
  const distinctOrgIds = new Set(data.organisations.map((o) => o.id));
  const distinctAccountIds = new Set(data.members.map((m) => m.id));
  return {
    totalOrganizations: distinctOrgIds.size,
    totalAccounts: distinctAccountIds.size,
    totalCourses: data.courses.length,
    totalQuizzes: data.quizzes.length,
  };
}

export async function getOrganizations(
  data: AppDataState,
  query = ''
): Promise<OrganizationRow[]> {
  await wait(100);
  const q = query.trim().toLowerCase();
  return data.organisations
    .filter((o) => !q || o.name.toLowerCase().includes(q) || o.workspace.toLowerCase().includes(q))
    .map((org) => {
      const distinctMembers = new Set(
        data.memberships.filter((m) => m.orgId === org.id).map((m) => m.userId)
      );
      const coursesCount = data.courses.filter((c) => c.orgId === org.id).length;
      return {
        id: org.id,
        name: org.name,
        workspace: org.workspace,
        initials: org.initials,
        membersCount: distinctMembers.size,
        coursesCount,
        createdAt: org.createdAt,
      };
    });
}

export async function createOrganization(
  name: string,
  existing: Organisation[]
): Promise<{ ok: true; organisation: Organisation } | { ok: false; error: string }> {
  await wait(220);
  const clean = name.trim();
  if (!clean) {
    return { ok: false, error: 'Organisation name is required.' };
  }
  if (clean.length < 2) {
    return { ok: false, error: 'Organisation name must be at least 2 characters.' };
  }
  if (existing.some((o) => o.name.trim().toLowerCase() === clean.toLowerCase())) {
    return { ok: false, error: 'An organisation with this name already exists.' };
  }

  const slug = clean
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '')
    .slice(0, 28);

  const organisation: Organisation = {
    id: `org-${slug || 'ws'}-${Date.now().toString(36)}`,
    name: clean,
    workspace: `${slug || 'workspace'}.meridianlearn.edu`,
    initials: computeInitials(clean),
    createdAt: new Date().toLocaleDateString('en-US', {
      month: 'short',
      day: '2-digit',
      year: 'numeric',
    }),
  };

  return { ok: true, organisation };
}

export function isAccountEligibleForViewAs(
  account: UserProfile,
  memberships: OrganisationMembership[]
): boolean {
  if (account.is_superadmin) return false;
  if (!isAccountActive(account)) return false;
  return memberships.some((m) => m.userId === account.id);
}

export function isAccountEligibleForStatusChange(
  account: UserProfile,
  actorUserId: string
): boolean {
  if (account.is_superadmin) return false;
  if (account.id === actorUserId) return false;
  return true;
}

export async function getPlatformAccounts(
  data: AppDataState,
  actorUserId: string,
  query = ''
): Promise<PlatformAccountRow[]> {
  await wait(100);
  const q = query.trim().toLowerCase();
  const orgMap = new Map(data.organisations.map((o) => [o.id, o.name]));

  return data.members
    .filter(
      (u) =>
        !q ||
        u.name.toLowerCase().includes(q) ||
        u.email.toLowerCase().includes(q)
    )
    .map((account) => {
      const userMemberships = data.memberships
        .filter((m) => m.userId === account.id && orgMap.has(m.orgId))
        .map((membership) => ({
          membership,
          orgName: orgMap.get(membership.orgId) ?? membership.orgId,
        }));

      const status: AccountStatus = isAccountActive(account) ? 'Active' : 'Inactive';

      return {
        account,
        memberships: userMemberships,
        status,
        canViewAs: isAccountEligibleForViewAs(account, data.memberships),
        canToggleStatus: isAccountEligibleForStatusChange(account, actorUserId),
      };
    });
}

export function validateStatusChange(
  accountId: string,
  actorUserId: string,
  members: UserProfile[]
): { ok: true; target: UserProfile } | { ok: false; error: string } {
  const target = members.find((m) => m.id === accountId);
  if (!target) {
    return { ok: false, error: 'Account not found.' };
  }
  if (target.is_superadmin) {
    return { ok: false, error: 'Super Admin accounts cannot be deactivated or modified here.' };
  }
  if (target.id === actorUserId) {
    return { ok: false, error: 'You cannot deactivate your own active account.' };
  }
  return { ok: true, target };
}

export function validateOrganizationContext(
  orgId: string | null | undefined,
  orgs: Organisation[]
): Organisation | null {
  if (!orgId) return null;
  return orgs.find((o) => o.id === orgId) ?? null;
}

export function validateViewAsContext(
  viewAs: ViewAsContext | null | undefined,
  members: UserProfile[],
  memberships: OrganisationMembership[],
  orgs: Organisation[]
): ViewAsContext | null {
  if (!viewAs) return null;
  const target = members.find((m) => m.id === viewAs.userId);
  if (!target || target.is_superadmin || !isAccountActive(target)) return null;
  const org = orgs.find((o) => o.id === viewAs.orgId);
  if (!org) return null;
  const membership = memberships.find(
    (m) =>
      m.id === viewAs.membershipId &&
      m.userId === target.id &&
      m.orgId === org.id
  );
  if (!membership) return null;
  return {
    userId: target.id,
    orgId: org.id,
    membershipId: membership.id,
    role: membership.role,
  };
}

/**
 * Computes normalized Average Quiz Score (0–100) across valid submitted/graded
 * attempts. Returns null if no valid attempts exist (never returns NaN).
 */
export function computeNormalizedAverageQuizScore(attempts: QuizAttempt[]): number | null {
  const normalized: number[] = [];
  for (const a of attempts) {
    if (
      typeof a.rawScore === 'number' &&
      typeof a.maxScore === 'number' &&
      Number.isFinite(a.rawScore) &&
      Number.isFinite(a.maxScore) &&
      a.maxScore > 0
    ) {
      normalized.push(Math.max(0, Math.min(100, (a.rawScore / a.maxScore) * 100)));
    } else if (typeof a.scorePercent === 'number' && Number.isFinite(a.scorePercent)) {
      normalized.push(Math.max(0, Math.min(100, a.scorePercent)));
    }
  }
  if (normalized.length === 0) return null;
  return Math.round(normalized.reduce((sum, v) => sum + v, 0) / normalized.length);
}

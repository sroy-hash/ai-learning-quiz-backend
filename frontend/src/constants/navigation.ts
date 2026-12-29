import { LIVE } from '@/config';
import type { UserRole } from '@/types';

export interface NavItemConfig {
  id: string;
  label: string;
  path: string;
  icon: string;
  matchPrefixes?: string[];
  badgeKey?: 'pendingAssignments' | 'pendingGrading' | 'draftQuizzes';
  tintSecondary?: boolean;
  section?: 'workspace' | 'admin' | 'footer' | 'platform';
  anchorId?: string;
}

export const PLATFORM_NAV: NavItemConfig[] = [
  { id: 'platform-overview', label: 'Platform Overview', path: '/platform', anchorId: 'overview', icon: 'dashboard', section: 'platform' },
  { id: 'platform-orgs', label: 'Organisations', path: '/platform#organizations', anchorId: 'organizations', icon: 'apartment', section: 'platform' },
  { id: 'platform-accounts', label: 'Platform Accounts', path: '/platform#accounts', anchorId: 'accounts', icon: 'manage_accounts', section: 'platform' },
  { id: 'platform-usage', label: 'AI Usage & Cost', path: '/platform/usage', icon: 'monitoring', section: 'platform' },
];

export const LIVE_SUPER_ADMIN_NAV: NavItemConfig[] = [
  { id: 'sa-home', label: 'Super Admin Home', path: '/platform', icon: 'dashboard', section: 'workspace' },
  { id: 'sa-courses', label: 'Courses', path: '/courses', icon: 'menu_book', matchPrefixes: ['/courses'], section: 'workspace' },
  { id: 'sa-team', label: 'Users & Roles', path: '/settings/team', icon: 'group', section: 'workspace' },
  { id: 'sa-quizzes', label: 'Quizzes', path: '/quizzes', icon: 'quiz', section: 'workspace' },
  { id: 'sa-analytics', label: 'Analytics', path: '/analytics', icon: 'insights', section: 'workspace' },
  { id: 'sa-invitations', label: 'Invitations', path: '/settings/team?tab=invitations', icon: 'mail', section: 'admin' },
];

export function getAdminNav(primaryCourseId: string | null): NavItemConfig[] {
  const assignmentsPath = primaryCourseId ? `/courses/${primaryCourseId}/assignments` : '/courses';
  return [
    { id: 'dashboard', label: 'Dashboard', path: '/', icon: 'dashboard', section: 'workspace' },
    { id: 'courses', label: 'Courses', path: '/courses', icon: 'menu_book', matchPrefixes: ['/courses'], section: 'workspace' },
    { id: 'team', label: 'Team Members', path: '/settings/team', icon: 'group', section: 'workspace' },
    { id: 'quizzes', label: 'Quizzes', path: '/quizzes', icon: 'quiz', section: 'workspace' },
    { id: 'assignments', label: 'Assignments', path: assignmentsPath, icon: 'assignment', section: 'workspace' },
    { id: 'analytics', label: 'Analytics', path: '/analytics', icon: 'insights', section: 'workspace' },
    { id: 'invitations', label: 'Invitations', path: '/settings/team?tab=invitations', icon: 'mail', section: 'admin' },
    ...(LIVE
      ? [{ id: 'usage', label: 'AI Usage & Cost', path: '/usage', icon: 'monitoring', section: 'admin' } as const]
      : []),
    { id: 'settings', label: LIVE ? 'Settings' : 'Org Settings', path: '/settings', icon: 'settings', section: 'admin' },
  ];
}

export function getTrainerNav(primaryCourseId: string | null): NavItemConfig[] {
  const cid = primaryCourseId;
  return [
    { id: 'dashboard', label: 'Dashboard', path: '/', icon: 'dashboard', section: 'workspace' },
    { id: 'courses', label: 'My Courses', path: '/courses', icon: 'menu_book', matchPrefixes: ['/courses'], section: 'workspace' },
    { id: 'materials', label: 'Materials & Topics', path: cid ? `/courses/${cid}/material` : '/courses', icon: 'folder_open', matchPrefixes: cid ? [`/courses/${cid}/material`, `/courses/${cid}/topics`] : [], section: 'workspace' },
    { id: 'learners', label: 'Learners', path: cid ? `/courses/${cid}/learners` : '/courses', icon: 'group', section: 'workspace' },
    { id: 'quizzes', label: 'Quizzes', path: '/quizzes', icon: 'quiz', badgeKey: 'draftQuizzes', matchPrefixes: ['/quizzes'], section: 'workspace' },
    { id: 'assignments', label: 'Assignments', path: cid ? `/courses/${cid}/assignments` : '/courses', icon: 'assignment', badgeKey: 'pendingGrading', matchPrefixes: ['/assignments'], section: 'workspace' },
    // The backend lets only admins run evaluations.
    ...(LIVE ? [] : [
    { id: 'quality', label: 'AI Quality', path: cid ? `/courses/${cid}/evaluation` : '/courses', icon: 'verified', section: 'workspace' } as const,
    ]),
    { id: 'profile', label: 'Profile & Prefs', path: '/settings', icon: 'settings', section: 'footer' },
  ];
}

export function getLearnerNav(primaryCourseId: string | null): NavItemConfig[] {
  const cid = primaryCourseId;
  return [
    { id: 'dashboard', label: 'Dashboard', path: '/', icon: 'dashboard', section: 'workspace' },
    { id: 'courses', label: 'My Courses', path: '/courses', icon: 'menu_book', matchPrefixes: ['/courses'], section: 'workspace' },
    { id: 'assignments', label: 'Assignments', path: cid ? `/courses/${cid}/assignments` : '/courses', icon: 'assignment', badgeKey: 'pendingAssignments', section: 'workspace' },
    { id: 'quizzes', label: 'Quizzes', path: '/quizzes', icon: 'quiz', matchPrefixes: ['/quizzes', '/attempts'], section: 'workspace' },
    { id: 'progress', label: 'My Progress', path: '/progress', icon: 'trending_up', section: 'workspace' },
    { id: 'tutor', label: 'AI Tutor', path: cid ? `/courses/${cid}/tutor` : '/courses', icon: 'auto_awesome', tintSecondary: true, section: 'workspace' },
    { id: 'settings', label: 'Settings', path: '/settings', icon: 'settings', section: 'footer' },
    { id: 'help', label: 'Help Center', path: '/help', icon: 'help', section: 'footer' },
  ];
}

export function getNavForRole(role: UserRole, primaryCourseId: string | null): NavItemConfig[] {
  if (role === 'admin') return getAdminNav(primaryCourseId);
  if (role === 'trainer') return getTrainerNav(primaryCourseId);
  return getLearnerNav(primaryCourseId);
}

export interface CourseTabConfig {
  id: string;
  label: string;
  path: (courseId: string) => string;
  roles: UserRole[];
}

export const COURSE_TABS: CourseTabConfig[] = [
  { id: 'overview', label: 'Overview', path: (id) => `/courses/${id}`, roles: ['admin', 'trainer', 'learner'] },
  { id: 'material', label: 'Materials', path: (id) => `/courses/${id}/material`, roles: ['admin', 'trainer'] },
  { id: 'topics', label: 'Topics', path: (id) => `/courses/${id}/topics`, roles: ['admin', 'trainer'] },
  { id: 'learners', label: 'Learners', path: (id) => `/courses/${id}/learners`, roles: ['admin', 'trainer'] },
  { id: 'quizzes', label: 'Quizzes', path: (id) => `/courses/${id}/quizzes`, roles: ['admin', 'trainer'] },
  { id: 'assignments', label: 'Assignments', path: (id) => `/courses/${id}/assignments`, roles: ['admin', 'trainer', 'learner'] },
  { id: 'tutor', label: 'AI Tutor', path: (id) => `/courses/${id}/tutor`, roles: LIVE ? ['admin', 'trainer', 'learner'] : ['learner'] },
  { id: 'evaluation', label: 'AI Quality', path: (id) => `/courses/${id}/evaluation`, roles: LIVE ? ['admin'] : ['admin', 'trainer'] },
];

export const ROLE_LABELS: Record<UserRole, string> = {
  admin: 'Admin Workspace',
  trainer: 'Trainer Portal',
  learner: 'Learner Portal',
};

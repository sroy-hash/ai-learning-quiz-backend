import React, { useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { createContext } from 'react';
import type {
  AccountStatus,
  ActivityItem,
  AIModelId,
  AIUsageFeature,
  AppDataState,
  Assignment,
  AuthSession,
  Course,
  EvaluationRun,
  Invitation,
  MaterialItem,
  NotificationItem,
  Organisation,
  OrganisationMembership,
  Quiz,
  QuizAttempt,
  QuizQuestion,
  StrongTopicItem,
  Submission,
  Topic,
  TutorConversation,
  TutorMessage,
  UserProfile,
  UserRole,
  WeakTopicItem,
} from '@/types';
import { createSeedAppData } from '@/data/mock';
import { computeInitials, isAccountActive, validateEmail } from '@/services/authService';
import {
  loadAppData,
  loadAuthSession,
  saveAppData,
  saveAuthSession,
} from '@/services/storageService';
import {
  validateOrganizationContext,
  validateStatusChange,
  validateViewAsContext,
} from '@/services/platformService';
import { createAIUsageRecord } from '@/services/aiUsageService';
import { AuthContext, type AuthResult } from './AuthContext';
import { useToast } from './ToastContext';

interface AppDataContextValue {
  /** Full platform dataset — used strictly by Super Admin Platform Console & global lookups. */
  data: AppDataState;
  /** Currently active organisation object (null when Super Admin is outside an org). */
  activeOrg: Organisation | null;
  /** Active organisation ID for org-scoped pages. */
  effectiveOrgId: string | null;
  /** Organisation-scoped data slices — prevent cross-org data leakage. */
  orgCourses: Course[];
  orgTopics: Topic[];
  orgMaterials: MaterialItem[];
  orgQuizzes: Quiz[];
  orgAttempts: QuizAttempt[];
  orgAssignments: Assignment[];
  orgSubmissions: Submission[];
  orgInvitations: Invitation[];
  orgMembers: Array<UserProfile & { orgRole: UserRole }>;
  orgEvaluationRuns: EvaluationRun[];
  orgTutorConversations: TutorConversation[];
  orgNotifications: NotificationItem[];
  orgActivities: ActivityItem[];
  orgWeakTopics: WeakTopicItem[];
  orgStrongTopics: StrongTopicItem[];
  /** True while in View As read-only mode. */
  isReadOnly: boolean;
  // Org settings
  setActiveOrg: (orgId: string) => void;
  updateOrgName: (name: string) => void;
  // Platform actions (Super Admin only, blocked in View As)
  addOrganisation: (org: Organisation) => boolean;
  setAccountStatus: (accountId: string, status: AccountStatus) => { ok: boolean; error?: string };
  // Courses & lessons
  addCourse: (course: Pick<Course, 'title' | 'description' | 'accent' | 'icon'> & { creator?: string }) => Course | null;
  updateCourse: (courseId: string, patch: Partial<Course>) => void;
  toggleLessonComplete: (courseId: string, moduleId: string, lessonId: string) => void;
  enrollLearnerInCourse: (courseId: string, memberId: string) => void;
  removeLearnerFromCourse: (courseId: string, memberId: string) => void;
  // Materials & topics
  addMaterial: (material: Omit<MaterialItem, 'id' | 'uploadedAt'>) => void;
  retryMaterial: (materialId: string) => void;
  deleteMaterial: (materialId: string) => void;
  addTopic: (topic: Omit<Topic, 'id' | 'order'>) => void;
  deleteTopic: (topicId: string) => void;
  // Quizzes & attempts
  createQuiz: (quiz: Omit<Quiz, 'id'>) => Quiz | null;
  updateQuiz: (quizId: string, patch: Partial<Quiz>) => void;
  updateQuizQuestions: (quizId: string, questions: QuizQuestion[]) => void;
  publishQuiz: (quizId: string) => void;
  deleteQuiz: (quizId: string) => void;
  submitQuizAttempt: (attempt: Omit<QuizAttempt, 'id'>) => QuizAttempt | null;
  // Assignments & submissions
  createAssignment: (assignment: Omit<Assignment, 'id' | 'code' | 'createdAt'>) => Assignment | null;
  updateAssignment: (assignmentId: string, patch: Partial<Assignment>) => void;
  submitLearnerAssignment: (params: {
    assignmentId: string;
    learner: UserProfile;
    fileName: string;
    fileContent: string;
    summaryNotes: string;
  }) => Submission | null;
  saveSubmissionDraft: (submissionId: string, draftMarks: number, feedback: string) => void;
  publishSubmissionGrade: (submissionId: string, marks: number, feedback: string) => void;
  // Team & invitations
  createInvitation: (email: string, role: UserRole, invitedBy: string) => void;
  deleteInvitation: (inviteId: string) => void;
  updateMemberRole: (memberId: string, role: UserRole) => void;
  // Notifications
  markNotificationRead: (id: string) => void;
  markAllNotificationsRead: () => void;
  // AI Tutor
  createTutorConversation: (courseId: string, title?: string) => TutorConversation | null;
  appendTutorMessage: (conversationId: string, msg: TutorMessage) => void;
  updateTutorMessage: (conversationId: string, messageId: string, patch: Partial<TutorMessage>) => void;
  deleteTutorConversation: (conversationId: string) => void;
  // AI Evaluation
  addEvaluationRun: (courseId: string) => EvaluationRun | null;
  /** Internal simulated usage recorder — never exposed to non-superadmin UI. Deduplicated by operationId. */
  recordMockAIUsage: (params: {
    operationId: string;
    orgId: string;
    accountId: string;
    courseId?: string;
    feature: AIUsageFeature;
    modelId: AIModelId;
    inputTokens: number;
    outputTokens: number;
  }) => void;
  // Demo utility
  resetDemoData: () => void;
}

const AppDataContext = createContext<AppDataContextValue | null>(null);

export function AppProviders({ children }: { children: React.ReactNode }) {
  const { showToast } = useToast();
  const [data, setData] = useState<AppDataState>(() => loadAppData() ?? createSeedAppData());
  const [session, setSession] = useState<AuthSession | null>(() => loadAuthSession());

  // Persist business data & session separately (logout never clears business data)
  useEffect(() => {
    saveAppData(data);
  }, [data]);

  useEffect(() => {
    saveAuthSession(session);
  }, [session]);

  // Resolve real authenticated account strictly from authoritative mock dataset
  const authenticatedUser = useMemo<UserProfile | null>(() => {
    if (!session?.isAuthenticated || !session.userId) return null;
    const found = data.members.find((m) => m.id === session.userId);
    if (!found || !isAccountActive(found)) return null;
    return found;
  }, [data.members, session?.isAuthenticated, session?.userId]);

  const isSuperAdmin = Boolean(authenticatedUser?.is_superadmin);

  // Revalidate stored session contexts safely
  const validViewAs = useMemo(() => {
    if (!isSuperAdmin || !session?.viewAs) return null;
    return validateViewAsContext(
      session.viewAs,
      data.members,
      data.memberships,
      data.organisations
    );
  }, [data.members, data.memberships, data.organisations, isSuperAdmin, session?.viewAs]);

  const validSelectedOrg = useMemo(() => {
    if (!isSuperAdmin || validViewAs) return null;
    return validateOrganizationContext(session?.selectedOrgId, data.organisations);
  }, [data.organisations, isSuperAdmin, session?.selectedOrgId, validViewAs]);

  // Clear invalid/inactive session or stale Super Admin contexts automatically
  useEffect(() => {
    if (!session) return;
    if (!authenticatedUser) {
      setSession(null);
      return;
    }
    if (!isSuperAdmin && (session.selectedOrgId || session.viewAs)) {
      setSession({ isAuthenticated: true, userId: authenticatedUser.id, selectedOrgId: null, viewAs: null });
      return;
    }
    if (session.viewAs && !validViewAs) {
      setSession({ ...session, viewAs: null, selectedOrgId: null });
      showToast('Previous View As session is no longer valid and was cleared.', 'warning');
      return;
    }
    if (session.selectedOrgId && !validViewAs && !validSelectedOrg) {
      setSession({ ...session, selectedOrgId: null });
      showToast('Previous organisation context is no longer valid and was cleared.', 'warning');
    }
  }, [authenticatedUser, isSuperAdmin, session, showToast, validSelectedOrg, validViewAs]);

  const viewAsOrg = useMemo(
    () => (validViewAs ? data.organisations.find((o) => o.id === validViewAs.orgId) ?? null : null),
    [data.organisations, validViewAs]
  );

  const effectiveUser = useMemo<UserProfile | null>(() => {
    if (validViewAs) {
      return data.members.find((m) => m.id === validViewAs.userId) ?? null;
    }
    return authenticatedUser;
  }, [authenticatedUser, data.members, validViewAs]);

  const activeMemberships = useMemo<OrganisationMembership[]>(() => {
    if (!effectiveUser) return [];
    return data.memberships.filter((m) => m.userId === effectiveUser.id);
  }, [data.memberships, effectiveUser]);

  const effectiveOrgId = useMemo<string | null>(() => {
    if (validViewAs) return validViewAs.orgId;
    if (isSuperAdmin) return validSelectedOrg?.id ?? null;
    if (!authenticatedUser) return null;
    const match = activeMemberships.find((m) => m.orgId === data.activeOrgId);
    if (match) return match.orgId;
    if (activeMemberships[0]) return activeMemberships[0].orgId;
    return null;
  }, [activeMemberships, authenticatedUser, data.activeOrgId, isSuperAdmin, validSelectedOrg, validViewAs]);

  const effectiveRole = useMemo<UserRole | null>(() => {
    if (validViewAs) return validViewAs.role;
    if (isSuperAdmin) return validSelectedOrg ? 'admin' : null;
    if (!effectiveOrgId) return null;
    const mem = activeMemberships.find((m) => m.orgId === effectiveOrgId);
    return mem?.role ?? authenticatedUser?.role ?? null;
  }, [activeMemberships, authenticatedUser?.role, effectiveOrgId, isSuperAdmin, validSelectedOrg, validViewAs]);

  const activeOrg = useMemo<Organisation | null>(
    () => (effectiveOrgId ? data.organisations.find((o) => o.id === effectiveOrgId) ?? null : null),
    [data.organisations, effectiveOrgId]
  );

  const isReadOnly = Boolean(validViewAs);

  // Ref guards so delayed callbacks/timers CANNOT bypass View As read-only or write to wrong org
  const isReadOnlyRef = useRef(isReadOnly);
  isReadOnlyRef.current = isReadOnly;
  const effectiveOrgIdRef = useRef(effectiveOrgId);
  effectiveOrgIdRef.current = effectiveOrgId;

  const blockIfReadOnly = useCallback((): boolean => {
    if (isReadOnlyRef.current) {
      showToast('Read-only View As mode: changes are disabled.', 'warning');
      return true;
    }
    return false;
  }, [showToast]);

  // ---------- Organisation-scoped derived slices (NO fallback to all orgs!) ----------
  const orgCourses = useMemo(
    () => (effectiveOrgId ? data.courses.filter((c) => c.orgId === effectiveOrgId) : []),
    [data.courses, effectiveOrgId]
  );

  const orgCourseIdSet = useMemo(() => new Set(orgCourses.map((c) => c.id)), [orgCourses]);

  const orgTopics = useMemo(
    () => data.topics.filter((t) => orgCourseIdSet.has(t.courseId)),
    [data.topics, orgCourseIdSet]
  );

  const orgMaterials = useMemo(
    () => data.materials.filter((m) => orgCourseIdSet.has(m.courseId)),
    [data.materials, orgCourseIdSet]
  );

  const orgQuizzes = useMemo(
    () => data.quizzes.filter((q) => orgCourseIdSet.has(q.courseId)),
    [data.quizzes, orgCourseIdSet]
  );

  const orgAttempts = useMemo(
    () => data.attempts.filter((a) => orgCourseIdSet.has(a.courseId)),
    [data.attempts, orgCourseIdSet]
  );

  const orgAssignments = useMemo(
    () => data.assignments.filter((a) => orgCourseIdSet.has(a.courseId)),
    [data.assignments, orgCourseIdSet]
  );

  const orgAssignmentIdSet = useMemo(
    () => new Set(orgAssignments.map((a) => a.id)),
    [orgAssignments]
  );

  const orgSubmissions = useMemo(
    () => data.submissions.filter((s) => orgAssignmentIdSet.has(s.assignmentId)),
    [data.submissions, orgAssignmentIdSet]
  );

  const orgInvitations = useMemo(
    () => (effectiveOrgId ? data.invitations.filter((i) => i.orgId === effectiveOrgId) : []),
    [data.invitations, effectiveOrgId]
  );

  const orgMembers = useMemo<Array<UserProfile & { orgRole: UserRole }>>(() => {
    if (!effectiveOrgId) return [];
    const mems = data.memberships.filter((m) => m.orgId === effectiveOrgId);
    const out: Array<UserProfile & { orgRole: UserRole }> = [];
    for (const mem of mems) {
      const user = data.members.find((u) => u.id === mem.userId);
      if (user) out.push({ ...user, orgRole: mem.role });
    }
    return out;
  }, [data.members, data.memberships, effectiveOrgId]);

  const orgEvaluationRuns = useMemo(
    () => data.evaluationRuns.filter((e) => orgCourseIdSet.has(e.courseId)),
    [data.evaluationRuns, orgCourseIdSet]
  );

  const orgTutorConversations = useMemo(
    () => data.tutorConversations.filter((c) => orgCourseIdSet.has(c.courseId)),
    [data.tutorConversations, orgCourseIdSet]
  );

  const orgNotifications = useMemo(
    () => (effectiveOrgId ? data.notifications.filter((n) => n.orgId === effectiveOrgId) : []),
    [data.notifications, effectiveOrgId]
  );

  const orgActivities = useMemo(
    () => (effectiveOrgId ? data.activities.filter((a) => a.orgId === effectiveOrgId) : []),
    [data.activities, effectiveOrgId]
  );

  const orgWeakTopics = useMemo(
    () => data.weakTopics.filter((w) => orgCourseIdSet.has(w.courseId)),
    [data.weakTopics, orgCourseIdSet]
  );

  const orgStrongTopics = useMemo(
    () => data.strongTopics.filter((s) => orgCourseIdSet.has(s.courseId)),
    [data.strongTopics, orgCourseIdSet]
  );

  // ---------- Auth Actions ----------
  const login = useCallback(
    (email: string, password: string): AuthResult => {
      const cleanEmail = email.trim().toLowerCase();
      if (!validateEmail(cleanEmail)) {
        return { ok: false, error: 'Enter a valid work email address.' };
      }
      if (!password) {
        return { ok: false, error: 'Enter your password to continue.' };
      }

      const found = data.members.find((m) => m.email.toLowerCase() === cleanEmail);
      if (!found) {
        return { ok: false, error: 'No account found for that email address.' };
      }

      const expectedPassword = found.password ?? 'password123';
      if (password !== expectedPassword) {
        return { ok: false, error: 'Incorrect email or password.' };
      }

      if (!isAccountActive(found)) {
        return {
          ok: false,
          error: 'This account has been deactivated. Contact a Platform Super Admin to regain access.',
        };
      }

      setSession({
        isAuthenticated: true,
        userId: found.id,
        selectedOrgId: null,
        viewAs: null,
      });

      if (found.is_superadmin) {
        showToast(`Signed in as ${found.name} (Super Admin).`, 'success');
        return { ok: true, redirectTo: '/platform' };
      }

      const firstMem = data.memberships.find((m) => m.userId === found.id);
      const roleLabel = firstMem?.role ?? found.role ?? 'member';
      showToast(`Signed in as ${found.name} (${roleLabel}).`, 'success');
      return { ok: true, redirectTo: '/' };
    },
    [data.members, data.memberships, showToast]
  );

  const signup = useCallback(
    (fullName: string, email: string, password: string, role: UserRole = 'learner'): AuthResult => {
      const cleanName = fullName.trim();
      const cleanEmail = email.trim().toLowerCase();
      if (cleanName.length < 2) {
        return { ok: false, error: 'Please enter your full name.' };
      }
      if (!validateEmail(cleanEmail)) {
        return { ok: false, error: 'Please enter a valid work email address.' };
      }
      if (password.length < 8) {
        return { ok: false, error: 'Password must be at least 8 characters long.' };
      }

      const existing = data.members.find((m) => m.email.toLowerCase() === cleanEmail);
      if (existing) {
        if (!isAccountActive(existing)) {
          return {
            ok: false,
            error: 'An account with this email is deactivated and cannot sign in.',
          };
        }
        return {
          ok: false,
          error: 'An account with this email already exists. Please log in instead.',
        };
      }

      // Never allow signup to grant Super Admin privileges
      const safeRole: UserRole = role === 'admin' || role === 'trainer' ? role : 'learner';
      const userId = `u-${Date.now()}`;
      const targetOrgId = data.organisations.some((o) => o.id === 'nisum')
        ? 'nisum'
        : data.organisations[0]?.id ?? 'nisum';

      const newUser: UserProfile = {
        id: userId,
        name: cleanName,
        email: cleanEmail,
        password,
        role: safeRole,
        initials: computeInitials(cleanName),
        orgId: targetOrgId,
        is_superadmin: false,
        accountStatus: 'Active',
        status: 'Active',
        joinedAt: new Date().toLocaleDateString('en-US', {
          month: 'short',
          day: '2-digit',
          year: 'numeric',
        }),
        enrolledCourseIds: ['c1', 'c2'],
        designation:
          safeRole === 'admin'
            ? 'Platform Administrator'
            : safeRole === 'trainer'
            ? 'Trainer'
            : 'Learner',
        cohort: safeRole === 'learner' ? 'Cohort 2026-Q4 · Applied AI' : undefined,
      };

      const newMembership: OrganisationMembership = {
        id: `mem-${userId}-${targetOrgId}`,
        userId,
        orgId: targetOrgId,
        role: safeRole,
        joinedAt: newUser.joinedAt,
      };

      setData((prev) => ({
        ...prev,
        members: [...prev.members, newUser],
        memberships: [...prev.memberships, newMembership],
        activities: [
          {
            id: `act-${Date.now()}`,
            orgId: targetOrgId,
            icon: 'person_add',
            tone: 'success',
            text: `${cleanName} joined the workspace as ${safeRole}.`,
            timeAgo: 'Just now',
            role: 'admin',
          },
          ...prev.activities,
        ],
      }));
      setSession({
        isAuthenticated: true,
        userId,
        selectedOrgId: null,
        viewAs: null,
      });
      showToast(`Account created! Welcome, ${cleanName}.`, 'success');
      return { ok: true, redirectTo: '/' };
    },
    [data.members, data.organisations, showToast]
  );

  const acceptInvite = useCallback(
    (token: string, fullName: string, password: string): AuthResult => {
      const cleanName = fullName.trim();
      if (cleanName.length < 2) {
        return { ok: false, error: 'Please enter your full name.' };
      }
      if (password.length < 8) {
        return { ok: false, error: 'Password must be at least 8 characters long.' };
      }

      const invite = data.invitations.find((i) => i.token === token);
      if (!invite) {
        return { ok: false, error: 'Invalid or expired invitation token.' };
      }
      const role: UserRole = invite.role;
      const email = invite.email.toLowerCase();
      const existing = data.members.find((m) => m.email.toLowerCase() === email);

      if (existing && !isAccountActive(existing)) {
        return {
          ok: false,
          error: 'This account is deactivated and cannot accept invitations.',
        };
      }

      const userId = existing?.id ?? `u-${Date.now()}`;
      const joinedAt = new Date().toLocaleDateString('en-US', {
        month: 'short',
        day: '2-digit',
        year: 'numeric',
      });

      setData((prev) => {
        const hasMem = prev.memberships.some(
          (m) => m.userId === userId && m.orgId === invite.orgId
        );
        return {
          ...prev,
          invitations: prev.invitations.map((inv) =>
            inv.token === token ? { ...inv, status: 'Accepted' } : inv
          ),
          members: existing
            ? prev.members
            : [
                ...prev.members,
                {
                  id: userId,
                  name: cleanName,
                  email,
                  password,
                  role,
                  initials: computeInitials(cleanName),
                  orgId: invite.orgId,
                  is_superadmin: false,
                  accountStatus: 'Active',
                  status: 'Active',
                  joinedAt,
                  enrolledCourseIds: [],
                },
              ],
          memberships: hasMem
            ? prev.memberships
            : [
                ...prev.memberships,
                {
                  id: `mem-${userId}-${invite.orgId}`,
                  userId,
                  orgId: invite.orgId,
                  role,
                  joinedAt,
                },
              ],
        };
      });

      setSession({
        isAuthenticated: true,
        userId,
        selectedOrgId: null,
        viewAs: null,
      });
      showToast(`Invitation accepted! Welcome, ${cleanName}.`, 'success');
      return { ok: true, redirectTo: '/' };
    },
    [data.invitations, data.members, showToast]
  );

  const logout = useCallback(() => {
    setSession(null);
    showToast('You have been logged out.', 'info');
  }, [showToast]);

  const updateCurrentUser = useCallback(
    (patch: Partial<UserProfile>) => {
      if (blockIfReadOnly()) return;
      if (!effectiveUser) return;
      // Never allow profile edits to mutate is_superadmin or accountStatus
      const { is_superadmin: _s, accountStatus: _a, status: _st, id: _id, ...safePatch } = patch;
      void _s;
      void _a;
      void _st;
      void _id;

      setData((prev) => ({
        ...prev,
        members: prev.members.map((m) =>
          m.id === effectiveUser.id
            ? {
                ...m,
                ...safePatch,
                initials: safePatch.name ? computeInitials(safePatch.name) : m.initials,
              }
            : m
        ),
      }));
      showToast('Profile updated.', 'success');
    },
    [blockIfReadOnly, effectiveUser, showToast]
  );

  const enterOrganization = useCallback(
    (orgId: string): boolean => {
      if (!isSuperAdmin || isReadOnlyRef.current) {
        if (isReadOnlyRef.current) {
          showToast('Leave View As mode before switching organisations.', 'warning');
        }
        return false;
      }
      const org = validateOrganizationContext(orgId, data.organisations);
      if (!org) {
        showToast('Selected organisation does not exist.', 'error');
        return false;
      }
      setSession((prev) =>
        prev ? { ...prev, selectedOrgId: org.id, viewAs: null } : prev
      );
      showToast(`Entered ${org.name} as Admin.`, 'info');
      return true;
    },
    [data.organisations, isSuperAdmin, showToast]
  );

  const leaveOrganization = useCallback(() => {
    if (!isSuperAdmin) return;
    setSession((prev) =>
      prev ? { ...prev, selectedOrgId: null, viewAs: null } : prev
    );
    showToast('Returned to Super Admin Platform Console.', 'info');
  }, [isSuperAdmin, showToast]);

  const startViewAs = useCallback(
    (userId: string, membershipId: string): AuthResult => {
      if (!isSuperAdmin) {
        return { ok: false, error: 'Only Super Admin accounts can use View As.' };
      }
      if (isReadOnlyRef.current) {
        return { ok: false, error: 'Leave the current View As session first.' };
      }
      const target = data.members.find((m) => m.id === userId);
      if (!target || target.is_superadmin || !isAccountActive(target)) {
        return { ok: false, error: 'This account is not eligible for View As mode.' };
      }
      const membership = data.memberships.find(
        (m) => m.id === membershipId && m.userId === target.id
      );
      if (!membership) {
        return { ok: false, error: 'Selected organisation membership is invalid.' };
      }
      const org = data.organisations.find((o) => o.id === membership.orgId);
      if (!org) {
        return { ok: false, error: 'Organisation no longer exists.' };
      }

      setSession((prev) =>
        prev
          ? {
              ...prev,
              selectedOrgId: null,
              viewAs: {
                userId: target.id,
                orgId: org.id,
                membershipId: membership.id,
                role: membership.role,
              },
            }
          : prev
      );
      showToast(`Viewing ${target.name} as ${membership.role} (read-only).`, 'warning');
      return { ok: true, redirectTo: '/' };
    },
    [data.members, data.memberships, data.organisations, isSuperAdmin, showToast]
  );

  const leaveViewAs = useCallback(() => {
    if (!isSuperAdmin) return;
    setSession((prev) =>
      prev ? { ...prev, viewAs: null, selectedOrgId: null } : prev
    );
    showToast('Exited View As mode.', 'info');
  }, [isSuperAdmin, showToast]);

  // ---------- Business Data Mutations (ALL guarded by isReadOnlyRef) ----------
  const setActiveOrg = useCallback(
    (orgId: string) => {
      if (blockIfReadOnly()) return;
      if (isSuperAdmin) {
        enterOrganization(orgId);
        return;
      }
      if (!activeMemberships.some((m) => m.orgId === orgId)) return;
      setData((prev) => ({ ...prev, activeOrgId: orgId }));
    },
    [activeMemberships, blockIfReadOnly, enterOrganization, isSuperAdmin]
  );

  const updateOrgName = useCallback(
    (name: string) => {
      if (blockIfReadOnly()) return;
      const targetOrgId = effectiveOrgIdRef.current;
      if (!targetOrgId) return;
      setData((prev) => ({
        ...prev,
        organisations: prev.organisations.map((o) =>
          o.id === targetOrgId
            ? { ...o, name: name.trim() || o.name, initials: computeInitials(name.trim() || o.name) }
            : o
        ),
      }));
      showToast('Organisation settings saved.', 'success');
    },
    [blockIfReadOnly, showToast]
  );

  const addOrganisation = useCallback(
    (org: Organisation): boolean => {
      if (!isSuperAdmin || blockIfReadOnly()) return false;
      setData((prev) => {
        if (prev.organisations.some((o) => o.id === org.id)) return prev;
        return { ...prev, organisations: [...prev.organisations, org] };
      });
      showToast(`Organisation "${org.name}" created.`, 'success');
      return true;
    },
    [blockIfReadOnly, isSuperAdmin, showToast]
  );

  const setAccountStatus = useCallback(
    (accountId: string, nextStatus: AccountStatus): { ok: boolean; error?: string } => {
      if (!isSuperAdmin) {
        return { ok: false, error: 'Super Admin permission required.' };
      }
      if (blockIfReadOnly()) {
        return { ok: false, error: 'Disabled in View As read-only mode.' };
      }
      const check = validateStatusChange(accountId, authenticatedUser?.id ?? '', data.members);
      if (!check.ok) {
        return check;
      }
      setData((prev) => ({
        ...prev,
        members: prev.members.map((m) =>
          m.id === accountId
            ? { ...m, accountStatus: nextStatus, status: nextStatus }
            : m
        ),
      }));
      showToast(
        nextStatus === 'Inactive'
          ? `${check.target.name} has been deactivated.`
          : `${check.target.name} has been reactivated.`,
        'success'
      );
      return { ok: true };
    },
    [authenticatedUser?.id, blockIfReadOnly, data.members, isSuperAdmin, showToast]
  );

  const addCourse: AppDataContextValue['addCourse'] = useCallback(
    (input) => {
      if (blockIfReadOnly()) return null;
      const targetOrgId = effectiveOrgIdRef.current;
      if (!targetOrgId) return null;
      const nextNum = data.courses.filter((c) => c.orgId === targetOrgId).length + 1;
      const newCourse: Course = {
        id: `c-${Date.now()}`,
        code: `CRS-${100 + nextNum}`,
        orgId: targetOrgId,
        title: input.title.trim(),
        shortTitle: input.title.trim().slice(0, 22),
        description: input.description.trim() || 'Structured AI-assisted training course.',
        creator: input.creator ?? authenticatedUser?.name ?? 'Admin',
        instructor: `${input.creator ?? authenticatedUser?.name ?? 'Admin'} · Trainer`,
        icon: input.icon || 'menu_book',
        iconKey: 'sparkles',
        accent: input.accent,
        status: 'Active',
        enrolledCount: 0,
        enrolledMemberIds: [],
        pendingGrading: 0,
        avgScore: 0,
        progress: 0,
        lastModuleLabel: 'Module 1 · Getting Started',
        lastLesson: 'Course orientation',
        modules: [
          {
            id: `m-${Date.now()}`,
            title: 'Module 1: Foundations',
            lessons: [
              { id: `l-${Date.now()}`, title: 'Course orientation & goals', duration: '10 min', completed: false },
            ],
          },
        ],
      };
      setData((prev) => ({
        ...prev,
        courses: [newCourse, ...prev.courses],
        activities: [
          {
            id: `act-${Date.now()}`,
            orgId: targetOrgId,
            icon: 'add_circle',
            tone: 'success',
            text: `Created new course "${newCourse.title}".`,
            timeAgo: 'Just now',
            role: 'all',
          },
          ...prev.activities,
        ],
      }));
      showToast(`Course "${newCourse.title}" created.`, 'success');
      return newCourse;
    },
    [authenticatedUser?.name, blockIfReadOnly, data.courses, showToast]
  );

  const updateCourse = useCallback(
    (courseId: string, patch: Partial<Course>) => {
      if (blockIfReadOnly()) return;
      const targetOrgId = effectiveOrgIdRef.current;
      setData((prev) => ({
        ...prev,
        courses: prev.courses.map((c) =>
          c.id === courseId && c.orgId === targetOrgId ? { ...c, ...patch } : c
        ),
      }));
    },
    [blockIfReadOnly]
  );

  const toggleLessonComplete = useCallback(
    (courseId: string, moduleId: string, lessonId: string) => {
      if (blockIfReadOnly()) return;
      const targetOrgId = effectiveOrgIdRef.current;
      setData((prev) => ({
        ...prev,
        courses: prev.courses.map((c) => {
          if (c.id !== courseId || c.orgId !== targetOrgId) return c;
          const modules = c.modules.map((m) =>
            m.id !== moduleId
              ? m
              : {
                  ...m,
                  lessons: m.lessons.map((l) =>
                    l.id === lessonId ? { ...l, completed: !l.completed } : l
                  ),
                }
          );
          const total = modules.reduce((sum, m) => sum + m.lessons.length, 0);
          const done = modules.reduce(
            (sum, m) => sum + m.lessons.filter((l) => l.completed).length,
            0
          );
          const progress = total > 0 ? Math.round((done / total) * 100) : 0;
          return { ...c, modules, progress };
        }),
      }));
    },
    [blockIfReadOnly]
  );

  const enrollLearnerInCourse = useCallback(
    (courseId: string, memberId: string) => {
      if (blockIfReadOnly()) return;
      const targetOrgId = effectiveOrgIdRef.current;
      setData((prev) => ({
        ...prev,
        courses: prev.courses.map((c) => {
          if (c.id !== courseId || c.orgId !== targetOrgId || c.enrolledMemberIds.includes(memberId)) {
            return c;
          }
          return {
            ...c,
            enrolledMemberIds: [...c.enrolledMemberIds, memberId],
            enrolledCount: c.enrolledCount + 1,
          };
        }),
        members: prev.members.map((m) =>
          m.id === memberId && !m.enrolledCourseIds.includes(courseId)
            ? { ...m, enrolledCourseIds: [...m.enrolledCourseIds, courseId] }
            : m
        ),
      }));
      showToast('Learner enrolled in course.', 'success');
    },
    [blockIfReadOnly, showToast]
  );

  const removeLearnerFromCourse = useCallback(
    (courseId: string, memberId: string) => {
      if (blockIfReadOnly()) return;
      const targetOrgId = effectiveOrgIdRef.current;
      setData((prev) => ({
        ...prev,
        courses: prev.courses.map((c) => {
          if (c.id !== courseId || c.orgId !== targetOrgId) return c;
          return {
            ...c,
            enrolledMemberIds: c.enrolledMemberIds.filter((id) => id !== memberId),
            enrolledCount: Math.max(0, c.enrolledCount - 1),
          };
        }),
      }));
      showToast('Learner removed from course.', 'info');
    },
    [blockIfReadOnly, showToast]
  );

  const addMaterial: AppDataContextValue['addMaterial'] = useCallback(
    (mat) => {
      if (blockIfReadOnly()) return;
      const targetOrgId = effectiveOrgIdRef.current;
      if (!data.courses.some((c) => c.id === mat.courseId && c.orgId === targetOrgId)) return;
      const created: MaterialItem = {
        ...mat,
        id: `doc-${Date.now()}`,
        uploadedAt: 'Just now',
      };
      setData((prev) => ({
        ...prev,
        materials: [created, ...prev.materials],
        activities: [
          {
            id: `act-${Date.now()}`,
            orgId: targetOrgId ?? undefined,
            icon: 'upload_file',
            tone: 'primary',
            text: `Uploaded ${created.title}.`,
            timeAgo: 'Just now',
            role: 'all',
          },
          ...prev.activities,
        ],
      }));
      showToast(`${created.title} uploaded and indexed.`, 'success');
    },
    [blockIfReadOnly, data.courses, showToast]
  );

  const retryMaterial = useCallback(
    (materialId: string) => {
      if (blockIfReadOnly()) return;
      setData((prev) => ({
        ...prev,
        materials: prev.materials.map((m) =>
          m.id === materialId && orgCourseIdSet.has(m.courseId)
            ? { ...m, status: 'Ready', progress: 100, chunks: m.chunks || 24, error: undefined }
            : m
        ),
      }));
      showToast('Material re-indexed and marked Ready.', 'success');
    },
    [blockIfReadOnly, orgCourseIdSet, showToast]
  );

  const deleteMaterial = useCallback(
    (materialId: string) => {
      if (blockIfReadOnly()) return;
      setData((prev) => ({
        ...prev,
        materials: prev.materials.filter(
          (m) => !(m.id === materialId && orgCourseIdSet.has(m.courseId))
        ),
      }));
      showToast('Material removed.', 'info');
    },
    [blockIfReadOnly, orgCourseIdSet, showToast]
  );

  const addTopic: AppDataContextValue['addTopic'] = useCallback(
    (topic) => {
      if (blockIfReadOnly()) return;
      if (!orgCourseIdSet.has(topic.courseId)) return;
      setData((prev) => ({
        ...prev,
        topics: [
          ...prev.topics,
          {
            ...topic,
            id: `top-${Date.now()}`,
            order: prev.topics.filter((t) => t.courseId === topic.courseId).length + 1,
          },
        ],
      }));
      showToast(`Topic "${topic.title}" added.`, 'success');
    },
    [blockIfReadOnly, orgCourseIdSet, showToast]
  );

  const deleteTopic = useCallback(
    (topicId: string) => {
      if (blockIfReadOnly()) return;
      setData((prev) => ({
        ...prev,
        topics: prev.topics.filter(
          (t) => !(t.id === topicId && orgCourseIdSet.has(t.courseId))
        ),
      }));
      showToast('Topic deleted.', 'info');
    },
    [blockIfReadOnly, orgCourseIdSet, showToast]
  );

  const createQuiz: AppDataContextValue['createQuiz'] = useCallback(
    (quiz) => {
      if (blockIfReadOnly()) return null;
      const targetOrgId = effectiveOrgIdRef.current;
      if (!orgCourseIdSet.has(quiz.courseId)) return null;
      const created: Quiz = { ...quiz, id: `q-${Date.now()}` };
      setData((prev) => ({
        ...prev,
        quizzes: [created, ...prev.quizzes],
        activities: [
          {
            id: `act-${Date.now()}`,
            orgId: targetOrgId ?? undefined,
            icon: 'quiz',
            tone: 'secondary',
            text: `Generated quiz "${created.title}" (${created.status}).`,
            timeAgo: 'Just now',
            role: 'all',
          },
          ...prev.activities,
        ],
      }));
      return created;
    },
    [blockIfReadOnly, orgCourseIdSet]
  );

  const updateQuiz = useCallback(
    (quizId: string, patch: Partial<Quiz>) => {
      if (blockIfReadOnly()) return;
      setData((prev) => ({
        ...prev,
        quizzes: prev.quizzes.map((q) =>
          q.id === quizId && orgCourseIdSet.has(q.courseId) ? { ...q, ...patch } : q
        ),
      }));
    },
    [blockIfReadOnly, orgCourseIdSet]
  );

  const updateQuizQuestions = useCallback(
    (quizId: string, questions: QuizQuestion[]) => {
      if (blockIfReadOnly()) return;
      setData((prev) => ({
        ...prev,
        quizzes: prev.quizzes.map((q) =>
          q.id === quizId && orgCourseIdSet.has(q.courseId) ? { ...q, questions } : q
        ),
      }));
    },
    [blockIfReadOnly, orgCourseIdSet]
  );

  const publishQuiz = useCallback(
    (quizId: string) => {
      if (blockIfReadOnly()) return;
      const targetOrgId = effectiveOrgIdRef.current;
      setData((prev) => {
        const quiz = prev.quizzes.find(
          (q) => q.id === quizId && orgCourseIdSet.has(q.courseId)
        );
        if (!quiz) return prev;
        return {
          ...prev,
          quizzes: prev.quizzes.map((q) =>
            q.id === quizId ? { ...q, status: 'Published' } : q
          ),
          notifications: [
            {
              id: `n-${Date.now()}`,
              orgId: targetOrgId ?? undefined,
              role: 'learner',
              kind: 'publish',
              tone: 'primary',
              title: `New quiz published: ${quiz.title}`,
              description: `${quiz.questions.length} questions · ${quiz.timeLimitMin} min · Ready to attempt.`,
              time: 'Just now',
              read: false,
              actionLabel: 'Take Quiz',
              targetPath: `/quizzes/${quiz.id}/take`,
            },
            ...prev.notifications,
          ],
        };
      });
      showToast('Quiz published and now visible to learners.', 'success');
    },
    [blockIfReadOnly, orgCourseIdSet, showToast]
  );

  const deleteQuiz = useCallback(
    (quizId: string) => {
      if (blockIfReadOnly()) return;
      setData((prev) => ({
        ...prev,
        quizzes: prev.quizzes.filter(
          (q) => !(q.id === quizId && orgCourseIdSet.has(q.courseId))
        ),
      }));
      showToast('Quiz deleted.', 'info');
    },
    [blockIfReadOnly, orgCourseIdSet, showToast]
  );

  const submitQuizAttempt: AppDataContextValue['submitQuizAttempt'] = useCallback(
    (attempt) => {
      if (blockIfReadOnly()) return null;
      const targetOrgId = effectiveOrgIdRef.current;
      if (!orgCourseIdSet.has(attempt.courseId)) return null;
      const created: QuizAttempt = { ...attempt, id: `attempt-${Date.now()}` };
      setData((prev) => {
        const missedTopics = created.answers.filter((a) => !a.isCorrect).map((a) => a.topic);
        const updatedWeak = [...prev.weakTopics];
        missedTopics.forEach((topicName) => {
          const existing = updatedWeak.find(
            (w) => w.name === topicName && w.courseId === created.courseId
          );
          if (existing) {
            existing.missedCount += 1;
            existing.mastery = Math.max(35, existing.mastery - 4);
          } else {
            updatedWeak.push({
              id: `wt-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
              courseId: created.courseId,
              name: topicName,
              mastery: created.scorePercent,
              missedCount: 1,
              severity: created.scorePercent < 60 ? 'error' : 'warning',
              description: `Review missed concepts from "${created.quizTitle}".`,
              quizTopicFilter: topicName,
            });
          }
        });

        return {
          ...prev,
          attempts: [created, ...prev.attempts],
          weakTopics: updatedWeak,
          notifications: [
            {
              id: `n-${Date.now()}`,
              orgId: targetOrgId ?? undefined,
              role: 'trainer',
              kind: 'quiz_done',
              tone: 'success',
              title: `${created.userName} completed ${created.quizTitle}`,
              description: `Scored ${created.scorePercent}% (${created.correctCount}/${created.totalCount}).`,
              time: 'Just now',
              read: false,
              actionLabel: 'View Results',
              targetPath: `/quizzes/${created.quizId}/results`,
            },
            ...prev.notifications,
          ],
          activities: [
            {
              id: `act-${Date.now()}`,
              orgId: targetOrgId ?? undefined,
              icon: 'quiz',
              tone: created.scorePercent >= 70 ? 'success' : 'warning',
              text: `${created.userName} scored ${created.scorePercent}% on ${created.quizTitle}.`,
              timeAgo: 'Just now',
              role: 'all',
            },
            ...prev.activities,
          ],
        };
      });
      return created;
    },
    [blockIfReadOnly, orgCourseIdSet]
  );

  const createAssignment: AppDataContextValue['createAssignment'] = useCallback(
    (input) => {
      if (blockIfReadOnly()) return null;
      const targetOrgId = effectiveOrgIdRef.current;
      if (!orgCourseIdSet.has(input.courseId)) return null;
      const nextCode = `Assignment ${String(orgAssignments.length + 1).padStart(2, '0')}`;
      const created: Assignment = {
        ...input,
        id: `a-${Date.now()}`,
        code: nextCode,
        createdAt: new Date().toLocaleDateString('en-US', {
          month: 'short',
          day: '2-digit',
          year: 'numeric',
        }),
      };
      setData((prev) => ({
        ...prev,
        assignments: [created, ...prev.assignments],
        notifications: [
          {
            id: `n-${Date.now()}`,
            orgId: targetOrgId ?? undefined,
            role: 'learner',
            kind: 'deadline',
            tone: 'primary',
            title: `New assignment: ${created.title}`,
            description: `${created.courseTitle} · Due ${created.dueDate}.`,
            time: 'Just now',
            read: false,
            actionLabel: 'Open Assignment',
            targetPath: `/courses/${created.courseId}/assignments`,
          },
          ...prev.notifications,
        ],
      }));
      showToast(`Assignment "${created.title}" created.`, 'success');
      return created;
    },
    [blockIfReadOnly, orgAssignments.length, orgCourseIdSet, showToast]
  );

  const updateAssignment = useCallback(
    (assignmentId: string, patch: Partial<Assignment>) => {
      if (blockIfReadOnly()) return;
      setData((prev) => ({
        ...prev,
        assignments: prev.assignments.map((a) =>
          a.id === assignmentId && orgCourseIdSet.has(a.courseId) ? { ...a, ...patch } : a
        ),
      }));
    },
    [blockIfReadOnly, orgCourseIdSet]
  );

  const submitLearnerAssignment: AppDataContextValue['submitLearnerAssignment'] = useCallback(
    ({ assignmentId, learner, fileName, fileContent, summaryNotes }) => {
      if (blockIfReadOnly()) return null;
      const targetOrgId = effectiveOrgIdRef.current;
      const assignment = orgAssignments.find((a) => a.id === assignmentId);
      if (!assignment) return null;

      const existing = data.submissions.find(
        (s) => s.assignmentId === assignmentId && s.learnerId === learner.id
      );

      const newSub: Submission = existing
        ? {
            ...existing,
            status: 'Submitted',
            submittedAt: 'Just now',
            fileName: fileName || existing.fileName,
            fileContent: fileContent || existing.fileContent,
            summaryNotes: summaryNotes || existing.summaryNotes,
          }
        : {
            id: `sub-${Date.now()}`,
            assignmentId,
            learnerId: learner.id,
            learnerName: learner.name,
            initials: learner.initials,
            status: 'Submitted',
            submittedAt: 'Just now',
            marks: null,
            draftMarks: null,
            aiMarks: 86,
            aiFeedback:
              'Automated pre-check complete: structure looks solid and matches rubric requirements.',
            trainerFeedback: '',
            summaryNotes: summaryNotes || 'Submitted via Learner Portal.',
            fileName: fileName || 'submission_artifact.zip',
            fileMeta: 'Uploaded just now',
            fileContent: fileContent || '// Learner submission artifact',
            benchmarkOutput: 'Pre-check passed: all required sections detected.',
            rubric: (assignment.rubric ?? []).map((r) => ({
              criterion: r.criterion,
              points: r.points,
              score: Math.round(r.points * 0.85),
            })),
          };

      setData((prev) => ({
        ...prev,
        submissions: existing
          ? prev.submissions.map((s) => (s.id === existing.id ? newSub : s))
          : [newSub, ...prev.submissions],
        notifications: [
          {
            id: `n-${Date.now()}`,
            orgId: targetOrgId ?? undefined,
            role: 'trainer',
            kind: 'submission',
            tone: 'warning',
            title: `${learner.name} submitted ${assignment.title}`,
            description: 'Ready for trainer grading and feedback.',
            time: 'Just now',
            read: false,
            actionLabel: 'Grade Now',
            targetPath: `/assignments/${assignmentId}/submissions`,
          },
          ...prev.notifications,
        ],
      }));
      showToast('Assignment submitted! Your trainer can now grade it.', 'success');
      return newSub;
    },
    [blockIfReadOnly, data.submissions, orgAssignments, showToast]
  );

  const saveSubmissionDraft = useCallback(
    (submissionId: string, draftMarks: number, feedback: string) => {
      if (blockIfReadOnly()) return;
      setData((prev) => ({
        ...prev,
        submissions: prev.submissions.map((s) =>
          s.id === submissionId && orgAssignmentIdSet.has(s.assignmentId)
            ? { ...s, draftMarks, trainerFeedback: feedback }
            : s
        ),
      }));
      showToast('Grading draft saved.', 'info');
    },
    [blockIfReadOnly, orgAssignmentIdSet, showToast]
  );

  const publishSubmissionGrade = useCallback(
    (submissionId: string, marks: number, feedback: string) => {
      if (blockIfReadOnly()) return;
      const targetOrgId = effectiveOrgIdRef.current;
      setData((prev) => {
        const sub = prev.submissions.find(
          (s) => s.id === submissionId && orgAssignmentIdSet.has(s.assignmentId)
        );
        if (!sub) return prev;
        const assignment = prev.assignments.find((a) => a.id === sub.assignmentId);
        return {
          ...prev,
          submissions: prev.submissions.map((s) =>
            s.id === submissionId
              ? { ...s, status: 'Graded', marks, draftMarks: marks, trainerFeedback: feedback }
              : s
          ),
          notifications: [
            {
              id: `n-${Date.now()}`,
              orgId: targetOrgId ?? undefined,
              role: 'learner',
              kind: 'quiz_done',
              tone: 'success',
              title: `Grade published: ${marks}/${assignment?.totalMarks ?? 100}`,
              description: `${assignment?.title ?? 'Assignment'} feedback is now available.`,
              time: 'Just now',
              read: false,
              actionLabel: 'View Feedback',
              targetPath: `/courses/${assignment?.courseId ?? 'c1'}/assignments`,
            },
            ...prev.notifications,
          ],
        };
      });
      showToast('Grade published! Learner can now view marks and feedback.', 'success');
    },
    [blockIfReadOnly, orgAssignmentIdSet, showToast]
  );

  const createInvitation = useCallback(
    (email: string, role: UserRole, invitedBy: string) => {
      if (blockIfReadOnly()) return;
      const targetOrg = activeOrg;
      if (!targetOrg) return;
      const token = `inv-${Date.now().toString(36)}`;
      setData((prev) => ({
        ...prev,
        invitations: [
          {
            id: `inv-${Date.now()}`,
            orgId: targetOrg.id,
            orgName: targetOrg.name,
            orgInitials: targetOrg.initials,
            email: email.trim().toLowerCase(),
            role,
            status: 'Pending',
            invitedBy,
            createdAt: 'Just now',
            token,
          },
          ...prev.invitations,
        ],
      }));
      showToast(`Invitation sent to ${email}. Token: ${token}`, 'success');
    },
    [activeOrg, blockIfReadOnly, showToast]
  );

  const deleteInvitation = useCallback(
    (inviteId: string) => {
      if (blockIfReadOnly()) return;
      const targetOrgId = effectiveOrgIdRef.current;
      setData((prev) => ({
        ...prev,
        invitations: prev.invitations.filter(
          (i) => !(i.id === inviteId && i.orgId === targetOrgId)
        ),
      }));
      showToast('Invitation revoked.', 'info');
    },
    [blockIfReadOnly, showToast]
  );

  const updateMemberRole = useCallback(
    (memberId: string, role: UserRole) => {
      if (blockIfReadOnly()) return;
      const targetOrgId = effectiveOrgIdRef.current;
      if (!targetOrgId) return;
      setData((prev) => ({
        ...prev,
        memberships: prev.memberships.map((m) =>
          m.userId === memberId && m.orgId === targetOrgId ? { ...m, role } : m
        ),
        members: prev.members.map((m) =>
          m.id === memberId && m.orgId === targetOrgId && !m.is_superadmin ? { ...m, role } : m
        ),
      }));
      showToast(`Member role updated to ${role}.`, 'success');
    },
    [blockIfReadOnly, showToast]
  );

  const markNotificationRead = useCallback(
    (id: string) => {
      if (blockIfReadOnly()) return;
      setData((prev) => ({
        ...prev,
        notifications: prev.notifications.map((n) =>
          n.id === id ? { ...n, read: true } : n
        ),
      }));
    },
    [blockIfReadOnly]
  );

  const markAllNotificationsRead = useCallback(() => {
    if (blockIfReadOnly()) return;
    const targetOrgId = effectiveOrgIdRef.current;
    setData((prev) => ({
      ...prev,
      notifications: prev.notifications.map((n) =>
        n.orgId === targetOrgId ? { ...n, read: true } : n
      ),
    }));
    showToast('All notifications marked as read.', 'success');
  }, [blockIfReadOnly, showToast]);

  const createTutorConversation = useCallback(
    (courseId: string, title = 'New study session'): TutorConversation | null => {
      if (blockIfReadOnly()) return null;
      if (!orgCourseIdSet.has(courseId)) return null;
      const conv: TutorConversation = {
        id: `conv-${Date.now()}`,
        courseId,
        title,
        metaDate: 'Just now',
        citationCount: 0,
        messages: [],
      };
      setData((prev) => ({
        ...prev,
        tutorConversations: [conv, ...prev.tutorConversations],
      }));
      return conv;
    },
    [blockIfReadOnly, orgCourseIdSet]
  );

  const appendTutorMessage = useCallback(
    (conversationId: string, msg: TutorMessage) => {
      if (blockIfReadOnly()) return;
      setData((prev) => ({
        ...prev,
        tutorConversations: prev.tutorConversations.map((c) => {
          if (c.id !== conversationId || !orgCourseIdSet.has(c.courseId)) return c;
          const nextTitle =
            c.messages.length === 0 && msg.role === 'user'
              ? msg.content.slice(0, 36) + (msg.content.length > 36 ? '…' : '')
              : c.title;
          return {
            ...c,
            title: nextTitle,
            metaDate: 'Just now',
            citationCount: c.citationCount + (msg.citations?.length ?? 0),
            messages: [...c.messages, msg],
          };
        }),
      }));
    },
    [blockIfReadOnly, orgCourseIdSet]
  );

  const updateTutorMessage = useCallback(
    (conversationId: string, messageId: string, patch: Partial<TutorMessage>) => {
      if (blockIfReadOnly()) return;
      setData((prev) => ({
        ...prev,
        tutorConversations: prev.tutorConversations.map((c) =>
          c.id !== conversationId || !orgCourseIdSet.has(c.courseId)
            ? c
            : {
                ...c,
                messages: c.messages.map((m) =>
                  m.id === messageId ? { ...m, ...patch } : m
                ),
              }
        ),
      }));
    },
    [blockIfReadOnly, orgCourseIdSet]
  );

  const deleteTutorConversation = useCallback(
    (conversationId: string) => {
      if (blockIfReadOnly()) return;
      setData((prev) => ({
        ...prev,
        tutorConversations: prev.tutorConversations.filter(
          (c) => !(c.id === conversationId && orgCourseIdSet.has(c.courseId))
        ),
      }));
    },
    [blockIfReadOnly, orgCourseIdSet]
  );

  const recordMockAIUsage: AppDataContextValue['recordMockAIUsage'] = useCallback(
    (params) => {
      // Never record usage during View As read-only mode
      if (isReadOnlyRef.current) return;
      if (!params.operationId || !params.orgId || !params.accountId) return;
      const record = createAIUsageRecord(params);
      setData((prev) => {
        if (prev.aiUsageRecords.some((r) => r.operationId === record.operationId)) {
          return prev;
        }
        return {
          ...prev,
          aiUsageRecords: [...prev.aiUsageRecords, record],
        };
      });
    },
    []
  );

  const addEvaluationRun = useCallback(
    (courseId: string): EvaluationRun | null => {
      if (blockIfReadOnly()) return null;
      if (!orgCourseIdSet.has(courseId)) return null;
      const targetOrgId = effectiveOrgIdRef.current;
      const actorId = authenticatedUser?.id;
      const runId = `ev-${Date.now()}`;
      const nextNum = data.evaluationRuns.length + 1;
      const run: EvaluationRun = {
        id: runId,
        courseId,
        runNumber: nextNum,
        timestamp: new Date().toLocaleDateString('en-US', {
          month: 'short',
          day: '2-digit',
          year: 'numeric',
        }),
        promptsCount: 50,
        faithfulness: Math.min(98.5, Number((94.2 + Math.random() * 2.2).toFixed(1))),
        distractorQuality: Math.min(95.0, Number((88.5 + Math.random() * 3.0).toFixed(1))),
        hallucinationRate: Math.max(0.8, Number((1.9 - Math.random() * 0.6).toFixed(1))),
        meanLatency: Number((1.25 + Math.random() * 0.25).toFixed(2)),
        p95Latency: Number((1.95 + Math.random() * 0.35).toFixed(2)),
        compositeScore: Math.min(96.5, Number((91.8 + Math.random() * 2.0).toFixed(1))),
      };
      setData((prev) => {
        const usageRecord =
          targetOrgId && actorId
            ? createAIUsageRecord({
                operationId: `op-eval-${runId}`,
                orgId: targetOrgId,
                accountId: actorId,
                courseId,
                feature: 'ai_quality_evaluation',
                modelId: 'meridian-eval-demo',
                inputTokens: 42000,
                outputTokens: 10800,
              })
            : null;
        const shouldAppendUsage =
          usageRecord &&
          !prev.aiUsageRecords.some((r) => r.operationId === usageRecord.operationId);
        return {
          ...prev,
          evaluationRuns: [...prev.evaluationRuns, run],
          aiUsageRecords: shouldAppendUsage
            ? [...prev.aiUsageRecords, usageRecord]
            : prev.aiUsageRecords,
        };
      });
      showToast(
        `Evaluation Run #${run.runNumber} completed (${run.compositeScore}% composite).`,
        'success'
      );
      return run;
    },
    [authenticatedUser?.id, blockIfReadOnly, data.evaluationRuns.length, orgCourseIdSet, showToast]
  );

  const resetDemoData = useCallback(() => {
    if (blockIfReadOnly()) return;
    const fresh = createSeedAppData();
    setData(fresh);
    showToast('Demo data reset to defaults.', 'info');
  }, [blockIfReadOnly, showToast]);

  return (
    <AppDataContext.Provider
      value={{
        data,
        activeOrg,
        effectiveOrgId,
        orgCourses,
        orgTopics,
        orgMaterials,
        orgQuizzes,
        orgAttempts,
        orgAssignments,
        orgSubmissions,
        orgInvitations,
        orgMembers,
        orgEvaluationRuns,
        orgTutorConversations,
        orgNotifications,
        orgActivities,
        orgWeakTopics,
        orgStrongTopics,
        isReadOnly,
        setActiveOrg,
        updateOrgName,
        addOrganisation,
        setAccountStatus,
        addCourse,
        updateCourse,
        toggleLessonComplete,
        enrollLearnerInCourse,
        removeLearnerFromCourse,
        addMaterial,
        retryMaterial,
        deleteMaterial,
        addTopic,
        deleteTopic,
        createQuiz,
        updateQuiz,
        updateQuizQuestions,
        publishQuiz,
        deleteQuiz,
        submitQuizAttempt,
        createAssignment,
        updateAssignment,
        submitLearnerAssignment,
        saveSubmissionDraft,
        publishSubmissionGrade,
        createInvitation,
        deleteInvitation,
        updateMemberRole,
        markNotificationRead,
        markAllNotificationsRead,
        createTutorConversation,
        appendTutorMessage,
        updateTutorMessage,
        deleteTutorConversation,
        addEvaluationRun,
        recordMockAIUsage,
        resetDemoData,
      }}
    >
      <AuthContext.Provider
        value={{
          session,
          authenticatedUser,
          currentUser: effectiveUser,
          effectiveUser,
          effectiveRole,
          effectiveOrgId,
          selectedOrgId: validSelectedOrg?.id ?? null,
          selectedOrg: validSelectedOrg,
          viewAs: validViewAs,
          viewAsOrg,
          isSuperAdmin,
          isReadOnly,
          isAuthenticated: Boolean(authenticatedUser),
          activeMemberships,
          login,
          signup,
          acceptInvite,
          logout,
          updateCurrentUser,
          enterOrganization,
          leaveOrganization,
          startViewAs,
          leaveViewAs,
        }}
      >
        {children}
      </AuthContext.Provider>
    </AppDataContext.Provider>
  );
}

export function useAppData() {
  const ctx = useContext(AppDataContext);
  if (!ctx) throw new Error('useAppData must be used within AppProviders');
  return ctx;
}

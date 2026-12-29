import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { FullPageLoading, LoadError } from '@/components/common/States';
import { api, ApiError, auth, errorText, refreshSession, setSessionLostHandler, type ApiUser } from '@/services/apiClient';
import { computeInitials } from '@/services/authService';
import { loadLiveData, ORG, pageRole, type LiveData } from '@/services/liveData';
import type { AppDataState, UserProfile } from '@/types';
import { AppDataContext, type AppDataContextValue } from './AppDataContext';
import { AuthContext, type AuthContextValue, type AuthResult } from './AuthContext';
import { LiveContext } from './LiveContext';
import { useToast } from './ToastContext';

/** Lists older than this are read again when the user opens another page or comes back to the tab. */
const STALE_MS = 20_000;
const NOTHING: LiveData = {
  courses: [], topics: [], materials: [], quizzes: [], attempts: [], assignments: [], submissions: [], members: [],
  invitations: [], notifications: [], activities: [], weakTopics: [], strongTopics: [],
};

/** Parts of the sample-data interface that the live pages never use: they call the API themselves. */
function notUsed(): never {
  throw new Error('This action belongs to the sample-data mode.');
}

function readIds(userId: string): string[] {
  try {
    return JSON.parse(localStorage.getItem(`meridian_read_${userId}`) ?? '[]');
  } catch {
    return [];
  }
}

export default function LiveProviders({ children }: { children: React.ReactNode }) {
  const { showToast } = useToast();
  const location = useLocation();
  const [user, setUser] = useState<ApiUser | null>(null);
  const [data, setData] = useState<LiveData>(NOTHING);
  const [read, setRead] = useState<string[]>([]);
  const [boot, setBoot] = useState<{ state: 'loading' | 'done' } | { state: 'error'; message: string }>({
    state: 'loading',
  });
  const userRef = useRef<ApiUser | null>(null);
  const loadNo = useRef(0);
  const loadedAt = useRef(0);
  const startNo = useRef(0);

  /** Lists first, then the user: a page never appears signed in but empty. */
  const enter = useCallback(async (next: ApiUser) => {
    const mine = ++loadNo.current;
    const loaded = await loadLiveData(next);
    if (mine !== loadNo.current) return;
    userRef.current = next;
    loadedAt.current = Date.now();
    setData(loaded);
    setRead(readIds(next.id));
    setUser(next);
  }, []);

  const leave = useCallback(() => {
    loadNo.current += 1;
    userRef.current = null;
    setUser(null);
    setData(NOTHING);
  }, []);

  const reload = useCallback(async () => {
    const current = userRef.current;
    if (!current) return;
    const mine = ++loadNo.current;
    loadedAt.current = Date.now();
    try {
      const loaded = await loadLiveData(current);
      if (mine === loadNo.current) setData(loaded);
    } catch (err) {
      if (userRef.current && mine === loadNo.current) showToast(errorText(err), 'error');
    }
  }, [showToast]);

  const start = useCallback(async () => {
    const mine = ++startNo.current; // only the newest start may end the loading screen
    setBoot({ state: 'loading' });
    try {
      const saved = await refreshSession();
      if (saved) await enter(saved);
      if (mine === startNo.current) setBoot({ state: 'done' });
    } catch (err) {
      if (mine === startNo.current) setBoot({ state: 'error', message: errorText(err) });
    }
  }, [enter]);

  useEffect(() => {
    setSessionLostHandler(() => {
      if (!userRef.current) return;
      leave();
      showToast('Your session has ended. Please log in again.', 'warning');
    });
    void start();
  }, [leave, showToast, start]);

  useEffect(() => {
    const refreshIfOld = () => {
      if (document.visibilityState === 'visible' && Date.now() - loadedAt.current > STALE_MS) void reload();
    };
    refreshIfOld();
    // Also while a page stays open, so new results and submissions appear on their own.
    const timer = window.setInterval(refreshIfOld, 5000);
    document.addEventListener('visibilitychange', refreshIfOld);
    return () => {
      window.clearInterval(timer);
      document.removeEventListener('visibilitychange', refreshIfOld);
    };
  }, [location.pathname, reload]);

  // ---------- Signing in and out ----------
  const authValue = useMemo<AuthContextValue>(() => {
    const signIn = async (call: () => Promise<ApiUser>, greeting: (u: ApiUser) => string): Promise<AuthResult> => {
      try {
        const next = await call();
        await enter(next);
        showToast(greeting(next), 'success');
        return { ok: true, redirectTo: '/' };
      } catch (err) {
        return { ok: false, error: errorText(err) };
      }
    };
    const profile: UserProfile | null = user && {
      id: user.id,
      name: user.name,
      email: user.email,
      role: pageRole(user.role),
      initials: computeInitials(user.name),
      status: 'Active',
      accountStatus: 'Active',
      joinedAt: '',
      enrolledCourseIds: user.role === 'learner' ? data.courses.map((c) => c.id) : [],
      is_superadmin: user.role === 'super_admin',
    };
    const unavailable = (): AuthResult => ({ ok: false, error: 'This is not available.' });
    return {
      session: user ? { isAuthenticated: true, userId: user.id } : null,
      authenticatedUser: profile,
      currentUser: profile,
      effectiveUser: profile,
      effectiveRole: user ? pageRole(user.role) : null,
      effectiveOrgId: user ? ORG.id : null,
      selectedOrgId: null,
      selectedOrg: null,
      viewAs: null,
      viewAsOrg: null,
      // The platform console manages several organisations; the backend has one, run from the admin pages.
      // Labels use is_superadmin of the account instead.
      isSuperAdmin: false,
      isReadOnly: false,
      isAuthenticated: Boolean(user),
      activeMemberships: [],
      login: (email, password) => {
        if (!email.trim() || !password) return { ok: false, error: 'Enter your email address and password.' };
        return signIn(() => auth.login(email.trim(), password), (u) => `Signed in as ${u.name}.`);
      },
      signup: () => ({ ok: false, error: 'Accounts are created by invitation. Ask your administrator for one.' }),
      acceptInvite: (token, name, password) => {
        if (name.trim().length < 2) return { ok: false, error: 'Please enter your full name.' };
        if (password.length < 10) return { ok: false, error: 'Password must be at least 10 characters long.' };
        return signIn(() => auth.acceptInvite(token, name.trim(), password), (u) => `Welcome, ${u.name}.`);
      },
      logout: () => {
        auth.logout();
        leave();
        showToast('You have been logged out.', 'info');
      },
      updateCurrentUser: notUsed,
      enterOrganization: () => false,
      leaveOrganization: () => undefined,
      startViewAs: unavailable,
      leaveViewAs: () => undefined,
    };
  }, [data.courses, enter, leave, showToast, user]);

  // ---------- Lists and the actions of the shared pages ----------
  const appValue = useMemo<AppDataContextValue>(() => {
    const change = async (action: () => Promise<unknown>, done: string) => {
      try {
        await action();
        await reload();
        showToast(done, 'success');
        return true;
      } catch (err) {
        showToast(errorText(err), 'error');
        if (err instanceof ApiError && (err.status === 404 || err.status === 409)) void reload();
        return false;
      }
    };
    const act = (action: () => Promise<unknown>, done: string) => change(action, done).then(() => undefined);
    const markRead = (ids: string[]) => {
      if (!user) return;
      const next = [...new Set([...readIds(user.id), ...ids])].slice(-500);
      localStorage.setItem(`meridian_read_${user.id}`, JSON.stringify(next));
      setRead(next);
    };
    const state: AppDataState = {
      organisations: [ORG], activeOrgId: ORG.id, memberships: [], members: data.members, courses: data.courses,
      topics: data.topics, materials: data.materials, quizzes: data.quizzes, attempts: data.attempts,
      assignments: data.assignments, submissions: data.submissions, invitations: data.invitations,
      notifications: data.notifications, activities: data.activities, tutorConversations: [], evaluationRuns: [],
      weakTopics: data.weakTopics, strongTopics: data.strongTopics, aiUsageRecords: [],
    };
    return {
      data: state,
      activeOrg: ORG,
      effectiveOrgId: ORG.id,
      orgCourses: data.courses,
      orgTopics: data.topics,
      orgMaterials: data.materials,
      orgQuizzes: data.quizzes,
      orgAttempts: data.attempts,
      orgAssignments: data.assignments,
      orgSubmissions: data.submissions,
      orgInvitations: data.invitations,
      orgMembers: data.members,
      orgEvaluationRuns: [],
      orgTutorConversations: [],
      orgNotifications: data.notifications.map((n) => ({ ...n, read: read.includes(n.id) })),
      orgActivities: data.activities,
      orgWeakTopics: data.weakTopics,
      orgStrongTopics: data.strongTopics,
      isReadOnly: false,

      addCourse: async (course) => {
        const body = { title: course.title.trim(), description: course.description.trim() || null };
        await act(() => api.post('/courses', body), 'Course created.');
        return null;
      },
      enrollLearnerInCourse: (courseId, id) =>
        act(() => api.post(`/courses/${courseId}/enrollments`, { user_ids: [id] }), 'Learner enrolled.'),
      removeLearnerFromCourse: (courseId, id) =>
        act(() => api.delete(`/courses/${courseId}/enrollments/${id}`), 'Learner removed from the course.'),
      publishQuiz: (id) => act(() => api.post(`/quizzes/${id}/publish`), 'Quiz published to learners.'),
      deleteQuiz: async (id) => {
        const quiz = data.quizzes.find((q) => q.id === id);
        const tries = data.attempts.filter((a) => a.quizId === id).length;
        const loss = tries ? ` The results of ${tries} attempt(s) are deleted too.` : '';
        if (!window.confirm(`Delete "${quiz?.title ?? 'this quiz'}"?${loss} This cannot be undone.`)) return;
        await act(() => api.delete(`/quizzes/${id}`), 'Quiz deleted.');
      },
      markNotificationRead: (id) => markRead([id]),
      markAllNotificationsRead: () => markRead(data.notifications.map((n) => n.id)),

      setActiveOrg: notUsed, updateOrgName: notUsed, addOrganisation: notUsed, setAccountStatus: notUsed,
      updateCourse: notUsed, toggleLessonComplete: notUsed, addMaterial: notUsed, retryMaterial: notUsed,
      deleteMaterial: notUsed, addTopic: notUsed, deleteTopic: notUsed, createQuiz: notUsed, updateQuiz: notUsed,
      updateQuizQuestions: notUsed, submitQuizAttempt: notUsed, createAssignment: notUsed, updateAssignment: notUsed,
      submitLearnerAssignment: notUsed, saveSubmissionDraft: notUsed, publishSubmissionGrade: notUsed,
      createInvitation: notUsed, deleteInvitation: notUsed, updateMemberRole: notUsed,
      createTutorConversation: notUsed, appendTutorMessage: notUsed, updateTutorMessage: notUsed,
      deleteTutorConversation: notUsed, addEvaluationRun: notUsed, recordMockAIUsage: notUsed, resetDemoData: notUsed,
    };
  }, [data, read, reload, showToast, user]);

  const liveValue = useMemo(
    () => ({
      user,
      reload,
      setUser: (next: ApiUser) => {
        userRef.current = next;
        setUser(next);
      },
    }),
    [reload, user]
  );

  if (boot.state === 'loading') return <FullPageLoading />;
  if (boot.state === 'error') return <LoadError message={boot.message} onRetry={() => void start()} />;

  return (
    <LiveContext.Provider value={liveValue}>
      <AppDataContext.Provider value={appValue}>
        <AuthContext.Provider value={authValue}>{children}</AuthContext.Provider>
      </AppDataContext.Provider>
    </LiveContext.Provider>
  );
}

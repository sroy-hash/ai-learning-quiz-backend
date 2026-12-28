import { createContext, useContext } from 'react';
import type {
  AccountStatus,
  ActivityItem,
  AIModelId,
  AIUsageFeature,
  AppDataState,
  Assignment,
  Course,
  EvaluationRun,
  Invitation,
  MaterialItem,
  NotificationItem,
  Organisation,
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

/** What the pages read and do. Filled by LiveProviders (the API) or DemoProviders (sample data). */
export interface AppDataContextValue {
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
  addCourse: (course: Pick<Course, 'title' | 'description' | 'accent' | 'icon'> & { creator?: string }) => Course | null | Promise<Course | null>;
  updateCourse: (courseId: string, patch: Partial<Course>) => void;
  toggleLessonComplete: (courseId: string, moduleId: string, lessonId: string) => void;
  enrollLearnerInCourse: (courseId: string, memberId: string) => void | Promise<void>;
  removeLearnerFromCourse: (courseId: string, memberId: string) => void | Promise<void>;
  // Materials & topics
  addMaterial: (material: Omit<MaterialItem, 'id' | 'uploadedAt'>) => void;
  retryMaterial: (materialId: string) => void | Promise<void>;
  deleteMaterial: (materialId: string) => void | Promise<void>;
  addTopic: (topic: Omit<Topic, 'id' | 'order'>) => void | Promise<void>;
  deleteTopic: (topicId: string) => void | Promise<void>;
  // Quizzes & attempts
  createQuiz: (quiz: Omit<Quiz, 'id'>) => Quiz | null;
  updateQuiz: (quizId: string, patch: Partial<Quiz>) => void;
  updateQuizQuestions: (quizId: string, questions: QuizQuestion[]) => void;
  publishQuiz: (quizId: string) => void | Promise<void>;
  deleteQuiz: (quizId: string) => void | Promise<void>;
  submitQuizAttempt: (attempt: Omit<QuizAttempt, 'id'>) => QuizAttempt | null;
  // Assignments & submissions
  createAssignment: (assignment: Omit<Assignment, 'id' | 'code' | 'createdAt'>) => Assignment | null;
  updateAssignment: (assignmentId: string, patch: Partial<Assignment>) => void | Promise<void>;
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
  deleteInvitation: (inviteId: string) => void | Promise<void>;
  updateMemberRole: (memberId: string, role: UserRole) => void | Promise<void>;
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

export const AppDataContext = createContext<AppDataContextValue | null>(null);

export function useAppData() {
  const ctx = useContext(AppDataContext);
  if (!ctx) throw new Error('useAppData must be used within AppProviders');
  return ctx;
}

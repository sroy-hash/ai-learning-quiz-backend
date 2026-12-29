import { api, type ApiUser } from './apiClient';
import { computeInitials } from './authService';
import { formatBytes, formatDate, formatDateTime, formatDuration, timeAgo } from './format';
import type {
  ActivityItem, Assignment, Course, Invitation, MaterialItem, NotificationItem, Quiz, QuizAttempt,
  StrongTopicItem, Submission, Topic, UserProfile, UserRole, WeakTopicItem,
} from '@/types';

/** Reads GET /workspace (and the people lists) and turns them into the shapes the pages already use. */

const PASS_MARK = 70;
export const ORG = { id: 'workspace', name: 'Nisum', workspace: 'Meridian Learn', initials: 'N' };

interface Workspace {
  courses: {
    id: string; title: string; description: string | null; creator_name: string | null; created_at: string;
    ready_document_count: number; enrollment_count: number; enrolled_user_ids: string[];
  }[];
  topics: {
    id: string; course_id: string; title: string; position: number; question_count: number; document_count: number;
  }[];
  documents: {
    id: string; course_id: string; filename: string; size_bytes: number;
    status: 'uploaded' | 'processing' | 'ready' | 'failed'; error_message: string | null;
    page_count: number | null; chunk_count: number; created_at: string; uploaded_by_name: string | null;
  }[];
  quizzes: {
    id: string; course_id: string; title: string; description: string | null; difficulty: string;
    status: 'draft' | 'published' | 'archived'; time_limit_minutes: number | null; due_at: string | null;
    question_count: number;
  }[];
  attempts: {
    id: string; quiz_id: string; quiz_title: string; course_id: string; user_id: string; user_name: string;
    status: 'in_progress' | 'submitted'; started_at: string; submitted_at: string | null;
    score: number | null; max_score: number | null; question_count: number; answered_count: number;
    correct_count: number;
  }[];
  assignments: {
    id: string; course_id: string; title: string; instructions: string;
    status: 'draft' | 'published' | 'archived'; due_at: string | null; created_at: string; total_marks: number;
  }[];
  submissions: {
    id: string; assignment_id: string; user_id: string; user_name: string; status: string; is_late: boolean;
    submitted_at: string; final_marks: number | null; ai_marks: number | null;
  }[];
  topic_accuracy: { topic_id: string; course_id: string; title: string; answered: number; correct: number }[];
}

interface ApiAccount {
  id: string; email: string; full_name: string; role?: ApiUser['role']; is_active?: boolean; created_at?: string;
}

export interface LiveData {
  courses: Course[];
  topics: Topic[];
  materials: MaterialItem[];
  quizzes: Quiz[];
  attempts: QuizAttempt[];
  assignments: Assignment[];
  submissions: Submission[];
  members: Array<UserProfile & { orgRole: UserRole }>;
  invitations: Invitation[];
  notifications: NotificationItem[];
  activities: ActivityItem[];
  weakTopics: WeakTopicItem[];
  strongTopics: StrongTopicItem[];
}

export function pageRole(role: ApiUser['role']): UserRole {
  return role === 'super_admin' ? 'admin' : role;
}

function shorten(text: string, length = 28): string {
  return text.length > length ? `${text.slice(0, length - 1).trimEnd()}…` : text;
}

function capital(text: string) {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

const QUIZ_STATUS = { draft: 'Draft', published: 'Published', archived: 'Closed' } as const;
const DOCUMENT_STATUS = {
  uploaded: 'Uploading', processing: 'Processing', ready: 'Ready', failed: 'Failed',
} as const;

function fileType(name: string): MaterialItem['fileType'] {
  const suffix = name.split('.').pop()?.toUpperCase();
  return suffix === 'PDF' || suffix === 'DOCX' || suffix === 'MD' ? suffix : 'TXT';
}

export async function loadLiveData(user: ApiUser): Promise<LiveData> {
  const isAdmin = user.role === 'admin' || user.role === 'super_admin';
  const [w, people, invites] = await Promise.all([
    api.get<Workspace>('/workspace'),
    isAdmin
      ? api.all<ApiAccount>('/users')
      : user.role === 'trainer'
      ? api.all<ApiAccount>('/learners')
      : Promise.resolve([]),
    isAdmin
      ? api.all<{ id: string; email: string; role: UserRole; invited_by: string | null; status: string; created_at: string }>('/invitations')
      : Promise.resolve([]),
  ]);

  const submitted = w.attempts.filter((a) => a.status === 'submitted' && a.submitted_at);
  const courseTitle = new Map(w.courses.map((c) => [c.id, c.title]));

  const attempts: QuizAttempt[] = submitted.map((a) => {
    const percent = a.max_score ? Math.round(((a.score ?? 0) / a.max_score) * 100) : 0;
    return {
      id: a.id,
      quizId: a.quiz_id,
      quizTitle: a.quiz_title,
      courseId: a.course_id,
      courseTitle: courseTitle.get(a.course_id) ?? '',
      userId: a.user_id,
      userName: a.user_name,
      scorePercent: percent,
      rawScore: a.score ?? undefined,
      maxScore: a.max_score ?? undefined,
      correctCount: a.correct_count,
      totalCount: a.question_count,
      incorrectCount: a.answered_count - a.correct_count,
      unansweredCount: a.question_count - a.answered_count,
      duration: formatDuration(a.started_at, a.submitted_at!),
      completedAt: formatDateTime(a.submitted_at),
      status: percent >= PASS_MARK ? 'Passed' : 'Needs Review',
      answers: [],
    };
  });

  const quizzes: Quiz[] = w.quizzes.map((q) => ({
    id: q.id,
    courseId: q.course_id,
    title: q.title,
    description: q.description ?? undefined,
    topic: courseTitle.get(q.course_id) ?? '',
    difficulty: capital(q.difficulty) as Quiz['difficulty'],
    timeLimitMin: q.time_limit_minutes ?? 0,
    dueDate: q.due_at ? formatDateTime(q.due_at) : 'not set',
    dueIso: q.due_at ?? '',
    status: QUIZ_STATUS[q.status],
    questions: [],
    questionCount: q.question_count,
    openAttemptId: w.attempts.find(
      (a) => a.quiz_id === q.id && a.user_id === user.id && a.status === 'in_progress'
    )?.id,
  }));

  const assignments: Assignment[] = w.assignments.map((a) => ({
    id: a.id,
    code: a.id.slice(0, 6).toUpperCase(),
    courseId: a.course_id,
    courseTitle: courseTitle.get(a.course_id) ?? '',
    topic: '',
    title: a.title,
    description: a.instructions,
    instructions: a.instructions,
    requirements: '',
    createdAt: a.created_at,
    dueDate: a.due_at ? formatDateTime(a.due_at) : 'not set',
    dueIso: a.due_at ?? '',
    daysLeftLabel: '',
    totalMarks: a.total_marks,
    status: QUIZ_STATUS[a.status],
    enrolled: w.courses.find((c) => c.id === a.course_id)?.enrollment_count ?? 0,
    resubmittable: false,
    rubric: [],
  }));

  const submissions: Submission[] = w.submissions.map((s) => ({
    id: s.id,
    assignmentId: s.assignment_id,
    learnerId: s.user_id,
    learnerName: s.user_name,
    initials: computeInitials(s.user_name),
    status: s.status === 'graded' ? 'Graded' : 'Submitted',
    submittedAt: formatDateTime(s.submitted_at),
    marks: s.final_marks,
    draftMarks: null,
    aiMarks: s.ai_marks,
    aiFeedback: '',
    trainerFeedback: '',
    summaryNotes: '',
    fileName: '',
    fileMeta: '',
    fileContent: '',
    benchmarkOutput: '',
    rubric: [],
  }));

  const courses: Course[] = w.courses.map((c) => {
    const scores = attempts.filter((a) => a.courseId === c.id).map((a) => a.scorePercent);
    const published = quizzes.filter((q) => q.courseId === c.id && q.status === 'Published');
    const todo = published.filter((q) => !attempts.some((a) => a.quizId === q.id && a.userId === user.id));
    const next = todo[0]?.title ?? (published.length ? 'All quizzes done' : 'No quizzes yet');
    const work = new Set(assignments.filter((a) => a.courseId === c.id).map((a) => a.id));
    return {
      id: c.id,
      code: c.id.slice(0, 6).toUpperCase(),
      orgId: ORG.id,
      title: c.title,
      shortTitle: shorten(c.title),
      description: c.description ?? '',
      creator: c.creator_name ?? 'Unknown',
      instructor: c.creator_name ?? 'Unknown',
      icon: 'menu_book',
      iconKey: 'code',
      accent: 'primary',
      status: 'Active',
      enrolledCount: c.enrollment_count,
      enrolledMemberIds: c.enrolled_user_ids,
      pendingGrading: submissions.filter((s) => work.has(s.assignmentId) && s.status === 'Submitted').length,
      avgScore: scores.length ? Math.round(scores.reduce((sum, x) => sum + x, 0) / scores.length) : 0,
      progress: published.length ? Math.round(((published.length - todo.length) / published.length) * 100) : 0,
      lastModuleLabel: next,
      lastLesson: next,
      modules: [],
      readyDocuments: c.ready_document_count,
    };
  });

  const enrolledIn = (id: string) => w.courses.filter((c) => c.enrolled_user_ids.includes(id)).map((c) => c.id);
  const accounts: ApiAccount[] = people.length
    ? people
    : [{ id: user.id, email: user.email, full_name: user.name, role: user.role }];
  const names = new Map(accounts.map((a) => [a.id, a.full_name]));

  const topics = w.topic_accuracy.map((t) => ({ ...t, mastery: Math.round((t.correct / t.answered) * 100) }));

  return {
    courses,
    quizzes,
    attempts,
    assignments,
    submissions,
    topics: w.topics.map((t) => ({
      id: t.id, courseId: t.course_id, order: t.position, title: t.title, summary: '',
      docsCount: t.document_count, questionsCount: t.question_count,
    })),
    materials: w.documents.map((d) => ({
      id: d.id,
      courseId: d.course_id,
      title: d.filename,
      fileType: fileType(d.filename),
      sizeLabel: formatBytes(d.size_bytes),
      pages: d.page_count ?? 0,
      chunks: d.chunk_count,
      status: DOCUMENT_STATUS[d.status],
      progress: d.status === 'ready' ? 100 : 0,
      uploadedBy: d.uploaded_by_name ?? 'Unknown',
      uploadedAt: formatDateTime(d.created_at),
      summary: '',
      error: d.error_message ?? undefined,
    })),
    members: accounts.map((a) => ({
      id: a.id,
      name: a.full_name,
      email: a.email,
      initials: computeInitials(a.full_name),
      orgRole: pageRole(a.role ?? 'learner'),
      is_superadmin: a.role === 'super_admin',
      status: a.is_active === false ? 'Inactive' : 'Active',
      accountStatus: a.is_active === false ? 'Inactive' : 'Active',
      joinedAt: formatDate(a.created_at),
      enrolledCourseIds: user.role === 'learner' ? w.courses.map((c) => c.id) : enrolledIn(a.id),
    })),
    invitations: invites
      .filter((i) => i.status === 'pending' || i.status === 'accepted')
      .map((i) => ({
        id: i.id, orgId: ORG.id, orgName: ORG.name, orgInitials: ORG.initials, email: i.email, role: i.role,
        status: i.status === 'accepted' ? 'Accepted' : 'Pending',
        invitedBy: (i.invited_by && names.get(i.invited_by)) || 'Unknown',
        createdAt: formatDate(i.created_at), token: '',
      })),
    weakTopics: topics
      .filter((t) => t.mastery < PASS_MARK)
      .sort((a, b) => a.mastery - b.mastery)
      .map((t) => ({
        id: t.topic_id, courseId: t.course_id, name: t.title, mastery: t.mastery,
        missedCount: t.answered - t.correct, severity: t.mastery < 50 ? 'error' : 'warning',
        description: `${t.correct} of ${t.answered} answers on this topic were correct.`,
        quizTopicFilter: t.title,
      })),
    strongTopics: topics
      .filter((t) => t.mastery >= PASS_MARK)
      .sort((a, b) => b.mastery - a.mastery)
      .map((t) => ({
        id: t.topic_id, courseId: t.course_id, name: t.title, mastery: t.mastery,
        missedLabel: `${t.answered - t.correct} missed`,
      })),
    activities: [
      ...submitted.map((a) => ({
        id: a.id, icon: 'quiz', tone: 'primary' as const, at: a.submitted_at!,
        text: `${a.user_name} completed ${a.quiz_title}.`,
      })),
      ...w.submissions.map((s) => ({
        id: s.id, icon: 'assignment', tone: 'secondary' as const, at: s.submitted_at,
        text: `${s.user_name} submitted ${w.assignments.find((a) => a.id === s.assignment_id)?.title ?? 'an assignment'}.`,
      })),
      ...w.documents.map((d) => ({
        id: d.id, icon: 'upload_file', tone: 'success' as const, at: d.created_at,
        text: `${d.uploaded_by_name ?? 'Someone'} uploaded ${d.filename}.`,
      })),
    ]
      .sort((a, b) => Date.parse(b.at) - Date.parse(a.at))
      .slice(0, 10)
      .map(({ at, ...item }) => ({ ...item, orgId: ORG.id, timeAgo: timeAgo(at) })),
    notifications: buildNotifications(user, w),
  };
}

/** The backend has no notification list, so these come from the work that is waiting right now. */
function buildNotifications(user: ApiUser, w: Workspace): NotificationItem[] {
  const title = (id: string) => w.assignments.find((a) => a.id === id)?.title ?? 'Assignment';
  if (user.role === 'learner') {
    const done = new Set(w.attempts.filter((a) => a.status === 'submitted').map((a) => a.quiz_id));
    return [
      ...w.submissions
        .filter((s) => s.status === 'graded')
        .map((s): NotificationItem => ({
          id: `graded-${s.id}`, kind: 'publish', tone: 'success', title: 'Assignment graded',
          description: `${title(s.assignment_id)}: ${s.final_marks} marks.`, time: '', read: false,
          actionLabel: 'See feedback',
          targetPath: `/courses/${w.assignments.find((a) => a.id === s.assignment_id)?.course_id}/assignments`,
        })),
      ...w.quizzes
        .filter((q) => !done.has(q.id) && (!q.due_at || Date.parse(q.due_at) > Date.now()))
        .map((q): NotificationItem => ({
          id: `quiz-${q.id}`, kind: 'deadline', tone: 'primary', title: 'Quiz to take', description: q.title,
          time: q.due_at ? `Due ${formatDateTime(q.due_at)}` : '', read: false, actionLabel: 'Open quizzes',
          targetPath: '/quizzes',
        })),
      ...w.assignments
        .filter((a) => !w.submissions.some((s) => s.assignment_id === a.id) && (!a.due_at || Date.parse(a.due_at) > Date.now()))
        .map((a): NotificationItem => ({
          id: `assignment-${a.id}`, kind: 'deadline', tone: 'primary', title: 'Assignment to hand in', description: a.title,
          time: a.due_at ? `Due ${formatDateTime(a.due_at)}` : '', read: false, actionLabel: 'Open assignment',
          targetPath: `/courses/${a.course_id}/assignments`,
        })),
    ];
  }
  return [
    ...w.submissions
      .filter((s) => s.status !== 'graded')
      .map((s): NotificationItem => ({
        id: `grade-${s.id}`, kind: 'submission', tone: 'warning', title: 'Submission to grade',
        description: `${s.user_name}: ${title(s.assignment_id)}`, time: timeAgo(s.submitted_at), read: false,
        actionLabel: 'Grade now', targetPath: `/assignments/${s.assignment_id}/submissions`,
      })),
    ...w.documents
      .filter((d) => d.status === 'failed')
      .map((d): NotificationItem => ({
        id: `document-${d.id}`, kind: 'error', tone: 'error', title: 'A document could not be read',
        description: d.filename, time: timeAgo(d.created_at), read: false, actionLabel: 'Open materials',
        targetPath: `/courses/${d.course_id}/material`,
      })),
  ];
}

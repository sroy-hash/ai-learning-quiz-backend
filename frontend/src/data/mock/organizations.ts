import type { Course, Organisation, Quiz, QuizAttempt } from '@/types';

export const SEED_PLATFORM_ORGANISATIONS: Organisation[] = [
  {
    id: 'nisum',
    name: 'Nisum Consulting Pvt Ltd',
    workspace: 'nisum.meridianlearn.edu',
    initials: 'NC',
    createdAt: 'Jan 12, 2025',
  },
  {
    id: 'meridian',
    name: 'Meridian AI Academy',
    workspace: 'academy.meridianlearn.edu',
    initials: 'MA',
    createdAt: 'Mar 04, 2025',
  },
  {
    id: 'nova',
    name: 'Nova Learning Labs',
    workspace: 'nova.meridianlearn.edu',
    initials: 'NL',
    createdAt: 'Dec 10, 2026',
  },
];

export const SEED_MERIDIAN_ACADEMY_COURSES: Course[] = [
  {
    id: 'ma-c1',
    code: 'MAA-201',
    orgId: 'meridian',
    title: 'Applied Agentic Systems',
    shortTitle: 'Agentic Systems',
    description:
      'Tool-use planning loops, memory architectures, human-in-the-loop checkpoints, and reliability testing for autonomous agents.',
    creator: 'Rohan Mehta',
    instructor: 'Rohan Mehta · Academy Lead',
    icon: 'hub',
    iconKey: 'sparkles',
    accent: 'primary',
    status: 'Active',
    enrolledCount: 14,
    enrolledMemberIds: ['u-learner-2', 'u-learner-4'],
    pendingGrading: 1,
    avgScore: 89,
    progress: 40,
    lastModuleLabel: 'Module 1 · Planning Loops',
    lastLesson: 'Structured tool-calling graphs',
    modules: [
      {
        id: 'ma-c1-m1',
        title: 'Module 1: Planning & Tool Execution',
        lessons: [
          { id: 'ma-c1-l1', title: 'Bounded ReAct loops & stop conditions', duration: '18 min', completed: true },
          { id: 'ma-c1-l2', title: 'Structured tool-calling graphs', duration: '21 min', completed: false },
        ],
      },
    ],
  },
  {
    id: 'ma-c2',
    code: 'MAA-202',
    orgId: 'meridian',
    title: 'Enterprise RAG Operations',
    shortTitle: 'RAG Ops',
    description:
      'Index refresh pipelines, ACL-aware vector filtering, evaluation CI gates, and latency budgets at production scale.',
    creator: 'Asha Kulkarni',
    instructor: 'Asha Kulkarni · Guest Trainer',
    icon: 'layers',
    iconKey: 'database',
    accent: 'secondary',
    status: 'Active',
    enrolledCount: 9,
    enrolledMemberIds: ['u-learner-2'],
    pendingGrading: 0,
    avgScore: 84,
    progress: 25,
    lastModuleLabel: 'Module 1 · Access Control',
    lastLesson: 'Document ACL filtering before retrieval',
    modules: [
      {
        id: 'ma-c2-m1',
        title: 'Module 1: Secure Indexing',
        lessons: [
          { id: 'ma-c2-l1', title: 'Document ACL filtering before retrieval', duration: '16 min', completed: false },
        ],
      },
    ],
  },
];

export const SEED_MERIDIAN_ACADEMY_QUIZZES: Quiz[] = [
  {
    id: 'ma-q1',
    courseId: 'ma-c1',
    title: 'Agentic Safety & Stop Conditions Check',
    description: 'Validate understanding of step budgets, idempotency, and graceful fallback strategies.',
    topic: 'Planning Loops',
    difficulty: 'Medium',
    timeLimitMin: 15,
    dueDate: 'Dec 26, 2026',
    dueIso: '2026-12-26',
    status: 'Published',
    sourceDocs: ['agentic_safety_handbook.pdf'],
    questions: [
      {
        id: 'ma-q1-1',
        type: 'mcq',
        topic: 'Planning Loops',
        prompt: 'What prevents an autonomous agent from making unbounded tool calls when an API returns repeated 500 errors?',
        options: [
          'Setting an explicit max-steps budget and retry backoff limit',
          'Removing error messages from the prompt',
          'Increasing sampling temperature',
          'Running tool calls synchronously without timeouts',
        ],
        correctIndex: 0,
        explanation: 'Explicit step budgets and bounded retries guarantee termination and predictable cost.',
        sourceCitation: 'agentic_safety_handbook.pdf · p. 6',
      },
    ],
  },
];

export const SEED_MERIDIAN_ACADEMY_ATTEMPTS: QuizAttempt[] = [
  {
    id: 'ma-att-1',
    quizId: 'ma-q1',
    quizTitle: 'Agentic Safety & Stop Conditions Check',
    courseId: 'ma-c1',
    courseTitle: 'Applied Agentic Systems',
    userId: 'u-learner-2',
    userName: 'Vikram Rao',
    scorePercent: 90,
    rawScore: 18,
    maxScore: 20,
    correctCount: 1,
    totalCount: 1,
    incorrectCount: 0,
    unansweredCount: 0,
    duration: '6m 20s',
    completedAt: 'Dec 17, 2026',
    status: 'Passed',
    answers: [],
  },
];

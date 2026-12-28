import type {
  ActivityItem,
  EvaluationRun,
  NotificationItem,
  SourceCitation,
  StrongTopicItem,
  TutorConversation,
  WeakTopicItem,
} from '@/types';

export const SEED_NOTIFICATIONS: NotificationItem[] = [
  {
    id: 'n-1',
    orgId: 'nisum',
    role: 'trainer',
    kind: 'submission',
    tone: 'warning',
    title: '2 assignment submissions awaiting review',
    description: 'RAG Chunking Benchmark (CRS-103) has new submissions ready to grade.',
    time: '18 mins ago',
    read: false,
    actionLabel: 'Grade Submissions',
    targetPath: '/assignments/a2/submissions',
  },
  {
    id: 'n-2',
    orgId: 'nisum',
    role: 'trainer',
    kind: 'error',
    tone: 'error',
    title: 'Document processing failed',
    description: 'pydantic_v2_recording.vtt timed out during chunking.',
    time: '42 mins ago',
    read: false,
    actionLabel: 'Retry Upload',
    targetPath: '/courses/c1/material',
  },
  {
    id: 'n-3',
    orgId: 'nisum',
    role: 'trainer',
    kind: 'quiz_ai',
    tone: 'secondary',
    title: 'AI-generated quiz draft ready for review',
    description: 'Week 4 Tool Calling Check awaits your review before publishing.',
    time: '1 hr ago',
    read: false,
    actionLabel: 'Review Quiz',
    targetPath: '/quizzes/q-draft-4/edit',
  },
  {
    id: 'n-4',
    orgId: 'nisum',
    role: 'learner',
    kind: 'deadline',
    tone: 'warning',
    title: 'Assignment due in 5 days',
    description: 'Async HTTP Rate-Limited Fetcher · GenAI Engineering Foundations.',
    time: '2 hrs ago',
    read: false,
    actionLabel: 'Open Assignment',
    targetPath: '/courses/c1/assignments',
  },
  {
    id: 'n-5',
    orgId: 'nisum',
    role: 'learner',
    kind: 'quiz_done',
    tone: 'success',
    title: 'Quiz graded: 80%',
    description: 'Week 3 Quiz — AsyncIO & Concurrency · View detailed breakdown.',
    time: 'Yesterday',
    read: false,
    actionLabel: 'View Result',
    targetPath: '/attempts/attempt-week3',
  },
];

export const SEED_ACTIVITIES: ActivityItem[] = [
  { id: 'act-1', orgId: 'nisum', icon: 'assignment_turned_in', tone: 'success', text: 'Asha Kulkarni submitted RAG Chunking Benchmark.', timeAgo: '18m ago', role: 'all' },
  { id: 'act-2', orgId: 'nisum', icon: 'quiz', tone: 'secondary', text: 'Meera Nair scored 100% on Week 3 Quiz — AsyncIO & Concurrency.', timeAgo: '1h ago', role: 'all' },
  { id: 'act-3', orgId: 'nisum', icon: 'upload_file', tone: 'primary', text: 'Rohan Mehta uploaded tool_calling_patterns.md to CRS-101.', timeAgo: '3h ago', role: 'all' },
  { id: 'act-4', orgId: 'nisum', icon: 'person_add', tone: 'primary', text: 'Sana Tiwari invited arjun.kapoor@nisum.com as Trainer.', timeAgo: '5h ago', role: 'admin' },
  { id: 'act-5', orgId: 'nisum', icon: 'verified', tone: 'success', text: 'AI Quality Evaluation Run #4 completed with 94.2% faithfulness.', timeAgo: 'Yesterday', role: 'trainer' },
  { id: 'act-ma-1', orgId: 'meridian', icon: 'quiz', tone: 'success', text: 'Vikram Rao scored 90% on Agentic Safety & Stop Conditions Check.', timeAgo: '2h ago', role: 'all' },
];

export const SEED_EVALUATION_RUNS: EvaluationRun[] = [
  { id: 'ev-1', courseId: 'c1', runNumber: 1, timestamp: 'Nov 24, 2026', promptsCount: 40, faithfulness: 86.4, distractorQuality: 78.2, hallucinationRate: 6.1, meanLatency: 1.92, p95Latency: 3.15, compositeScore: 81.5 },
  { id: 'ev-2', courseId: 'c1', runNumber: 2, timestamp: 'Dec 02, 2026', promptsCount: 45, faithfulness: 89.8, distractorQuality: 82.6, hallucinationRate: 4.3, meanLatency: 1.71, p95Latency: 2.84, compositeScore: 85.4 },
  { id: 'ev-3', courseId: 'c1', runNumber: 3, timestamp: 'Dec 09, 2026', promptsCount: 50, faithfulness: 92.1, distractorQuality: 86.0, hallucinationRate: 2.8, meanLatency: 1.54, p95Latency: 2.41, compositeScore: 89.1 },
  { id: 'ev-4', courseId: 'c1', runNumber: 4, timestamp: 'Dec 15, 2026', promptsCount: 50, faithfulness: 94.2, distractorQuality: 88.7, hallucinationRate: 1.9, meanLatency: 1.41, p95Latency: 2.18, compositeScore: 91.6 },
];

export const SEED_WEAK_TOPICS: WeakTopicItem[] = [
  {
    id: 'wt-1',
    courseId: 'c1',
    name: 'Blocking I/O & Semaphores',
    mastery: 58,
    missedCount: 3,
    severity: 'error',
    description: 'Review the difference between asyncio.Lock, asyncio.Semaphore, and offloading blocking disk reads with to_thread().',
    quizTopicFilter: 'Blocking I/O & Semaphores',
  },
  {
    id: 'wt-2',
    courseId: 'c3',
    name: 'Hybrid Retrieval & Reranking',
    mastery: 66,
    missedCount: 2,
    severity: 'warning',
    description: 'Practice combining BM25 lexical scores with dense vector rankings via Reciprocal Rank Fusion.',
    quizTopicFilter: 'Hybrid Retrieval & Reranking',
  },
  {
    id: 'wt-3',
    courseId: 'c2',
    name: 'TaskGroups & ExceptionGroup',
    mastery: 71,
    missedCount: 1,
    severity: 'warning',
    description: 'Solid intuition overall — revisit except* filtering syntax for partial cancellation errors.',
    quizTopicFilter: 'TaskGroups & Exception Handling',
  },
];

export const SEED_STRONG_TOPICS: StrongTopicItem[] = [
  { id: 'st-1', courseId: 'c2', name: 'Structured Outputs & Pydantic v2', mastery: 96, missedLabel: '0 missed' },
  { id: 'st-2', courseId: 'c1', name: 'Event Loop & Coroutines', mastery: 91, missedLabel: '1 missed' },
  { id: 'st-3', courseId: 'c1', name: 'Prompt Evaluation & Guardrails', mastery: 89, missedLabel: '1 missed' },
];

export const SEED_CITATIONS: SourceCitation[] = [
  {
    id: 'cit-1',
    badge: 'DOC-1 · p. 18',
    title: 'Week_03_AsyncIO_Concurrency.pdf',
    meta: 'Chunk 42 · Relevance 0.94',
    excerpt: 'asyncio.TaskGroup enforces structured concurrency: when any child task raises an unhandled error, all siblings are cancelled cleanly and errors surface in an ExceptionGroup.',
    courseId: 'c1',
  },
  {
    id: 'cit-2',
    badge: 'DOC-2 · p. 9',
    title: 'RAG_Evaluation_Playbook.pdf',
    meta: 'Chunk 19 · Relevance 0.91',
    excerpt: 'Faithfulness measures whether every factual claim in the model answer can be verified directly against the retrieved source chunks.',
    courseId: 'c1',
  },
  {
    id: 'cit-3',
    badge: 'DOC-6 · p. 11',
    title: 'hybrid_retrieval_guide.pdf',
    meta: 'Chunk 28 · Relevance 0.89',
    excerpt: 'Reciprocal Rank Fusion combines BM25 exact-term rankings with dense cosine-similarity scores to improve recall@5 on technical manuals.',
    courseId: 'c3',
  },
];

export const SEED_TUTOR_CONVERSATIONS: TutorConversation[] = [
  {
    id: 'conv-1',
    courseId: 'c1',
    title: 'TaskGroup vs asyncio.gather()',
    metaDate: 'Today · 11:20 AM',
    citationCount: 2,
    messages: [
      {
        id: 'msg-1',
        role: 'user',
        content: 'When should I pick asyncio.TaskGroup over asyncio.gather() in Python 3.11+?',
        timestamp: '11:20 AM',
      },
      {
        id: 'msg-2',
        role: 'assistant',
        content: [
          'Use **`asyncio.TaskGroup`** by default when tasks share a lifecycle and a failure in one should cancel siblings cleanly.',
          '',
          '- **`TaskGroup`:** Structured concurrency — errors cancel siblings and raise an `ExceptionGroup` handled via `except*`.',
          '- **`gather(return_exceptions=True)`:** Ideal when tasks are independent and you want to collect every result *plus* any exceptions.',
          '',
          '```python\nasync with asyncio.TaskGroup() as tg:\n    a = tg.create_task(fetch_user())\n    b = tg.create_task(fetch_perms())\n```',
        ].join('\n'),
        timestamp: '11:20 AM',
        citations: ['Week_03_AsyncIO_Concurrency.pdf · p. 18', 'python_asyncio_deep_dive.pdf · p. 11'],
        feedback: null,
      },
    ],
  },
  {
    id: 'conv-2',
    courseId: 'c3',
    title: 'BM25 + Dense Hybrid Fusion',
    metaDate: 'Yesterday · 4:05 PM',
    citationCount: 1,
    messages: [
      {
        id: 'msg-3',
        role: 'user',
        content: 'Why did my RAG recall@5 drop on exact error codes?',
        timestamp: '4:05 PM',
      },
      {
        id: 'msg-4',
        role: 'assistant',
        content:
          'Dense embeddings compress semantics smoothly, which can blur rare tokens like `ERR_RATE_LIMIT_429`. Adding **BM25 lexical search** and fusing rankings with **Reciprocal Rank Fusion (RRF)** preserves exact identifier matches.',
        timestamp: '4:05 PM',
        citations: ['hybrid_retrieval_guide.pdf · p. 11'],
        feedback: 'up',
      },
    ],
  },
];

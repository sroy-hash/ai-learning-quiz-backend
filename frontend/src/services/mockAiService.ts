import type { MaterialItem, QuizQuestion } from '@/types';

function delay(ms: number) {
  return new Promise((resolve) => window.setTimeout(resolve, ms));
}

export interface GenerateQuizParams {
  courseTitle: string;
  topic: string;
  difficulty: 'Easy' | 'Medium' | 'Hard';
  count: number;
  materials: MaterialItem[];
  questionType?: 'mcq' | 'mixed';
}

export async function mockGenerateQuizQuestions(
  params: GenerateQuizParams
): Promise<QuizQuestion[]> {
  await delay(650);
  const sourceTitle = params.materials[0]?.title ?? 'course_reference.pdf';
  const base: Array<{
    prompt: string;
    options: string[];
    correctIndex: number;
    explanation: string;
    passage: string;
  }> = [
    {
      prompt: `In ${params.topic}, which strategy best balances latency and accuracy under concurrent load?`,
      options: [
        'Use bounded concurrency with asyncio.Semaphore and explicit timeouts',
        'Spawn unbounded background tasks for every incoming request',
        'Switch to synchronous blocking calls on the main event loop',
        'Disable retries and swallow timeout exceptions silently',
      ],
      correctIndex: 0,
      explanation:
        'Bounded concurrency prevents overwhelming downstream services and keeps p95 latency predictable while preserving responsiveness.',
      passage: `Bounded semaphores cap simultaneous I/O requests and prevent event-loop starvation in ${params.courseTitle}.`,
    },
    {
      prompt: `Why should hybrid retrieval combine BM25 sparse search with dense vector embeddings?`,
      options: [
        'Dense vectors only work on numeric columns',
        'BM25 captures exact terms and identifiers while embeddings capture semantic similarity',
        'Hybrid retrieval removes the need for document chunking',
        'It eliminates the need to store source metadata',
      ],
      correctIndex: 1,
      explanation:
        'Sparse lexical matching excels on error codes, IDs, and acronyms, while dense vectors retrieve paraphrased conceptual matches.',
      passage: 'Reciprocal Rank Fusion merges lexical and semantic rankings to improve recall@5.',
    },
    {
      prompt: `What happens when asyncio.gather(..., return_exceptions=True) encounters a failing coroutine?`,
      options: [
        'It cancels all sibling tasks immediately',
        'It terminates the event loop',
        'It captures the exception instance inside the returned results list',
        'It retries the failing coroutine three times automatically',
      ],
      correctIndex: 2,
      explanation:
        'With return_exceptions=True, exceptions are treated as values in the output list so sibling tasks finish normally.',
      passage: 'Setting return_exceptions=True allows partial success collection without aborting healthy tasks.',
    },
    {
      prompt: `Which metric directly measures whether an AI answer stays grounded in retrieved passages?`,
      options: ['Faithfulness', 'Token throughput', 'Cold-start latency', 'Vocabulary entropy'],
      correctIndex: 0,
      explanation:
        'Faithfulness evaluates whether claims in the generated response are supported by the cited source chunks.',
      passage: 'Evaluation harnesses track faithfulness alongside hallucination rate and distractor quality.',
    },
    {
      prompt: `When using asyncio.TaskGroup (Python 3.11+) and one task raises ValueError, what is the default behaviour?`,
      options: [
        'Sibling tasks keep running until completion',
        'Remaining tasks are cancelled and failures are raised as an ExceptionGroup',
        'The error is logged and replaced with None',
        'The TaskGroup silently restarts the failed task',
      ],
      correctIndex: 1,
      explanation:
        'Structured concurrency cancels sibling tasks on unhandled errors and aggregates them in an ExceptionGroup handled with except*.',
      passage: 'TaskGroup enforces structured lifetimes so orphaned background coroutines cannot leak.',
    },
  ];

  const count = Math.max(1, Math.min(params.count, 10));
  return Array.from({ length: count }, (_, idx) => {
    const template = base[idx % base.length];
    return {
      id: `gen-q-${Date.now()}-${idx + 1}`,
      type: params.questionType === 'mixed' && idx % 4 === 3 ? 'fib' : 'mcq',
      topic: params.topic,
      prompt:
        idx >= base.length
          ? `[${params.difficulty}] ${template.prompt} (Variant ${idx + 1})`
          : template.prompt,
      options: template.options,
      correctIndex: template.correctIndex,
      acceptedAnswers:
        params.questionType === 'mixed' && idx % 4 === 3
          ? [template.options[template.correctIndex]]
          : undefined,
      explanation: template.explanation,
      sourceCitation: `${sourceTitle} · Chunk ${idx + 2}`,
      sourcePassage: template.passage,
    };
  });
}

export async function mockRegenerateQuestion(
  topic: string,
  difficulty: 'Easy' | 'Medium' | 'Hard',
  sourceDoc = 'course_reference.pdf'
): Promise<QuizQuestion> {
  await delay(450);
  return {
    id: `regen-${Date.now()}`,
    type: 'mcq',
    topic,
    prompt: `[${difficulty}] Which approach ensures reliable, testable outputs when working with ${topic}?`,
    options: [
      'Validate inputs and outputs against strict schemas with deterministic fixtures',
      'Rely exclusively on ad-hoc console logs during production traffic',
      'Hardcode expected responses inside client-side components',
      'Skip boundary checks for optional fields',
    ],
    correctIndex: 0,
    explanation:
      'Schema validation plus deterministic golden fixtures catch regressions early and keep behaviour predictable.',
    sourceCitation: `${sourceDoc} · Section 3.${Math.floor(Math.random() * 5) + 1}`,
    sourcePassage: `Recommended production patterns for ${topic} emphasize schema validation and automated evaluation suites.`,
  };
}

export async function mockGenerateAssignmentDraft(
  courseTitle: string,
  topic: string
): Promise<{
  title: string;
  description: string;
  instructions: string;
  requirements: string;
  rubric: Array<{ criterion: string; points: number }>;
}> {
  await delay(550);
  return {
    title: `${topic} — Practical Benchmark Lab`,
    description: `Design, implement, and evaluate a production-ready ${topic} solution for ${courseTitle} with documented trade-offs.`,
    instructions: `1. Review the indexed course material for ${topic}.\n2. Implement the core module with typed interfaces and error handling.\n3. Add a repeatable benchmark script reporting latency, reliability, and edge-case results.\n4. Submit your repository link or zip archive with a concise README.`,
    requirements:
      'Python 3.11+ or TypeScript, clear error boundaries, automated tests covering at least 3 edge cases, and written observations.',
    rubric: [
      { criterion: 'Correctness & edge-case handling', points: 40 },
      { criterion: 'Architecture & readability', points: 30 },
      { criterion: 'Benchmark quality & written analysis', points: 30 },
    ],
  };
}

export async function mockAskTutor(params: {
  question: string;
  courseTitle: string;
  materials: MaterialItem[];
  onChunk?: (partial: string) => void;
}): Promise<{ content: string; citations: string[] }> {
  const q = params.question.toLowerCase();
  const source = params.materials[0]?.title ?? 'Week_03_AsyncIO_Concurrency.pdf';
  const secondSource = params.materials[1]?.title ?? 'RAG_Evaluation_Playbook.pdf';

  let answer: string;
  let citations: string[];

  if (q.includes('taskgroup') || q.includes('gather') || q.includes('asyncio') || q.includes('semaphore')) {
    answer = [
      `Great question about **${params.courseTitle}**!`,
      '',
      'Here is the practical difference to keep in mind:',
      '',
      '- **`asyncio.gather(*tasks, return_exceptions=True)`** collects results in order and lets you inspect failures alongside successful values without cancelling sibling tasks.',
      '- **`asyncio.TaskGroup()`** (Python 3.11+) enforces *structured concurrency*: if one task fails, all remaining sibling tasks are cancelled cleanly and errors are bundled into an `ExceptionGroup` handled via `except*`.',
      '- Pair either pattern with **`asyncio.Semaphore(limit)`** to cap concurrent outbound requests and prevent rate-limit errors.',
      '',
      '```python\nasync def fetch_all(urls: list[str], limit: int = 5):\n    sem = asyncio.Semaphore(limit)\n    async def bound_fetch(url: str):\n        async with sem:\n            return await fetch_one(url)\n    async with asyncio.TaskGroup() as tg:\n        tasks = [tg.create_task(bound_fetch(u)) for u in urls]\n    return [t.result() for t in tasks]\n```',
      '',
      'Try asking me to compare this with thread pools or write a quick 2-question check.',
    ].join('\n');
    citations = [`${source} · p. 14`, `${secondSource} · p. 4`];
  } else if (q.includes('rag') || q.includes('chunk') || q.includes('hybrid') || q.includes('bm25') || q.includes('retrieval')) {
    answer = [
      `In **${params.courseTitle}**, grounded retrieval depends on three clean stages:`,
      '',
      '1. **Structure-aware chunking:** Split technical docs along headings/sections (300–512 tokens with 10–15% overlap) rather than cutting mid-code-block.',
      '2. **Hybrid retrieval:** Combine **BM25** lexical search (great for IDs, function names, and acronyms) with **dense vector similarity** using Reciprocal Rank Fusion (RRF).',
      '3. **Citation verification:** Measure **recall@5**, **MRR**, and **faithfulness** against a golden dataset before deploying changes.',
      '',
      'Would you like a checklist for benchmarking chunk sizes on your assignment?',
    ].join('\n');
    citations = [`${secondSource} · p. 9`, `${source} · p. 22`];
  } else if (q.includes('quiz') || q.includes('wrong') || q.includes('explain')) {
    answer = [
      'Let’s break down the core concept step by step:',
      '',
      '1. Identify what invariant the question is testing (e.g., cancellation safety, schema validation, or retrieval recall).',
      '2. Rule out options that violate resource bounds (unbounded concurrency, silent error swallowing, or missing grounding).',
      '3. Verify the exact behaviour against your indexed course notes before moving to the next question.',
      '',
      'Share the specific option you chose and I will contrast it directly with the expected answer.',
    ].join('\n');
    citations = [`${source} · p. 7`];
  } else {
    answer = [
      `Based on your **${params.courseTitle}** materials, here is a grounded summary for **"${params.question.trim()}"**:`,
      '',
      '- Focus on **predictable boundaries** — validate inputs early with typed schemas and handle partial failures explicitly.',
      '- Instrument **latency (p50/p95)** and **accuracy metrics** so every change can be measured against a repeatable baseline.',
      '- Keep outputs traceable back to source chunks or deterministic tests so learners and reviewers can verify claims quickly.',
      '',
      'Want a short code snippet or a practice question on this topic?',
    ].join('\n');
    citations = [`${source} · Chunk 3`, `${secondSource} · Chunk 1`];
  }

  if (params.onChunk) {
    const words = answer.split(' ');
    let acc = '';
    for (let i = 0; i < words.length; i += 3) {
      acc += (i === 0 ? '' : ' ') + words.slice(i, i + 3).join(' ');
      params.onChunk(acc);
      await delay(28);
    }
  } else {
    await delay(420);
  }

  return { content: answer, citations };
}

import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowDown, ArrowUp, CheckCircle2, Copy, Download, Plus, RefreshCw, Save, Trash2 } from 'lucide-react';
import { JobProgress } from '@/components/common/JobProgress';
import { Alert, Loading, LoadError } from '@/components/common/States';
import { useAppData } from '@/context/AppDataContext';
import { useLive } from '@/context/LiveContext';
import { useToast } from '@/context/ToastContext';
import { useJob } from '@/hooks/useJob';
import { useLoad } from '@/hooks/useLoad';
import { api, errorText } from '@/services/apiClient';
import { fromLocalInput, toLocalInput } from '@/services/format';
import { Passages, type Passage } from './Passages';
import { CARD, GOOD, INPUT, LABEL, PAGE, PRIMARY, SECONDARY, SUBTLE, WAIT } from './ui';

interface ApiQuestion {
  id: string;
  topic_id: string | null;
  type: 'mcq' | 'fill_blank';
  text: string;
  options: string[] | null;
  correct_index: number | null;
  accepted_answers: string[] | null;
  explanation: string | null;
  points: number;
  sources: Passage[];
}

interface ApiQuiz {
  id: string;
  course_id: string;
  title: string;
  description: string | null;
  difficulty: string;
  status: 'draft' | 'published' | 'archived';
  time_limit_minutes: number | null;
  due_at: string | null;
  /** Learners have answered it: only the wording may still change. */
  locked: boolean;
  questions: ApiQuestion[];
}

interface Draft {
  key: string;
  id: string | null;
  topicId: string;
  type: ApiQuestion['type'];
  text: string;
  options: string[];
  correct: number;
  accepted: string;
  explanation: string;
  points: string;
  sources: Passage[];
  changed: boolean;
}

interface Meta {
  title: string;
  description: string;
  difficulty: string;
  limit: string;
  due: string;
  changed: boolean;
}

const toDraft = (q: ApiQuestion): Draft => ({
  key: q.id, id: q.id, topicId: q.topic_id ?? '', type: q.type, text: q.text, options: q.options ?? ['', '', '', ''],
  correct: q.correct_index ?? 0, accepted: (q.accepted_answers ?? []).join('\n'), explanation: q.explanation ?? '',
  points: String(q.points), sources: q.sources ?? [], changed: false,
});

const toBody = (d: Draft) => ({
  type: d.type,
  text: d.text,
  topic_id: d.topicId || null,
  explanation: d.explanation.trim() || null,
  points: Number(d.points),
  ...(d.type === 'mcq'
    ? { options: d.options, correct_index: d.correct }
    : { accepted_answers: d.accepted.split('\n').map((a) => a.trim()).filter(Boolean) }),
});

export function LiveQuizEdit() {
  const { id = '' } = useParams();
  const navigate = useNavigate();
  const { orgTopics } = useAppData();
  const { reload: reloadLists } = useLive();
  const { showToast } = useToast();
  const { data: quiz, error: loadError, reload, setData } = useLoad(id, () => api.get<ApiQuiz>(`/quizzes/${id}`));

  const [meta, setMeta] = useState<Meta | null>(null);
  const [questions, setQuestions] = useState<Draft[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [hintFor, setHintFor] = useState<string | null>(null);
  const [hint, setHint] = useState('');
  const [rewriting, setRewriting] = useState<string | null>(null);

  useEffect(() => {
    if (!quiz) return;
    setMeta({
      title: quiz.title, description: quiz.description ?? '', difficulty: quiz.difficulty,
      limit: quiz.time_limit_minutes ? String(quiz.time_limit_minutes) : '', due: toLocalInput(quiz.due_at), changed: false,
    });
    setQuestions(quiz.questions.map(toDraft));
  }, [quiz]);

  const unsaved = Boolean(meta?.changed) || questions.some((q) => q.changed);
  useEffect(() => {
    if (!unsaved) return;
    const warn = (e: BeforeUnloadEvent) => e.preventDefault();
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [unsaved]);

  const job = useJob(`regenerate_${id}`, async (result) => {
    // Only this question is replaced, so work on the others in the meantime is kept.
    const fresh = (await api.get<ApiQuiz>(`/quizzes/${id}`)).questions.find((q) => q.id === result.question_id);
    if (fresh) setQuestions((all) => all.map((q) => (q.id === fresh.id ? toDraft(fresh) : q)));
    showToast('The question was rewritten. Please check it.', 'success');
  });

  if (loadError && !quiz) return <LoadError message={loadError} onRetry={() => void reload()} />;
  if (!quiz || !meta) return <Loading />;

  const editable = quiz.status === 'draft' && !busy;
  const structure = editable && !quiz.locked;
  const topics = orgTopics.filter((t) => t.courseId === quiz.course_id);
  const change = (key: string, patch: Partial<Draft>) =>
    setQuestions((all) => all.map((q) => (q.key === key ? { ...q, ...patch, changed: true } : q)));
  const changeMeta = (patch: Partial<Meta>) => setMeta({ ...meta, ...patch, changed: true });

  /** Save what changed. Each question is marked saved as soon as the server has it, so a retry never adds it twice. */
  const save = async () => {
    if (meta.changed) {
      await api.put(`/quizzes/${id}`, {
        title: meta.title, description: meta.description.trim() || null, difficulty: meta.difficulty,
        time_limit_minutes: meta.limit ? Number(meta.limit) : null, due_at: fromLocalInput(meta.due),
      });
      setMeta({ ...meta, changed: false });
    }
    for (const [i, q] of questions.entries()) {
      if (!q.changed) continue;
      try {
        const saved = q.id
          ? await api.put<ApiQuestion>(`/quizzes/${id}/questions/${q.id}`, toBody(q))
          : await api.post<ApiQuestion>(`/quizzes/${id}/questions`, toBody(q));
        setQuestions((all) => all.map((x) => (x.key === q.key ? { ...x, id: saved.id, changed: false } : x)));
      } catch (err) {
        throw new Error(`Question ${i + 1}: ${errorText(err)}`);
      }
    }
  };

  const run = async (action: () => Promise<void>) => {
    if (busy) return;
    setBusy(true);
    setError('');
    try {
      await action();
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  };

  const saveDraft = () => run(async () => {
    await save();
    setData(await api.get<ApiQuiz>(`/quizzes/${id}`));
    await reloadLists();
    showToast('Quiz saved.', 'success');
  });

  const publish = () => run(async () => {
    await save();
    await api.post(`/quizzes/${id}/publish`);
    await reloadLists();
    showToast('Quiz published to learners.', 'success');
    navigate(`/courses/${quiz.course_id}/quizzes`);
  });

  const duplicate = () => run(async () => {
    if (unsaved) await save();
    const copy = await api.post<ApiQuiz>(`/quizzes/${id}/duplicate`);
    await reloadLists();
    showToast('This is the copy. The original quiz was not changed.', 'success');
    navigate(`/quizzes/${copy.id}/edit`);
  });

  const move = (from: number, to: number) => run(async () => {
    const order = [...questions];
    order.splice(to, 0, ...order.splice(from, 1));
    await api.post(`/quizzes/${id}/questions/reorder`, { question_ids: order.map((q) => q.id) });
    setQuestions(order);
  });

  const unpublish = () => run(async () => {
    setData(await api.post<ApiQuiz>(`/quizzes/${id}/unpublish`));
    await reloadLists();
  });

  const remove = (q: Draft) => {
    if (!q.id) return setQuestions((all) => all.filter((x) => x.key !== q.key));
    if (!window.confirm('Delete this question?')) return;
    void run(async () => {
      await api.delete(`/quizzes/${id}/questions/${q.id}`);
      setQuestions((all) => all.filter((x) => x.key !== q.key));
      void reloadLists();
    });
  };

  const regenerate = (q: Draft) => {
    setHintFor(null);
    setRewriting(q.id);
    void job.start(async () => {
      const path = `/quizzes/${id}/questions/${q.id}/regenerate`;
      return (await api.post<{ id: string }>(path, { hint: hint.trim() || null })).id;
    });
  };

  const add = (type: Draft['type']) =>
    setQuestions((all) => [...all, {
      key: `new-${Date.now()}`, id: null, topicId: topics[0]?.id ?? '', type, text: '', options: ['', '', '', ''],
      correct: 0, accepted: '', explanation: '', points: '1', sources: [], changed: true,
    }]);

  const small = 'inline-flex items-center gap-1 px-2.5 py-1 rounded border font-label text-label-sm cursor-pointer disabled:opacity-50';

  return (
    <div className={`${PAGE} !max-w-5xl`}>
      <header className={`${CARD} flex flex-col gap-4`}>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <span className={quiz.status === 'published' ? GOOD : WAIT}>{quiz.status === 'published' ? 'Published' : quiz.status === 'draft' ? 'Draft' : 'Closed'}</span>
            <span className={SUBTLE}>{questions.length} questions{unsaved ? ' · unsaved changes' : ''}</span>
          </div>
          <div className="flex flex-wrap gap-2.5">
            {(['json', 'csv'] as const).map((format) => (
              <button key={format} type="button" className={SECONDARY} title={`Export as ${format.toUpperCase()}`}
                onClick={() => void run(() => api.download(`/quizzes/${id}/export?format=${format}`, `quiz-${id}.${format}`))}>
                <Download className="w-4 h-4" /> {format.toUpperCase()}
              </button>
            ))}
            <button type="button" className={SECONDARY} disabled={busy || job.running} onClick={() => void duplicate()}><Copy className="w-4 h-4" /> Duplicate</button>
            {quiz.status === 'draft' ? (
              <>
                <button type="button" className={SECONDARY} disabled={!editable || !unsaved} onClick={() => void saveDraft()}><Save className="w-4 h-4" /> Save Draft</button>
                <button type="button" className={PRIMARY} disabled={!editable || job.running || questions.length === 0} onClick={() => void publish()}><CheckCircle2 className="w-4 h-4" /> Publish to Learners</button>
              </>
            ) : (
              <button type="button" className={SECONDARY} disabled={busy} onClick={() => void unpublish()}>Unpublish to edit</button>
            )}
          </div>
        </div>
        {quiz.locked && quiz.status === 'draft' && (
          <p className={SUBTLE}>Learners have already taken this quiz, so only its wording can change. Duplicate it to change questions, answers or points.</p>
        )}
        {error && <Alert>{error}</Alert>}
        <JobProgress job={job} label="Rewriting the question…" />
        <fieldset disabled={!editable} className="grid grid-cols-1 sm:grid-cols-6 gap-3">
          <div className="sm:col-span-6 flex flex-col gap-1">
            <label className={LABEL} htmlFor="quiz-title">Quiz title</label>
            <input id="quiz-title" className={INPUT} maxLength={200} value={meta.title} onChange={(e) => changeMeta({ title: e.target.value })} />
          </div>
          <div className="sm:col-span-6 flex flex-col gap-1">
            <label className={LABEL} htmlFor="quiz-description">Description for learners</label>
            <input id="quiz-description" className={INPUT} maxLength={5000} value={meta.description} onChange={(e) => changeMeta({ description: e.target.value })} />
          </div>
          <div className="sm:col-span-2 flex flex-col gap-1">
            <label className={LABEL} htmlFor="quiz-level">Difficulty</label>
            <select id="quiz-level" className={INPUT} value={meta.difficulty} onChange={(e) => changeMeta({ difficulty: e.target.value })}>
              <option value="easy">Easy</option><option value="medium">Medium</option><option value="hard">Hard</option>
            </select>
          </div>
          <div className="sm:col-span-2 flex flex-col gap-1">
            <label className={LABEL} htmlFor="quiz-limit">Time limit in minutes (empty: none)</label>
            <input id="quiz-limit" type="number" min={1} max={600} className={INPUT} value={meta.limit} onChange={(e) => changeMeta({ limit: e.target.value })} />
          </div>
          <div className="sm:col-span-2 flex flex-col gap-1">
            <label className={LABEL} htmlFor="quiz-due">Due (empty: no due date)</label>
            <input id="quiz-due" type="datetime-local" className={INPUT} value={meta.due} onChange={(e) => changeMeta({ due: e.target.value })} />
          </div>
        </fieldset>
      </header>

      {questions.map((q, i) => {
        const mine = job.running && rewriting === q.id;
        return (
        <article key={q.key} className={`${CARD} flex flex-col gap-3.5`} aria-label={`Question ${i + 1}`}>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="px-2 py-0.5 rounded bg-primary-container text-on-primary-container font-mono text-[11px]">Q{i + 1}</span>
              <span className={SUBTLE}>{q.type === 'mcq' ? 'Multiple choice' : 'Fill in the blank'}</span>
              {q.changed && <span className={WAIT}>Not saved</span>}
            </div>
            {quiz.status === 'draft' && (
              <div className="flex gap-2">
                <button type="button" disabled={!editable || job.running || unsaved || i === 0} title={unsaved ? 'Save your changes first' : 'Move up'} aria-label={`Move question ${i + 1} up`} className={`${small} border-outline-variant text-on-surface hover:border-primary`} onClick={() => void move(i, i - 1)}>
                  <ArrowUp className="w-3.5 h-3.5" />
                </button>
                <button type="button" disabled={!editable || job.running || unsaved || i === questions.length - 1} title={unsaved ? 'Save your changes first' : 'Move down'} aria-label={`Move question ${i + 1} down`} className={`${small} border-outline-variant text-on-surface hover:border-primary`} onClick={() => void move(i, i + 1)}>
                  <ArrowDown className="w-3.5 h-3.5" />
                </button>
                <button type="button" disabled={!structure || job.running || !q.id || q.changed} title={q.changed ? 'Save your changes first' : undefined}
                  className={`${small} border-outline-variant text-on-surface hover:border-primary`}
                  onClick={() => { setHint(''); setHintFor(hintFor === q.key ? null : q.key); }}>
                  <RefreshCw className="w-3.5 h-3.5" /> Regenerate
                </button>
                <button type="button" disabled={!structure || mine} aria-label={`Delete question ${i + 1}`} className={`${small} border-error/40 text-error hover:bg-error-container`} onClick={() => remove(q)}>
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            )}
          </div>
          {hintFor === q.key && (
            <div className="flex flex-wrap gap-2 rounded bg-surface-container-low/70 p-3">
              <input aria-label="What should change?" className={`${INPUT} flex-1 min-w-[200px]`} maxLength={500} placeholder="What should change? (optional)" value={hint} onChange={(e) => setHint(e.target.value)} />
              <button type="button" className={PRIMARY} onClick={() => regenerate(q)}>Rewrite with AI</button>
            </div>
          )}
          <fieldset disabled={!editable || mine} className="flex flex-col gap-3">
            <textarea aria-label={`Question ${i + 1} text`} rows={2} maxLength={2000} className={INPUT} value={q.text}
              placeholder={q.type === 'mcq' ? 'The question' : 'A sentence with ____ where the answer goes'}
              onChange={(e) => change(q.key, { text: e.target.value })} />
            {q.type === 'mcq' ? (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                {q.options.map((option, n) => (
                  <div key={n} className={`flex items-center gap-2 rounded border px-3 py-2 ${n === q.correct ? 'border-success bg-success-container/30' : 'border-outline-variant bg-surface'}`}>
                    <input type="radio" name={`correct-${q.key}`} disabled={quiz.locked} checked={n === q.correct} aria-label={`Option ${n + 1} is correct`} onChange={() => change(q.key, { correct: n })} />
                    <input aria-label={`Question ${i + 1} option ${n + 1}`} maxLength={500} value={option}
                      className="flex-1 min-w-0 bg-transparent font-body text-body-sm text-on-surface focus:outline-none"
                      onChange={(e) => change(q.key, { options: q.options.map((o, k) => (k === n ? e.target.value : o)) })} />
                  </div>
                ))}
              </div>
            ) : (
              <div className="flex flex-col gap-1">
                <label className={LABEL} htmlFor={`accepted-${q.key}`}>Accepted answers, one per line (capital letters and extra spaces do not matter)</label>
                <textarea disabled={quiz.locked} id={`accepted-${q.key}`} rows={2} className={INPUT} value={q.accepted} onChange={(e) => change(q.key, { accepted: e.target.value })} />
              </div>
            )}
            <div className="grid grid-cols-1 sm:grid-cols-12 gap-3">
              <div className="sm:col-span-6 flex flex-col gap-1">
                <label className={LABEL} htmlFor={`why-${q.key}`}>Explanation shown after the quiz</label>
                <textarea id={`why-${q.key}`} rows={2} maxLength={4000} className={INPUT} value={q.explanation} onChange={(e) => change(q.key, { explanation: e.target.value })} />
              </div>
              <div className="sm:col-span-4 flex flex-col gap-1">
                <label className={LABEL} htmlFor={`topic-${q.key}`}>Topic</label>
                <select id={`topic-${q.key}`} className={INPUT} value={q.topicId} onChange={(e) => change(q.key, { topicId: e.target.value })}>
                  <option value="">No topic</option>
                  {topics.map((t) => <option key={t.id} value={t.id}>{t.title}</option>)}
                </select>
              </div>
              <div className="sm:col-span-2 flex flex-col gap-1">
                <label className={LABEL} htmlFor={`points-${q.key}`}>Points</label>
                <input id={`points-${q.key}`} disabled={quiz.locked} type="number" min={0.5} max={100} step={0.5} className={INPUT} value={q.points} onChange={(e) => change(q.key, { points: e.target.value })} />
              </div>
            </div>
          </fieldset>
          <Passages sources={q.sources} />
        </article>
        );
      })}

      {quiz.status === 'draft' && (
        <div className="flex flex-wrap gap-3">
          <button type="button" disabled={!structure} className={SECONDARY} onClick={() => add('mcq')}><Plus className="w-4 h-4" /> Multiple choice</button>
          <button type="button" disabled={!structure} className={SECONDARY} onClick={() => add('fill_blank')}><Plus className="w-4 h-4" /> Fill in the blank</button>
          <Link className={`${SECONDARY} ml-auto`} to={`/courses/${quiz.course_id}/quizzes`}>Back to quizzes</Link>
        </div>
      )}
    </div>
  );
}

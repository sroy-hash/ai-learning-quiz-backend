import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, Navigate, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, ArrowRight, CheckCircle2, Clock, Play } from 'lucide-react';
import { Alert, Loading, LoadError } from '@/components/common/States';
import { useAppData } from '@/context/AppDataContext';
import { useLive } from '@/context/LiveContext';
import { useToast } from '@/context/ToastContext';
import { useLoad } from '@/hooks/useLoad';
import { api, ApiError, errorText, isTemporary } from '@/services/apiClient';
import { questionCount, timeLimit } from '@/services/format';
import { CARD, HEADING, INPUT, PRIMARY, SECONDARY, SUBTLE } from './ui';

interface Question {
  id: string;
  type: 'mcq' | 'fill_blank';
  text: string;
  options: string[] | null;
  answer?: { selected_index?: number; text?: string } | null;
}

type Answer = { selected_index: number } | { text: string };

interface Attempt {
  id: string;
  status?: string;
  /** Counted by the server, so a wrong clock on this computer does not matter. Null: no limit. */
  seconds_left: number | null;
  questions: Question[];
}

/** Answers the server does not have yet also stay in the browser, so a crash or a lost connection loses nothing. */
const backupKey = (attemptId: string) => `meridian_answers_${attemptId}`;
const placeKey = (attemptId: string) => `meridian_place_${attemptId}`;

function readBackup(attempt: Attempt): Record<string, Answer> {
  try {
    const saved = JSON.parse(localStorage.getItem(backupKey(attempt.id)) ?? '{}') as Record<string, Answer>;
    return Object.fromEntries(Object.entries(saved).filter(([id]) => attempt.questions.some((q) => q.id === id)));
  } catch {
    return {};
  }
}

/** Start or continue the learner's one attempt. The server keeps the answers and does the marking. */
export function LiveTakeQuiz() {
  const { id = '' } = useParams();
  const { orgQuizzes, orgAttempts, orgCourses } = useAppData();
  const { reload } = useLive();
  const quiz = orgQuizzes.find((q) => q.id === id);
  const finished = orgAttempts.find((a) => a.quizId === id);
  const [attempt, setAttempt] = useState<Attempt | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  if (attempt && quiz) return <Running attempt={attempt} title={quiz.title} />;
  if (finished) return <Navigate to={`/attempts/${finished.id}`} replace />;
  if (!quiz) {
    return (
      <div className="max-w-xl mx-auto py-16 px-4 text-center flex flex-col gap-3">
        <h1 className={HEADING}>Quiz not found</h1>
        <Link to="/quizzes" className="font-label text-primary hover:underline">Back to Quizzes</Link>
      </div>
    );
  }
  if (quiz.openAttemptId) return <Resume id={quiz.openAttemptId} onReady={setAttempt} />;

  const start = async () => {
    setBusy(true);
    try {
      setAttempt(await api.post<Attempt>(`/quizzes/${id}/attempts`));
    } catch (err) {
      setError(errorText(err));
      if (err instanceof ApiError && err.status === 409) await reload(); // started in another tab: offer to continue
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="ml-enter max-w-2xl mx-auto px-4 sm:px-6 py-10">
      <section className={`${CARD} !p-6 flex flex-col gap-4`}>
        <div>
          <span className="font-label text-label-sm text-secondary">{orgCourses.find((c) => c.id === quiz.courseId)?.title}</span>
          <h1 className={HEADING}>{quiz.title}</h1>
          {quiz.description && <p className="font-body text-body-md text-on-surface-variant mt-1">{quiz.description}</p>}
        </div>
        <ul className="list-disc pl-5 font-body text-body-md text-on-surface flex flex-col gap-1">
          <li>{questionCount(quiz)} questions</li>
          <li>{quiz.timeLimitMin ? `${timeLimit(quiz)} from the moment you start. It is handed in when the time is up.` : 'No time limit'}</li>
          <li>Due {quiz.dueDate}</li>
          <li>You can take this quiz once. Answers are saved while you work.</li>
        </ul>
        {error && <Alert>{error}</Alert>}
        <button type="button" disabled={busy} onClick={() => void start()} className={`${PRIMARY} self-start`}>
          <Play className="w-4 h-4 fill-current" /> Start quiz
        </button>
      </section>
    </div>
  );
}

function Resume({ id, onReady }: { id: string; onReady: (a: Attempt) => void }) {
  const { data, error, reload } = useLoad(id, () => api.get<Attempt>(`/attempts/${id}`));
  useEffect(() => {
    if (data && data.status !== 'submitted') onReady(data);
  }, [data, onReady]);
  if (data?.status === 'submitted') return <Navigate to={`/attempts/${id}`} replace />;
  if (error) return <LoadError message={error} onRetry={() => void reload()} />;
  return <Loading label="Opening your quiz…" />;
}

function Running({ attempt, title }: { attempt: Attempt; title: string }) {
  const navigate = useNavigate();
  const { reload } = useLive();
  const { showToast } = useToast();
  const { questions } = attempt;
  const [backup] = useState(() => readBackup(attempt));
  const [index, setIndex] = useState(() => Math.min(Number(sessionStorage.getItem(placeKey(attempt.id))) || 0, questions.length - 1));
  const [answers, setAnswers] = useState<Record<string, Answer>>(() => ({
    ...Object.fromEntries(questions.filter((q) => q.answer).map((q) => [q.id, q.answer as Answer])),
    ...backup,
  }));
  const [saveState, setSaveState] = useState<'saved' | 'saving' | 'failed' | 'refused'>('saved');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  // ---------- Saving: only what changed, one request at a time ----------
  const pending = useRef<Record<string, Answer>>(backup);
  const sending = useRef<Record<string, Answer>>({});
  const inFlight = useRef<Promise<void> | null>(null);
  const timer = useRef(0);

  useEffect(() => sessionStorage.setItem(placeKey(attempt.id), String(index)), [attempt.id, index]);

  const keepBackup = useCallback(() => {
    const unsaved = { ...sending.current, ...pending.current };
    try {
      if (Object.keys(unsaved).length) localStorage.setItem(backupKey(attempt.id), JSON.stringify(unsaved));
      else localStorage.removeItem(backupKey(attempt.id));
    } catch {
      // The browser allows no storage here. The answers still go to the server.
    }
  }, [attempt.id]);

  const flush = useCallback(async (): Promise<void> => {
    window.clearTimeout(timer.current);
    while (inFlight.current) await inFlight.current.catch(() => undefined);
    const batch = pending.current;
    const ids = Object.keys(batch);
    if (ids.length === 0) return;
    pending.current = {};
    sending.current = batch;
    setSaveState('saving');
    const body = { answers: ids.map((question_id) => ({ question_id, ...batch[question_id] })) };
    inFlight.current = api.put<void>(`/attempts/${attempt.id}/answers`, body);
    try {
      await inFlight.current;
      setSaveState('saved');
    } catch (err) {
      const again = isTemporary(err) || (err as ApiError).status === 401;
      if (again) pending.current = { ...batch, ...pending.current }; // newer answers win
      else setError(errorText(err)); // the time is up or the quiz was handed in: sending it again cannot help
      setSaveState(again ? 'failed' : 'refused');
      throw err;
    } finally {
      sending.current = {};
      inFlight.current = null;
      keepBackup();
    }
  }, [attempt.id, keepBackup]);

  const schedule = useCallback((delay = 700) => {
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => {
      flush().catch(() => {
        // Try again on its own, unless the server refused.
        if (Object.keys(pending.current).length) timer.current = window.setTimeout(schedule, 5000);
      });
    }, delay);
  }, [flush]);

  const answer = (questionId: string, value: Answer) => {
    setAnswers((all) => ({ ...all, [questionId]: value }));
    pending.current = { ...pending.current, [questionId]: value };
    keepBackup();
    setSaveState('saving');
    schedule('text' in value ? 700 : 0); // wait for the end of the typing
  };

  // Answers from before a crash or a lost connection.
  useEffect(() => {
    if (Object.keys(pending.current).length) schedule(0);
  }, [schedule]);

  useEffect(() => {
    const leaving = (e: BeforeUnloadEvent) => {
      if (Object.keys(pending.current).length === 0 && !inFlight.current) return;
      e.preventDefault();
      void flush().catch(() => undefined); // saved while the browser asks
    };
    window.addEventListener('beforeunload', leaving);
    return () => {
      window.removeEventListener('beforeunload', leaving);
      void flush().catch(() => undefined);
      window.clearTimeout(timer.current);
    };
  }, [flush]);

  const submit = useCallback(async () => {
    setSubmitting(true);
    setError('');
    try {
      await flush().catch((err) => {
        if (isTemporary(err) || err.status === 401) throw err; // refused answers must not keep the quiz open
      });
      await api.post(`/attempts/${attempt.id}/submit`);
    } catch (err) {
      // 409: it was handed in already, for example from another tab.
      if (!(err instanceof ApiError && err.status === 409)) {
        setError(`${errorText(err)} Your quiz is not handed in yet.`);
        setSubmitting(false);
        return;
      }
    }
    pending.current = {};
    keepBackup();
    sessionStorage.removeItem(placeKey(attempt.id));
    await reload();
    showToast('Quiz handed in.', 'success');
    navigate(`/attempts/${attempt.id}`, { replace: true });
  }, [attempt.id, flush, keepBackup, navigate, reload, showToast]);

  // ---------- Countdown ----------
  const [end] = useState(() => (attempt.seconds_left == null ? Infinity : Date.now() + attempt.seconds_left * 1000));
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    if (end === Infinity) return;
    const tick = window.setInterval(() => setNow(Date.now()), 500);
    return () => window.clearInterval(tick);
  }, [end]);
  const left = Math.max(0, Math.ceil((end - now) / 1000));
  const timeUp = left === 0;
  const autoSent = useRef(false);
  useEffect(() => {
    if (!timeUp || autoSent.current) return;
    autoSent.current = true;
    void submit();
  }, [submit, timeUp]);
  // The time is up but the server could not be reached: keep trying.
  useEffect(() => {
    if (!timeUp || !error || submitting) return;
    const again = window.setTimeout(() => void submit(), 3000);
    return () => window.clearTimeout(again);
  }, [error, submit, submitting, timeUp]);

  const question = questions[index];
  const isAnswered = (q: Question) => {
    const a = answers[q.id];
    return a !== undefined && ('selected_index' in a || a.text.trim() !== '');
  };
  const answered = questions.filter(isAnswered).length;
  const current = answers[question.id];
  const locked = submitting || timeUp;

  const confirmSubmit = () => {
    const open = questions.length - answered;
    if (open > 0 && !window.confirm(`${open} question(s) have no answer. Hand in anyway?`)) return;
    void submit();
  };

  return (
    <div className="ml-enter max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-6 md:py-8 flex flex-col gap-6">
      <header className={`${CARD} flex flex-wrap items-center justify-between gap-3`}>
        <h1 className="font-headline text-headline-sm md:text-headline-md text-on-surface">{title}</h1>
        <div className="flex items-center gap-3">
          {end !== Infinity && (
            <span role="timer" className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full font-mono text-mono-sm tabular-nums ${left < 60 ? 'bg-error-container text-on-error-container' : 'bg-surface-container-low text-on-surface'}`}>
              <Clock className="w-4 h-4" aria-hidden="true" />
              {left >= 3600 && `${Math.floor(left / 3600)}:`}
              {String(Math.floor((left % 3600) / 60)).padStart(2, '0')}:{String(left % 60).padStart(2, '0')} left
            </span>
          )}
          <span className="font-label text-label-sm text-on-surface-variant tabular-nums">{answered} / {questions.length} answered</span>
        </div>
      </header>

      {timeUp && <Alert>The time is up. Your answers are being handed in.</Alert>}
      {error && (
        <Alert>{error} <button type="button" className="underline cursor-pointer" onClick={() => void submit()}>Try again</button></Alert>
      )}

      <nav className="flex flex-wrap gap-2" aria-label="Questions">
        {questions.map((q, i) => (
          <button key={q.id} type="button" aria-label={`Question ${i + 1}${isAnswered(q) ? ', answered' : ''}`} aria-current={i === index} onClick={() => setIndex(i)}
            className={`w-9 h-9 rounded font-label text-label-sm cursor-pointer ${
              i === index ? 'bg-primary text-on-primary ring-2 ring-primary/30'
                : isAnswered(q) ? 'bg-success-container text-on-success-container'
                : 'bg-surface-container-lowest border border-outline-variant text-on-surface-variant'}`}>
            {i + 1}
          </button>
        ))}
      </nav>

      <section className={`${CARD} !p-6 flex flex-col gap-5`}>
        <div className="flex items-center justify-between gap-2">
          <span className="px-2.5 py-0.5 rounded-full bg-primary-container text-on-primary-container font-label text-label-sm">Question {index + 1} of {questions.length}</span>
          <span className={saveState === 'failed' || saveState === 'refused' ? 'font-body text-body-sm text-error' : SUBTLE} aria-live="polite">
            {saveState === 'refused' ? 'Not saved' : saveState === 'failed' ? 'Not saved. Trying again…' : saveState === 'saving' ? 'Saving…' : answered ? 'Saved' : ''}
          </span>
        </div>
        <h2 className="font-headline text-headline-sm text-on-surface leading-snug whitespace-pre-wrap">{question.text}</h2>

        {question.type === 'mcq' ? (
          <div role="radiogroup" aria-label="Answers" className="flex flex-col gap-3">
            {question.options?.map((option, i) => {
              const selected = current !== undefined && 'selected_index' in current && current.selected_index === i;
              return (
                <button key={i} type="button" role="radio" aria-checked={selected} disabled={locked} onClick={() => answer(question.id, { selected_index: i })}
                  className={`w-full text-left rounded-md border p-4 flex items-start gap-3 cursor-pointer transition-colors ${selected ? 'border-primary bg-primary-container/50' : 'border-outline-variant bg-surface hover:border-primary/60'}`}>
                  <span className={`w-6 h-6 rounded-full border flex items-center justify-center font-label text-label-sm shrink-0 ${selected ? 'border-primary bg-primary text-on-primary' : 'border-outline text-on-surface-variant'}`}>
                    {String.fromCharCode(65 + i)}
                  </span>
                  <span className="font-body text-body-md text-on-surface">{option}</span>
                </button>
              );
            })}
          </div>
        ) : (
          <div className="flex flex-col gap-1.5">
            <label htmlFor={`blank-${question.id}`} className="font-label text-label-md text-on-surface">Your answer</label>
            <input id={`blank-${question.id}`} key={question.id} className={INPUT} maxLength={500} autoComplete="off" disabled={locked}
              value={current && 'text' in current ? current.text : ''} onChange={(e) => answer(question.id, { text: e.target.value })} />
          </div>
        )}

        <div className="pt-4 border-t border-outline-variant flex flex-wrap items-center justify-between gap-3">
          <button type="button" className={SECONDARY} disabled={index === 0} onClick={() => setIndex(index - 1)}><ArrowLeft className="w-4 h-4" /> Previous</button>
          {index < questions.length - 1 ? (
            <button type="button" className={PRIMARY} onClick={() => setIndex(index + 1)}>Next <ArrowRight className="w-4 h-4" /></button>
          ) : (
            <button type="button" disabled={submitting} onClick={confirmSubmit}
              className="inline-flex items-center gap-1.5 px-6 py-2.5 rounded bg-success text-on-success font-label text-label-md hover:opacity-90 cursor-pointer disabled:opacity-50">
              <CheckCircle2 className="w-4 h-4" /> {submitting ? 'Handing in…' : 'Submit Quiz'}
            </button>
          )}
        </div>
      </section>
    </div>
  );
}

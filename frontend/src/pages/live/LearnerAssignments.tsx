import { useState } from 'react';
import { useParams } from 'react-router-dom';
import { CheckCircle2, Clock, Download, Send } from 'lucide-react';
import { CourseLayout } from '@/layouts/CourseLayout';
import { Alert, Loading, LoadError } from '@/components/common/States';
import { useAppData } from '@/context/AppDataContext';
import { useLive } from '@/context/LiveContext';
import { useToast } from '@/context/ToastContext';
import { useLoad } from '@/hooks/useLoad';
import { api, errorText } from '@/services/apiClient';
import type { Assignment, Submission } from '@/types';
import { CARD, EMPTY, GOOD, HEADING, INPUT, LABEL, PAGE, PRIMARY, SECONDARY, SUBTLE, WAIT } from './ui';

const MAX_CHARS = 10_000;

interface MySubmission {
  id: string; status: string; can_replace: boolean; text_answer: string | null; has_file: boolean; is_late: boolean;
  final_marks: number | null; max_marks: number | null; feedback: string | null;
  criteria: { name: string; max_marks: number; final_score: number | null; comment: string | null }[];
}

interface Detail { instructions: string; tasks: { title: string; prompt: string }[] }

export function LiveLearnerAssignments() {
  const { id = '' } = useParams();
  const { orgAssignments, orgSubmissions } = useAppData();
  const [openId, setOpenId] = useState<string | null>(null);
  const list = orgAssignments.filter((a) => a.courseId === id);

  return (
    <CourseLayout>
      <div className={PAGE}>
        <header>
          <h2 className={HEADING}>Assignments</h2>
          <p className={SUBTLE}>Hand in your work and read your trainer&apos;s marks and feedback.</p>
        </header>
        {list.length === 0 && <div className={EMPTY}>No published assignments right now.</div>}
        {list.map((a) => {
          const mine = orgSubmissions.find((s) => s.assignmentId === a.id);
          return (
            <article key={a.id} className={`${CARD} flex flex-col gap-4`}>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h3 className="font-headline text-headline-sm text-on-surface">{a.title}</h3>
                  <p className={SUBTLE}>Due {a.dueDate} · {a.totalMarks} marks</p>
                </div>
                <div className="flex items-center gap-2">
                  <span className={`${mine?.status === 'Graded' ? GOOD : WAIT} inline-flex items-center gap-1`}>
                    {mine?.status === 'Graded' ? <><CheckCircle2 className="w-3.5 h-3.5" /> Graded: {mine.marks}/{a.totalMarks}</>
                      : mine ? <><Clock className="w-3.5 h-3.5" /> Submitted, waiting for the grade</> : 'Not submitted'}
                  </span>
                  <button type="button" className={openId === a.id ? SECONDARY : PRIMARY} aria-expanded={openId === a.id} onClick={() => setOpenId(openId === a.id ? null : a.id)}>
                    {openId === a.id ? 'Close' : mine ? 'View' : 'Open'}
                  </button>
                </div>
              </div>
              {openId === a.id && <Work key={mine?.status ?? 'none'} assignment={a} submission={mine} />}
            </article>
          );
        })}
      </div>
    </CourseLayout>
  );
}

function Work({ assignment, submission }: { assignment: Assignment; submission?: Submission }) {
  const [replacing, setReplacing] = useState(false);
  const { data, error, reload } = useLoad(assignment.id, async () => {
    const [detail, mine] = await Promise.all([
      api.get<Detail>(`/assignments/${assignment.id}`),
      submission ? api.get<MySubmission>(`/assignments/${assignment.id}/my-submission`) : null,
    ]);
    return { detail, mine };
  });
  if (error && !data) return <LoadError message={error} onRetry={() => void reload()} />;
  if (!data) return <Loading />;
  const { detail, mine } = data;

  return (
    <div className="pt-4 border-t border-outline-variant flex flex-col gap-4">
      <p className="font-body text-body-md text-on-surface whitespace-pre-wrap">{detail.instructions}</p>
      <ol className="flex flex-col gap-3">
        {detail.tasks.map((t, i) => (
          <li key={i} className="rounded border border-outline-variant p-3.5">
            <p className="font-label text-label-md text-on-surface">{i + 1}. {t.title}</p>
            <p className="font-body text-body-sm text-on-surface-variant whitespace-pre-wrap mt-1">{t.prompt}</p>
          </li>
        ))}
      </ol>
      {mine?.status === 'graded' && (
        <section className="rounded-md bg-success-container/35 border border-success/40 p-4 flex flex-col gap-2">
          <h4 className="font-label text-label-md text-on-success-container">Your grade: {mine.final_marks} / {mine.max_marks}</h4>
          <ul className="flex flex-col gap-1 font-body text-body-sm text-on-surface">
            {mine.criteria.map((c) => (
              <li key={c.name}><strong>{c.name}:</strong> {c.final_score} / {c.max_marks}{c.comment ? ` · ${c.comment}` : ''}</li>
            ))}
          </ul>
          {mine.feedback && <p className="font-body text-body-sm text-on-surface whitespace-pre-wrap">{mine.feedback}</p>}
        </section>
      )}
      {mine ? (
        <section className="flex flex-col gap-2">
          <div className="flex items-center justify-between gap-2">
            <h4 className="font-label text-label-md text-on-surface">What you handed in{mine.is_late ? ' (late)' : ''}</h4>
            {mine.has_file && (
              <button type="button" className={SECONDARY} onClick={() => void api.download(`/submissions/${mine.id}/file`, 'my-submission')}><Download className="w-4 h-4" /> My file</button>
            )}
          </div>
          <pre className="rounded-md bg-surface-container-low p-4 font-mono text-mono-sm whitespace-pre-wrap max-h-80 overflow-y-auto">{mine.text_answer}</pre>
          {mine.can_replace && (
            <button type="button" className={`${SECONDARY} self-start`} aria-expanded={replacing} onClick={() => setReplacing(!replacing)}>{replacing ? 'Keep this version' : 'Replace my work'}</button>
          )}
          {mine.can_replace && replacing && (
            <HandIn assignment={assignment} before={mine.has_file ? '' : mine.text_answer ?? ''} onDone={async () => { await reload(); setReplacing(false); }} />
          )}
        </section>
      ) : (
        <HandIn assignment={assignment} />
      )}
    </div>
  );
}

function HandIn({ assignment, before = '', onDone }: { assignment: Assignment; before?: string; onDone?: () => Promise<void> }) {
  const { reload } = useLive();
  const { showToast } = useToast();
  const [mode, setMode] = useState<'text' | 'file'>('text');
  const [text, setText] = useState(before);
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (busy || !window.confirm(onDone ? 'Replace the work you handed in before?' : 'Hand in this work? You can replace it until it is graded or the due date has passed.')) return;
    setBusy(true);
    setError('');
    try {
      if (mode === 'file' && file) await api.upload(`/assignments/${assignment.id}/submissions/file`, file);
      else await api.post(`/assignments/${assignment.id}/submissions`, { text_answer: text });
      showToast('Handed in. Your trainer will grade it.', 'success');
      await reload();
      await onDone?.();
    } catch (err) {
      setError(errorText(err));
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="flex flex-col gap-3">
      <div className="flex gap-4" role="radiogroup" aria-label="How to hand in">
        {(['text', 'file'] as const).map((m) => (
          <label key={m} className="inline-flex items-center gap-2 font-body text-body-md cursor-pointer">
            <input type="radio" name={`mode-${assignment.id}`} className="accent-primary" checked={mode === m} onChange={() => setMode(m)} />
            {m === 'text' ? 'Write the answer here' : 'Upload a file'}
          </label>
        ))}
      </div>
      {mode === 'text' ? (
        <div className="flex flex-col gap-1">
          <label className={LABEL} htmlFor={`answer-${assignment.id}`}>Your answer ({text.length} / {MAX_CHARS} characters)</label>
          <textarea id={`answer-${assignment.id}`} rows={10} required maxLength={MAX_CHARS} className={`${INPUT} font-mono text-mono-sm`} value={text} onChange={(e) => setText(e.target.value)} />
        </div>
      ) : (
        <div className="flex flex-col gap-1">
          <label className={LABEL} htmlFor={`file-${assignment.id}`}>PDF, DOCX, TXT or MD with up to {MAX_CHARS} characters of text</label>
          <input id={`file-${assignment.id}`} type="file" required accept=".pdf,.docx,.txt,.md" className={INPUT} onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
        </div>
      )}
      {error && <Alert>{error}</Alert>}
      <button type="submit" disabled={busy || (mode === 'text' ? !text.trim() : !file)} className={`${PRIMARY} self-end`}><Send className="w-4 h-4" /> {busy ? 'Handing in…' : 'Hand in'}</button>
    </form>
  );
}

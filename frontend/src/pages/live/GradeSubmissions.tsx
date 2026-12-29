import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { CheckCircle2, Download, Loader2, Sparkles } from 'lucide-react';
import { Alert, Loading, LoadError } from '@/components/common/States';
import { useAppData } from '@/context/AppDataContext';
import { useLive } from '@/context/LiveContext';
import { useToast } from '@/context/ToastContext';
import { useLoad } from '@/hooks/useLoad';
import { api, ApiError, errorText } from '@/services/apiClient';
import { computeInitials } from '@/services/authService';
import { formatDateTime } from '@/services/format';
import { CARD, EMPTY, GOOD, HEADING, INPUT, LABEL, PAGE, PRIMARY, SECONDARY, SUBTLE, WAIT } from './ui';

interface Criterion { id: string; name: string; description: string | null; max_marks: number }
interface Row {
  id: string; learner_name: string | null; status: string; is_late: boolean; submitted_at: string;
  text_answer: string | null; has_file: boolean; final_marks: number | null; feedback: string | null;
  ai_grade: { flagged?: string; message?: string; overall_feedback?: string; strengths?: string[]; improvements?: string[] } | null;
  scores: { criterion_id: string; ai_score: number | null; ai_justification: string | null; final_score: number | null; comment: string | null }[];
}

export function LiveGradeSubmissions() {
  const { id = '' } = useParams();
  const { orgAssignments } = useAppData();
  const listed = orgAssignments.find((a) => a.id === id);
  const { data, error, reload } = useLoad(id, async () => {
    const [assignment, rows] = await Promise.all([
      api.get<{ title: string; course_id: string; criteria: Criterion[] }>(`/assignments/${id}`),
      api.all<Row>(`/assignments/${id}/submissions`),
    ]);
    return { ...assignment, rows };
  });
  const [selected, setSelected] = useState<string | null>(null);

  // The AI's suggestion arrives a little after the submission.
  const waiting = data?.rows.some((r) => r.status === 'submitted' && !r.ai_grade) ?? false;
  useEffect(() => {
    if (!waiting) return;
    const timer = window.setInterval(() => void reload(), 10_000);
    return () => window.clearInterval(timer);
  }, [reload, waiting]);

  if (error && !data) return <LoadError message={error} onRetry={() => void reload()} />;
  if (!data) return <Loading />;
  const max = data.criteria.reduce((sum, c) => sum + c.max_marks, 0);
  const active = data.rows.find((r) => r.id === selected) ?? data.rows.find((r) => r.status !== 'graded') ?? data.rows[0];

  return (
    <div className={PAGE}>
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className={HEADING}>{data.title}</h1>
          <p className={SUBTLE}>{data.rows.length} submission(s) · {max} marks · Due {listed?.dueDate ?? 'not set'}</p>
        </div>
        <Link to={`/courses/${data.course_id}/assignments`} className={SECONDARY}>Back to Assignments</Link>
      </header>
      {!active ? (
        <div className={EMPTY}>No submissions yet. A learner&apos;s work appears here as soon as it is handed in.</div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <aside className={`${CARD} !p-0 lg:col-span-4 overflow-hidden self-start`}>
            <h2 className="px-4 py-3 border-b border-outline-variant font-title text-title-md text-on-surface">Submissions ({data.rows.length})</h2>
            <ul className="divide-y divide-outline-variant">
              {data.rows.map((r) => (
                <li key={r.id}>
                  <button type="button" aria-current={r.id === active.id} onClick={() => setSelected(r.id)}
                    className={`w-full text-left px-4 py-3.5 flex items-center justify-between gap-2 cursor-pointer ${r.id === active.id ? 'bg-primary-container/50 border-l-4 border-primary' : 'hover:bg-surface-container-low/40'}`}>
                    <span className="flex items-center gap-2.5 min-w-0">
                      <span className="w-8 h-8 rounded-full bg-primary text-on-primary font-label text-label-sm flex items-center justify-center shrink-0">{computeInitials(r.learner_name ?? '?')}</span>
                      <span className="min-w-0">
                        <span className="block font-label text-label-md text-on-surface truncate">{r.learner_name}</span>
                        <span className="block font-body text-[11px] text-on-surface-variant">{formatDateTime(r.submitted_at)}{r.is_late ? ' · late' : ''}</span>
                      </span>
                    </span>
                    <span className={r.status === 'graded' ? GOOD : WAIT}>{r.status === 'graded' ? `${r.final_marks}/${max}` : 'To grade'}</span>
                  </button>
                </li>
              ))}
            </ul>
          </aside>
          <GradeForm key={`${active.id}:${active.submitted_at}`} row={active} criteria={data.criteria} max={max} onSaved={async () => { setSelected(active.id); await reload(); }} />
        </div>
      )}
    </div>
  );
}

function GradeForm({ row, criteria, max, onSaved }: { row: Row; criteria: Criterion[]; max: number; onSaved: () => Promise<void> }) {
  const { reload: reloadLists } = useLive();
  const { showToast } = useToast();
  const score = (id: string) => row.scores.find((s) => s.criterion_id === id);
  /** Only what the trainer typed. Everything else shows the saved mark, or else the AI's suggestion. */
  const [typed, setTyped] = useState<Record<string, { mark?: string; comment?: string }>>({});
  const [typedFeedback, setTypedFeedback] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const mark = (id: string) => typed[id]?.mark ?? String(score(id)?.final_score ?? score(id)?.ai_score ?? '');
  const comment = (id: string) => typed[id]?.comment ?? score(id)?.comment ?? '';
  const feedback = typedFeedback ?? row.feedback ?? (row.status === 'graded' ? '' : row.ai_grade?.overall_feedback ?? '');
  const complete = criteria.every((c) => mark(c.id) !== '' && Number(mark(c.id)) >= 0 && Number(mark(c.id)) <= c.max_marks);
  const total = criteria.reduce((sum, c) => sum + (Number(mark(c.id)) || 0), 0);
  const type = (id: string, patch: { mark?: string; comment?: string }) => setTyped((all) => ({ ...all, [id]: { ...all[id], ...patch } }));

  const publish = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      await api.patch(`/submissions/${row.id}/grade`, {
        scores: criteria.map((c) => ({ criterion_id: c.id, final_score: Number(mark(c.id)), comment: comment(c.id).trim() || null })),
        feedback: feedback.trim() || null,
        submitted_at: row.submitted_at,
      });
      await Promise.all([onSaved(), reloadLists()]);
      setTyped({});
      setTypedFeedback(null);
      showToast('Grade published to the learner.', 'success');
    } catch (err) {
      setError(errorText(err));
      if (err instanceof ApiError && err.status === 409) {
        showToast(errorText(err), 'warning');
        await onSaved();
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="lg:col-span-8 flex flex-col gap-5">
      <div className={`${CARD} flex flex-col gap-3`}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-title text-title-md text-on-surface">{row.learner_name}&apos;s answer</h2>
          {row.has_file && <button type="button" className={SECONDARY} onClick={() => void api.download(`/submissions/${row.id}/file`, `${row.learner_name ?? 'submission'}`).catch((err) => setError(errorText(err)))}><Download className="w-4 h-4" /> Original file</button>}
        </div>
        <pre className="rounded-md bg-graphite text-pure-white p-4 font-mono text-mono-sm overflow-auto max-h-96 whitespace-pre-wrap leading-relaxed">{row.text_answer}</pre>
        {row.ai_grade?.flagged ? <Alert>{row.ai_grade.message}</Alert> : !row.ai_grade && row.status === 'submitted' ? (
          <p className={`${SUBTLE} inline-flex items-center gap-2`}><Loader2 className="w-4 h-4 animate-spin" /> The AI is preparing its suggestion. You can also mark this now.</p>
        ) : row.ai_grade && (
          <div className="rounded-md bg-secondary-container/40 p-4 font-body text-body-sm text-on-surface flex flex-col gap-1.5">
            <p className="inline-flex items-center gap-1.5 font-label text-label-md"><Sparkles className="w-4 h-4" /> AI suggestion: {row.scores.reduce((s, x) => s + (x.ai_score ?? 0), 0)} / {max}</p>
            <p>{row.ai_grade.overall_feedback}</p>
          </div>
        )}
      </div>

      <form onSubmit={publish} className={`${CARD} flex flex-col gap-4`}>
        <div className="flex items-center justify-between">
          <h2 className="font-title text-title-md text-on-surface">Your marks</h2>
          <p className="font-display text-headline-sm text-primary tabular-nums">{total} / {max}</p>
        </div>
        {criteria.map((c) => (
          <div key={c.id} className="rounded border border-outline-variant p-3.5 flex flex-col gap-2">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="flex-1 min-w-[200px]">
                <p className="font-label text-label-md text-on-surface">{c.name}</p>
                {c.description && <p className={SUBTLE}>{c.description}</p>}
              </div>
              <label className="inline-flex items-center gap-2 font-body text-body-sm">
                <input type="number" aria-label={`Marks for ${c.name}`} required min={0} max={c.max_marks} step={0.25} className={`${INPUT} !w-24`} value={mark(c.id)} onChange={(e) => type(c.id, { mark: e.target.value })} />
                / {c.max_marks}
              </label>
            </div>
            {score(c.id)?.ai_justification && <p className="font-body text-[12px] text-secondary">AI ({score(c.id)?.ai_score}): {score(c.id)?.ai_justification}</p>}
            <input aria-label={`Comment on ${c.name}`} className={INPUT} placeholder="Comment for the learner (optional)" value={comment(c.id)} onChange={(e) => type(c.id, { comment: e.target.value })} />
          </div>
        ))}
        <div className="flex flex-col gap-1">
          <label htmlFor="feedback" className={LABEL}>Feedback (the learner sees this)</label>
          <textarea id="feedback" rows={4} className={INPUT} value={feedback} onChange={(e) => setTypedFeedback(e.target.value)} />
        </div>
        {error && <Alert>{error}</Alert>}
        <button type="submit" disabled={busy || !complete} className={`${PRIMARY} self-end`}><CheckCircle2 className="w-4 h-4" /> {row.status === 'graded' ? 'Update Published Grade' : 'Publish Grade'}</button>
      </form>
    </section>
  );
}

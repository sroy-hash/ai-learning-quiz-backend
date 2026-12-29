import { Fragment, useState } from 'react';
import { useParams } from 'react-router-dom';
import { Play, Plus, ShieldCheck } from 'lucide-react';
import { CourseLayout } from '@/layouts/CourseLayout';
import { JobProgress } from '@/components/common/JobProgress';
import { Alert, Loading, LoadError } from '@/components/common/States';
import { useToast } from '@/context/ToastContext';
import { useJob } from '@/hooks/useJob';
import { useLoad } from '@/hooks/useLoad';
import { api, errorText } from '@/services/apiClient';
import { formatDateTime } from '@/services/format';
import { CARD, HEADING, INPUT, LABEL, PAGE, PRIMARY, SECONDARY, SUBTLE } from './ui';

interface Run { id: string; status: string; created_at: string; metrics: Record<string, number | null> | null }
interface Case { id: string; question: string; reference_answer: string }

const METRICS: [key: string, label: string, help: string][] = [
  ['grounded_rate', 'Grounded', 'Answers fully supported by the course material'],
  ['refusal_rate', 'Refused', 'Questions the tutor declined to answer'],
  ['faithfulness', 'Faithfulness', 'Statements in the answer that the passages support'],
  ['answer_relevancy', 'Relevance', 'How well the answer addresses the question'],
  ['context_precision', 'Context precision', 'Passages found that were useful'],
  ['context_recall', 'Context recall', 'Expected answer covered by the passages found'],
];

interface Answer { case_id: string; answer: string | null; error: string | null; metrics: Record<string, unknown> | null }

/** The tutor's answers of one run, next to the answers that were expected. */
function RunAnswers({ runId, cases }: { runId: string; cases: Case[] }) {
  const { data, error, reload } = useLoad(runId, () => api.get<{ results: Answer[] }>(`/evaluations/${runId}`));
  if (error && !data) return <LoadError message={error} onRetry={() => void reload()} />;
  if (!data) return <Loading />;
  if (data.results.length === 0) return <p className={SUBTLE}>No answers were kept for this run.</p>;
  return (
    <ul className="flex flex-col gap-3 pb-3">
      {data.results.map((r) => {
        const test = cases.find((c) => c.id === r.case_id);
        const scores = METRICS.filter(([key]) => typeof r.metrics?.[key] === 'number').map(([key, label]) => `${label} ${percent(r.metrics?.[key] as number)}`);
        return (
          <li key={r.case_id} className="rounded border border-outline-variant p-3 font-body text-body-sm">
            <p className="font-label text-label-md text-on-surface">{test?.question ?? 'Deleted question'}</p>
            <p className="text-on-surface whitespace-pre-wrap mt-1">{r.error ? `Failed: ${r.error}` : r.answer}</p>
            {test && <p className={`${SUBTLE} mt-1`}>Expected: {test.reference_answer}</p>}
            {scores.length > 0 && <p className={`${SUBTLE} mt-1`}>{scores.join(' · ')}</p>}
          </li>
        );
      })}
    </ul>
  );
}

const percent = (value: number | null | undefined) => (typeof value === 'number' ? `${Math.round(value * 100)}%` : 'Not measured');

export function LiveQuality() {
  const { id = '' } = useParams();
  const { showToast } = useToast();
  const { data, error, reload } = useLoad(id, async () => {
    const [runs, cases] = await Promise.all([
      api.get<Run[]>(`/evaluations?course_id=${id}`),
      api.get<Case[]>(`/courses/${id}/eval-cases`),
    ]);
    return { runs: [...runs].sort((a, b) => b.created_at.localeCompare(a.created_at)), cases };
  });
  const [question, setQuestion] = useState('');
  const [expected, setExpected] = useState('');
  const [formError, setFormError] = useState('');
  const [scores, setScores] = useState(true);
  const [count, setCount] = useState('');
  const [openRun, setOpenRun] = useState<string | null>(null);
  const [editing, setEditing] = useState<Case | null>(null);
  const job = useJob(`evaluation_${id}`, async () => {
    await reload();
    showToast('The evaluation is finished.', 'success');
  });

  const add = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post(`/courses/${id}/eval-cases`, { question: question.trim(), reference_answer: expected.trim() });
      setQuestion('');
      setExpected('');
      setFormError('');
      await reload();
    } catch (err) {
      setFormError(errorText(err));
    }
  };

  const change = async (action: () => Promise<unknown>) => {
    try {
      await action();
      setEditing(null);
      setFormError('');
      await reload();
    } catch (err) {
      setFormError(errorText(err));
    }
  };
  const link = 'font-label text-label-sm hover:underline cursor-pointer';

  const latest = data?.runs.find((r) => r.status === 'completed' && r.metrics?.total_cases);
  return (
    <CourseLayout>
      <div className={PAGE}>
        <section className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className={`${HEADING} inline-flex items-center gap-2`}><ShieldCheck className="w-5 h-5 text-secondary" /> AI Quality Report</h2>
            <p className={SUBTLE}>The tutor answers your test questions and every answer is checked against the course material.</p>
          </div>
          <button type="button" className={PRIMARY} disabled={job.running || !data?.cases.length}
            onClick={() => void job.start(async () => (await api.post<{ job_id: string }>(`/courses/${id}/evaluations`, { config: { scores, ...(count ? { max_cases: Number(count) } : {}) } })).job_id)}>
            <Play className="w-4 h-4 fill-current" /> Run Evaluation
          </button>
        </section>
        <div className="flex flex-wrap items-center gap-x-6 gap-y-2 font-body text-body-sm text-on-surface">
          <label className="inline-flex items-center gap-2"><input type="checkbox" className="accent-primary" checked={scores} onChange={(e) => setScores(e.target.checked)} /> Also give the four quality scores (one more AI call per question)</label>
          <label className="inline-flex items-center gap-2">Questions <input type="number" min={1} max={data?.cases.length} placeholder="all" aria-label="How many questions" className={`${INPUT} !w-24`} value={count} onChange={(e) => setCount(e.target.value)} /></label>
        </div>
        <JobProgress job={job} label="Answering and checking the test questions…" />
        {error && !data && <LoadError message={error} onRetry={() => void reload()} />}
        {!data && !error && <Loading />}
        {data && (
          <>
            {latest && (
              <section className="grid grid-cols-2 lg:grid-cols-3 gap-4">
                {METRICS.map(([key, label, help]) => (
                  <div key={key} className={CARD}>
                    <span className={LABEL}>{label}</span>
                    <p className={`font-display tabular-nums mt-1 ${typeof latest.metrics?.[key] === 'number' ? 'text-headline-lg text-primary' : 'text-title-md text-on-surface-variant'}`}>{percent(latest.metrics?.[key])}</p>
                    <p className="font-body text-[12px] text-on-surface-variant">{help}</p>
                  </div>
                ))}
              </section>
            )}
            {typeof latest?.metrics?.scored_cases === 'number' && <p className={SUBTLE}>The last four scores follow the RAGAS definitions and were given by the judge model for {latest.metrics.scored_cases} answered question(s). Use them to compare runs with each other.</p>}
            <section className={`${CARD} flex flex-col gap-3`}>
              <h3 className="font-title text-title-md text-on-surface">Runs</h3>
              {data.runs.length === 0 && <p className={SUBTLE}>No runs yet. Add test questions, then run the evaluation.</p>}
              <ul className="divide-y divide-outline-variant">
                {data.runs.map((r) => (
                  <Fragment key={r.id}>
                  <li className="py-2.5 flex flex-wrap justify-between gap-2 font-body text-body-sm text-on-surface">
                    <span>
                      {formatDateTime(r.created_at)}
                      {r.status === 'completed' && <button type="button" aria-expanded={openRun === r.id} className={`${link} text-primary ml-3`} onClick={() => setOpenRun(openRun === r.id ? null : r.id)}>{openRun === r.id ? 'Hide answers' : 'Show answers'}</button>}
                    </span>
                    <span>{r.status === 'completed' ? `${r.metrics?.total_cases ?? 0} questions · grounded ${percent(r.metrics?.grounded_rate)} · ${r.metrics?.error_count ?? 0} errors` : r.status}{METRICS.slice(2).filter(([key]) => typeof r.metrics?.[key] === 'number').map(([key, label]) => ` · ${label.toLowerCase()} ${percent(r.metrics?.[key])}`)}</span>
                  </li>
                  {openRun === r.id && <li><RunAnswers runId={r.id} cases={data.cases} /></li>}
                  </Fragment>
                ))}
              </ul>
            </section>
            <section className={`${CARD} flex flex-col gap-3`}>
              <h3 className="font-title text-title-md text-on-surface">Test questions ({data.cases.length})</h3>
              <form onSubmit={add} className="grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
                <div className="md:col-span-5 flex flex-col gap-1"><label className={LABEL} htmlFor="case-q">Question</label><input id="case-q" required className={INPUT} value={question} onChange={(e) => setQuestion(e.target.value)} /></div>
                <div className="md:col-span-5 flex flex-col gap-1"><label className={LABEL} htmlFor="case-a">Correct answer</label><input id="case-a" required className={INPUT} value={expected} onChange={(e) => setExpected(e.target.value)} /></div>
                <button type="submit" className={`${SECONDARY} md:col-span-2`}><Plus className="w-4 h-4" /> Add</button>
              </form>
              {formError && <Alert>{formError}</Alert>}
              <ul className="divide-y divide-outline-variant">
                {data.cases.map((c) => (
                  <li key={c.id} className="py-2.5">
                    {editing?.id === c.id ? (
                      <form className="flex flex-col gap-2" onSubmit={(e) => { e.preventDefault(); void change(() => api.put(`/eval-cases/${c.id}`, { question: editing.question.trim(), reference_answer: editing.reference_answer.trim() })); }}>
                        <input aria-label="Change the question" required className={INPUT} value={editing.question} onChange={(e) => setEditing({ ...editing, question: e.target.value })} />
                        <input aria-label="Change the correct answer" required className={INPUT} value={editing.reference_answer} onChange={(e) => setEditing({ ...editing, reference_answer: e.target.value })} />
                        <div className="flex gap-3"><button type="submit" className={`${link} text-primary`}>Save</button><button type="button" className={`${link} text-on-surface-variant`} onClick={() => setEditing(null)}>Cancel</button></div>
                      </form>
                    ) : (
                      <div className="flex items-start justify-between gap-3">
                        <div><p className="font-label text-label-md text-on-surface">{c.question}</p><p className={SUBTLE}>{c.reference_answer}</p></div>
                        <div className="flex gap-3 shrink-0">
                          <button type="button" className={`${link} text-primary`} onClick={() => setEditing(c)}>Edit</button>
                          <button type="button" className={`${link} text-error`} onClick={() => window.confirm(`Delete the test question "${c.question}"?`) && void change(() => api.delete(`/eval-cases/${c.id}`))}>Delete</button>
                        </div>
                      </div>
                    )}
                  </li>
                ))}
              </ul>
            </section>
          </>
        )}
      </div>
    </CourseLayout>
  );
}

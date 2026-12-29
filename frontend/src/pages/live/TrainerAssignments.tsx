import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { CheckCircle2, PenLine, Plus, RefreshCw, Save, Sparkles, Trash2 } from 'lucide-react';
import { CourseLayout } from '@/layouts/CourseLayout';
import { JobProgress } from '@/components/common/JobProgress';
import { Alert, Loading, LoadError } from '@/components/common/States';
import { useAppData } from '@/context/AppDataContext';
import { useLive } from '@/context/LiveContext';
import { useToast } from '@/context/ToastContext';
import { useJob } from '@/hooks/useJob';
import { useLoad } from '@/hooks/useLoad';
import { api, errorText } from '@/services/apiClient';
import { fromLocalInput, toLocalInput } from '@/services/format';
import { TopicPicker } from './TopicPicker';
import { CARD, DANGER, EMPTY, GOOD, HEADING, INPUT, LABEL, PAGE, PRIMARY, SECONDARY, SUBTLE, WAIT } from './ui';

export function LiveTrainerAssignments() {
  const { id = '' } = useParams();
  const { orgCourses, orgAssignments, orgSubmissions, orgTopics } = useAppData();
  const { reload } = useLive();
  const { showToast } = useToast();
  const list = orgAssignments.filter((a) => a.courseId === id);
  const topics = orgTopics.filter((t) => t.courseId === id);
  const ready = orgCourses.find((c) => c.id === id)?.readyDocuments ?? 0;

  const [showForm, setShowForm] = useState(false);
  const [openId, setOpenId] = useState<string | null>(null);
  const [picked, setPicked] = useState<string[]>([]);
  const [goals, setGoals] = useState('');
  const [difficulty, setDifficulty] = useState('medium');
  const [tasks, setTasks] = useState(1);
  const [error, setError] = useState('');
  const [own, setOwn] = useState({ title: '', instructions: '' });
  const [creating, setCreating] = useState(false);

  const job = useJob(`assignment_${id}`, async (result) => {
    await reload();
    setShowForm(false);
    setOpenId(String(result.assignment_id));
    showToast('The assignment draft is ready. Please review it before you publish.', 'success');
  });

  const generate = (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    void job.start(async () => {
      const body = {
        topic_ids: picked, task_count: tasks, difficulty,
        learning_objectives: goals.split('\n').map((g) => g.trim()).filter(Boolean),
      };
      return (await api.post<{ job_id: string }>(`/courses/${id}/assignments/generate`, body)).job_id;
    });
  };

  const createOwn = async (e: React.FormEvent) => {
    e.preventDefault();
    if (creating) return;
    setCreating(true);
    setError('');
    try {
      const body = { title: own.title.trim(), instructions: own.instructions.trim(), criteria: [{ name: 'Correctness', max_marks: 10 }] };
      const made = await api.post<{ id: string }>(`/courses/${id}/assignments`, body);
      await reload();
      setOwn({ title: '', instructions: '' });
      setShowForm(false);
      setOpenId(made.id);
    } catch (err) {
      setError(errorText(err));
    } finally {
      setCreating(false);
    }
  };

  return (
    <CourseLayout>
      <div className={PAGE}>
        <section className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className={HEADING}>Assignments</h2>
            <p className={SUBTLE}>The AI drafts assignments and suggests marks. You decide what is published and what the final marks are.</p>
          </div>
          <button type="button" className={PRIMARY} onClick={() => setShowForm(!showForm)}><Plus className="w-4 h-4" /> {showForm ? 'Close Form' : 'New Assignment'}</button>
        </section>

        {(showForm || job.running || job.error) && (
          <form onSubmit={generate} className={`${CARD} flex flex-col gap-4`}>
            <h3 className="font-title text-title-md text-on-surface">Draft an assignment with AI</h3>
            {ready === 0 && <Alert>No document is ready yet. <Link className="underline" to={`/courses/${id}/material`}>Upload material first.</Link></Alert>}
            <TopicPicker courseId={id} topics={topics} picked={picked} onChange={setPicked} />
            <div className="flex flex-col gap-1">
              <label className={LABEL} htmlFor="goals">What should learners show they can do? One goal per line.</label>
              <textarea id="goals" rows={3} required className={INPUT} value={goals} onChange={(e) => setGoals(e.target.value)} placeholder="Write a for loop over a list" />
            </div>
            <div className="grid grid-cols-2 gap-3 max-w-md">
              <div className="flex flex-col gap-1">
                <label className={LABEL} htmlFor="level">Difficulty</label>
                <select id="level" className={INPUT} value={difficulty} onChange={(e) => setDifficulty(e.target.value)}>
                  <option value="easy">Easy</option><option value="medium">Medium</option><option value="hard">Hard</option>
                </select>
              </div>
              <div className="flex flex-col gap-1">
                <label className={LABEL} htmlFor="tasks">Number of tasks</label>
                <input id="tasks" type="number" min={1} max={10} className={INPUT} value={tasks} onChange={(e) => setTasks(Number(e.target.value))} />
              </div>
            </div>
            {error && <Alert>{error}</Alert>}
            <JobProgress job={job} label="Writing the assignment and its marking scheme…" />
            <button type="submit" disabled={job.running || ready === 0} className={`${PRIMARY} self-end`}><Sparkles className="w-4 h-4" /> Draft with AI</button>
          </form>
        )}
        {showForm && !job.running && (
          <form onSubmit={createOwn} className={`${CARD} flex flex-col gap-3`}>
            <h3 className="font-title text-title-md text-on-surface">Or write it yourself</h3>
            <label className={LABEL} htmlFor="own-title">Assignment title</label>
            <input id="own-title" required maxLength={200} className={INPUT} value={own.title} onChange={(e) => setOwn({ ...own, title: e.target.value })} />
            <label className={LABEL} htmlFor="own-text">What learners have to do</label>
            <textarea id="own-text" required rows={3} maxLength={20000} className={INPUT} value={own.instructions} onChange={(e) => setOwn({ ...own, instructions: e.target.value })} />
            <button type="submit" disabled={creating} className={`${SECONDARY} self-end`}><PenLine className="w-4 h-4" /> Create draft</button>
          </form>
        )}

        {list.length === 0 && !showForm && <div className={EMPTY}>No assignments in this course yet.</div>}
        {list.map((a) => {
          const subs = orgSubmissions.filter((s) => s.assignmentId === a.id);
          const waiting = subs.filter((s) => s.status === 'Submitted').length;
          return (
            <article key={a.id} className={`${CARD} flex flex-col gap-4`}>
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <h3 className="font-title text-title-md text-on-surface">{a.title}</h3>
                    <span className={a.status === 'Published' ? GOOD : WAIT}>{a.status}</span>
                  </div>
                  <p className={SUBTLE}>Due {a.dueDate} · {a.totalMarks} marks · {subs.length} submitted · {waiting} to grade</p>
                </div>
                <div className="flex gap-2">
                  <button type="button" className={SECONDARY} aria-expanded={openId === a.id} onClick={() => setOpenId(openId === a.id ? null : a.id)}>
                    {openId === a.id ? 'Close' : a.status === 'Draft' ? 'Review & edit' : 'Details'}
                  </button>
                  {a.status !== 'Draft' && <Link to={`/assignments/${a.id}/submissions`} className={PRIMARY}>Grade</Link>}
                </div>
              </div>
              {openId === a.id && <Editor id={a.id} />}
            </article>
          );
        })}
      </div>
    </CourseLayout>
  );
}

interface Task {
  title: string; prompt: string; expected_solution_points?: string[]; max_marks?: number; topic_id?: string; source_chunk_ids?: string[];
}
interface Detail {
  id: string; title: string; instructions: string; model_answer: string | null; due_at: string | null;
  status: 'draft' | 'published' | 'archived';
  tasks: Task[];
  criteria: { id: string; name: string; description: string | null; max_marks: number }[];
}
interface Criterion { name: string; description: string; max: string }

function Editor({ id }: { id: string }) {
  const { reload: reloadLists } = useLive();
  const { showToast } = useToast();
  const { data, error: loadError, reload, setData } = useLoad(id, () => api.get<Detail>(`/assignments/${id}`));
  const [form, setForm] = useState({ title: '', instructions: '', answer: '', due: '' });
  const [criteria, setCriteria] = useState<Criterion[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [hintFor, setHintFor] = useState<number | null>(null);
  const [hint, setHint] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!data) return;
    setForm({ title: data.title, instructions: data.instructions, answer: data.model_answer ?? '', due: toLocalInput(data.due_at) });
    setTasks(data.tasks);
    setCriteria(data.criteria.map((c) => ({ name: c.name, description: c.description ?? '', max: String(c.max_marks) })));
  }, [data]);

  const job = useJob(`task_${id}`, async () => {
    await reload();
    showToast('The task was rewritten. Please check it.', 'success');
  });

  if (loadError && !data) return <LoadError message={loadError} onRetry={() => void reload()} />;
  if (!data) return <Loading />;
  const draft = data.status === 'draft';
  const closed = busy || job.running || !draft;

  const run = async (action: () => Promise<unknown>, done: string) => {
    setBusy(true);
    setError('');
    try {
      await action();
      await reloadLists();
      showToast(done, 'success');
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  };

  const save = async () => {
    const due_at = fromLocalInput(form.due);
    const body = draft
      ? {
          due_at, title: form.title, instructions: form.instructions, model_answer: form.answer.trim() || null,
          tasks: tasks.map(({ title, prompt, expected_solution_points, max_marks, topic_id, source_chunk_ids }) => ({
            title, prompt, expected_solution_points: expected_solution_points?.filter((p) => p.trim()), max_marks, topic_id, source_chunk_ids,
          })),
          criteria: criteria.map((c) => ({ name: c.name, description: c.description.trim() || null, max_marks: Number(c.max) })),
        }
      : { due_at };
    setData(await api.patch<Detail>(`/assignments/${id}`, body));
  };
  const publish = async () => {
    await save();
    await api.post(`/assignments/${id}/publish`);
    await reload();
  };
  const rewrite = async (i: number) => {
    setBusy(true);
    setError('');
    setHintFor(null);
    try {
      await save();
      void job.start(async () => (await api.post<{ job_id: string }>(`/assignments/${id}/tasks/${i + 1}/regenerate`, { hint: hint.trim() || null })).job_id);
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  };
  const setTask = (i: number, patch: Partial<Task>) => setTasks((all) => all.map((t, k) => (k === i ? { ...t, ...patch } : t)));
  const setCriterion = (i: number, patch: Partial<Criterion>) => setCriteria((all) => all.map((c, k) => (k === i ? { ...c, ...patch } : c)));

  return (
    <div className="pt-4 border-t border-outline-variant flex flex-col gap-4">
      {!draft && <p className={SUBTLE}>Published: only the due date can change. Unpublish it to edit the rest, as long as nobody has submitted.</p>}
      <fieldset disabled={closed} className="flex flex-col gap-3">
        <label className={LABEL} htmlFor={`t-${id}`}>Title</label>
        <input id={`t-${id}`} className={INPUT} maxLength={200} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
        <label className={LABEL} htmlFor={`i-${id}`}>Instructions for learners</label>
        <textarea id={`i-${id}`} rows={4} className={INPUT} value={form.instructions} onChange={(e) => setForm({ ...form, instructions: e.target.value })} />
      </fieldset>
      <div className="flex flex-col gap-2">
        <h4 className="font-label text-label-md text-on-surface">Tasks</h4>
        {!draft && data.tasks.map((t, i) => (
          <div key={i} className="rounded border border-outline-variant p-3.5 font-body text-body-sm">
            <p className="font-label text-label-md text-on-surface">{i + 1}. {t.title}</p>
            <p className="text-on-surface-variant whitespace-pre-wrap mt-1">{t.prompt}</p>
          </div>
        ))}
        {draft && tasks.map((t, i) => (
          <fieldset key={i} disabled={closed} className="rounded border border-outline-variant p-3.5 flex flex-col gap-2">
            <div className="flex items-center gap-2">
              <input aria-label={`Task ${i + 1} title`} maxLength={200} className={INPUT} value={t.title} onChange={(e) => setTask(i, { title: e.target.value })} />
              <button type="button" className={`${SECONDARY} shrink-0`} onClick={() => { setHint(''); setHintFor(hintFor === i ? null : i); }}><RefreshCw className="w-4 h-4" /> Regenerate</button>
              <button type="button" aria-label={`Remove task ${i + 1}`} className="text-error p-2 cursor-pointer" onClick={() => { setHintFor(null); setTasks((all) => all.filter((_, k) => k !== i)); }}><Trash2 className="w-4 h-4" /></button>
            </div>
            {hintFor === i && (
              <div className="flex flex-wrap gap-2 rounded bg-surface-container-low/70 p-3">
                <input aria-label="What should change?" className={`${INPUT} flex-1 min-w-[200px]`} maxLength={500} placeholder="What should change? (optional)" value={hint} onChange={(e) => setHint(e.target.value)} />
                <button type="button" className={PRIMARY} onClick={() => void rewrite(i)}>Rewrite with AI</button>
              </div>
            )}
            <textarea aria-label={`Task ${i + 1} text`} rows={3} maxLength={10000} className={INPUT} value={t.prompt} onChange={(e) => setTask(i, { prompt: e.target.value })} />
            <label className={LABEL} htmlFor={`p-${id}-${i}`}>A good answer contains, one point per line (learners never see this)</label>
            <textarea id={`p-${id}-${i}`} rows={2} className={INPUT} value={(t.expected_solution_points ?? []).join('\n')} onChange={(e) => setTask(i, { expected_solution_points: e.target.value ? e.target.value.split('\n') : [] })} />
          </fieldset>
        ))}
        <JobProgress job={job} label="Rewriting the task…" />
        {draft && <button type="button" disabled={closed || tasks.length >= 20} className={`${SECONDARY} self-start`} onClick={() => setTasks((all) => [...all, { title: '', prompt: '' }])}><Plus className="w-4 h-4" /> Task</button>}
      </div>
      <fieldset disabled={closed} className="flex flex-col gap-3">
        <label className={LABEL} htmlFor={`m-${id}`}>Model answer (learners never see this)</label>
        <textarea id={`m-${id}`} rows={3} className={INPUT} value={form.answer} onChange={(e) => setForm({ ...form, answer: e.target.value })} />
        <h4 className="font-label text-label-md text-on-surface">Marking scheme · {criteria.reduce((sum, c) => sum + (Number(c.max) || 0), 0)} marks</h4>
        {criteria.map((c, i) => (
          <div key={i} className="grid grid-cols-12 gap-2">
            <input aria-label={`Criterion ${i + 1} name`} className={`${INPUT} col-span-12 sm:col-span-4`} value={c.name} onChange={(e) => setCriterion(i, { name: e.target.value })} />
            <input aria-label={`Criterion ${i + 1} description`} className={`${INPUT} col-span-7 sm:col-span-5`} value={c.description} onChange={(e) => setCriterion(i, { description: e.target.value })} />
            <input aria-label={`Criterion ${i + 1} marks`} type="number" min={0.5} max={1000} step={0.5} className={`${INPUT} col-span-3 sm:col-span-2`} value={c.max} onChange={(e) => setCriterion(i, { max: e.target.value })} />
            <button type="button" aria-label={`Remove criterion ${i + 1}`} disabled={criteria.length === 1} className="col-span-2 sm:col-span-1 text-error flex items-center justify-center cursor-pointer disabled:opacity-40" onClick={() => setCriteria((all) => all.filter((_, k) => k !== i))}><Trash2 className="w-4 h-4" /></button>
          </div>
        ))}
        {draft && <button type="button" className={`${SECONDARY} self-start`} onClick={() => setCriteria((all) => [...all, { name: '', description: '', max: '10' }])}><Plus className="w-4 h-4" /> Criterion</button>}
      </fieldset>
      <div className="flex flex-col gap-1 max-w-xs">
        <label className={LABEL} htmlFor={`d-${id}`}>Due (empty: no due date)</label>
        <input id={`d-${id}`} type="datetime-local" disabled={busy} className={INPUT} value={form.due} onChange={(e) => setForm({ ...form, due: e.target.value })} />
      </div>
      {error && <Alert>{error}</Alert>}
      <div className="flex flex-wrap justify-end gap-2">
        <button type="button" disabled={busy} className={DANGER} onClick={() => window.confirm(`Delete "${data.title}"?`) && void run(() => api.delete(`/assignments/${id}`), 'Assignment deleted.')}>Delete</button>
        {!draft && <button type="button" disabled={busy} className={SECONDARY} onClick={() => void run(async () => { await api.post(`/assignments/${id}/unpublish`); await reload(); }, 'Assignment is a draft again.')}>Unpublish</button>}
        <button type="button" disabled={busy || job.running} className={SECONDARY} onClick={() => void run(save, 'Saved.')}><Save className="w-4 h-4" /> Save</button>
        {draft && <button type="button" disabled={busy || job.running} className={PRIMARY} onClick={() => void run(publish, 'Assignment published to learners.')}><CheckCircle2 className="w-4 h-4" /> Publish</button>}
      </div>
    </div>
  );
}

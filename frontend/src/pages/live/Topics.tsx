import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowDown, ArrowUp, Plus } from 'lucide-react';
import { CourseLayout } from '@/layouts/CourseLayout';
import { useAppData } from '@/context/AppDataContext';
import { useLive } from '@/context/LiveContext';
import { useToast } from '@/context/ToastContext';
import { api, errorText } from '@/services/apiClient';
import { CARD, EMPTY, INPUT, LABEL, PAGE, PRIMARY, SUBTLE } from './ui';

export function LiveTopics() {
  const { id = '' } = useParams();
  const { orgTopics } = useAppData();
  const { reload } = useLive();
  const { showToast } = useToast();
  const topics = orgTopics.filter((t) => t.courseId === id);
  const [title, setTitle] = useState('');
  const [editing, setEditing] = useState<{ id: string; title: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const act = async (action: () => Promise<unknown>): Promise<boolean> => {
    if (busy) return false;
    setBusy(true);
    try {
      await action();
      return true;
    } catch (err) {
      showToast(errorText(err), 'error');
      return false;
    } finally {
      await reload();
      setBusy(false);
    }
  };

  const add = async (e: React.FormEvent) => {
    e.preventDefault();
    if (title.trim() && (await act(() => api.post(`/courses/${id}/topics`, { title: title.trim() })))) setTitle('');
  };

  const rename = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing?.title.trim()) return;
    if (await act(() => api.patch(`/topics/${editing.id}`, { title: editing.title.trim() }))) setEditing(null);
  };

  const move = (index: number, by: 1 | -1) =>
    void act(() => api.patch(`/topics/${topics[index].id}`, { position: topics[index + by].order }));

  const iconButton =
    'p-1.5 rounded border border-outline-variant text-on-surface-variant hover:text-primary hover:border-primary cursor-pointer disabled:opacity-40';

  return (
    <CourseLayout>
      <div className={PAGE}>
        <form onSubmit={add} className={`${CARD} flex flex-wrap items-end gap-3`}>
          <div className="flex-1 min-w-[220px] flex flex-col gap-1">
            <label htmlFor="topic-title" className={LABEL}>New topic</label>
            <input id="topic-title" className={INPUT} required maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} placeholder="e.g., Loops and conditions" />
          </div>
          <button type="submit" disabled={busy} className={PRIMARY}><Plus className="w-4 h-4" /> Add topic</button>
        </form>

        {topics.length === 0 ? (
          <div className={EMPTY}>No topics yet. Quizzes and assignments are generated from topics, so add at least one.</div>
        ) : (
          <ol className="flex flex-col gap-3" aria-label="Topics in order">
            {topics.map((t, i) => (
              <li key={t.id} className={`${CARD} !py-3.5 flex flex-wrap items-center gap-3`}>
                <span className="px-2 py-0.5 rounded bg-primary-container text-on-primary-container font-mono text-[11px]">{i + 1}</span>
                {editing?.id === t.id ? (
                  <form onSubmit={rename} className="flex-1 min-w-[200px] flex gap-2">
                    <input aria-label="Topic name" autoFocus required maxLength={200} className={INPUT} value={editing.title} onChange={(e) => setEditing({ id: t.id, title: e.target.value })} />
                    <button type="submit" className="font-label text-label-sm text-primary cursor-pointer">Save</button>
                    <button type="button" onClick={() => setEditing(null)} className="font-label text-label-sm text-on-surface-variant cursor-pointer">Cancel</button>
                  </form>
                ) : (
                  <div className="flex-1 min-w-[160px]">
                    <p className="font-title text-title-md text-on-surface">{t.title}</p>
                    <p className={SUBTLE}>{t.docsCount} documents · {t.questionsCount} questions</p>
                  </div>
                )}
                <div className="flex items-center gap-2">
                  <button type="button" className={iconButton} disabled={busy || i === 0} aria-label={`Move ${t.title} up`} onClick={() => move(i, -1)}><ArrowUp className="w-4 h-4" /></button>
                  <button type="button" className={iconButton} disabled={busy || i === topics.length - 1} aria-label={`Move ${t.title} down`} onClick={() => move(i, 1)}><ArrowDown className="w-4 h-4" /></button>
                  <button type="button" className="font-label text-label-sm text-primary hover:underline cursor-pointer px-1" onClick={() => setEditing({ id: t.id, title: t.title })}>Rename</button>
                  <button type="button" disabled={busy} className="font-label text-label-sm text-error hover:underline cursor-pointer px-1"
                    onClick={() => window.confirm(`Remove the topic "${t.title}"? Its questions and documents stay.`) && void act(() => api.delete(`/topics/${t.id}`))}>
                    Remove
                  </button>
                  <Link to={`/courses/${id}/quizzes/new?topic=${t.id}`} className="font-label text-label-sm text-primary hover:underline px-1">Generate Quiz</Link>
                </div>
              </li>
            ))}
          </ol>
        )}
      </div>
    </CourseLayout>
  );
}

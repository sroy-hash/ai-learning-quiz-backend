import { X } from 'lucide-react';
import { Loading, LoadError } from '@/components/common/States';
import { useLoad } from '@/hooks/useLoad';
import { api } from '@/services/apiClient';
import { formatDateTime } from '@/services/format';
import { CARD, SUBTLE } from './ui';

interface Data {
  attempts: { id: string; quiz_title: string; status: string; submitted_at: string | null; score: number | null; max_score: number | null }[];
  topics: { topic_id: string; title: string; answered: number; correct: number }[];
}

/** One learner's scores over time and weakest topics first, for the trainer of the course. */
export function LearnerProgress({ courseId, learner, onClose }: { courseId: string; learner: { id: string; name: string }; onClose: () => void }) {
  const { data, error, reload } = useLoad(`${courseId}/${learner.id}`, () => api.get<Data>(`/analytics/courses/${courseId}/learners/${learner.id}`));
  if (error && !data) return <LoadError message={error} onRetry={() => void reload()} />;
  if (!data) return <Loading />;
  const topics = data.topics.map((t) => ({ ...t, percent: Math.round((t.correct / t.answered) * 100) })).sort((a, b) => a.percent - b.percent);
  const done = data.attempts.filter((a) => a.status === 'submitted' && a.max_score);

  return (
    <section aria-label={`Progress of ${learner.name}`} className={`${CARD} flex flex-col gap-4`}>
      <div className="flex items-center justify-between gap-3">
        <h2 className="font-title text-title-md text-on-surface">Progress of {learner.name}</h2>
        <button type="button" aria-label="Close" onClick={onClose} className="p-1 cursor-pointer text-on-surface-variant hover:text-on-surface"><X className="w-4 h-4" /></button>
      </div>
      {!done.length ? <p className={SUBTLE}>No finished quiz yet. Results appear here after the first one.</p> : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div className="flex flex-col gap-3">
            <h3 className="font-label text-label-md text-on-surface">Topics, weakest first</h3>
            {topics.map((t) => (
              <div key={t.topic_id} className="flex flex-col gap-1">
                <p className="flex justify-between font-body text-body-sm"><span>{t.title}</span><span className="tabular-nums">{t.correct} of {t.answered} · {t.percent}%</span></p>
                <div className="h-2 rounded-full bg-surface-container overflow-hidden"><div className={`h-full ${t.percent < 70 ? 'bg-warning' : 'bg-success'}`} style={{ width: `${t.percent}%` }} /></div>
              </div>
            ))}
            {!topics.length && <p className={SUBTLE}>The questions of these quizzes have no topic.</p>}
          </div>
          <div className="flex flex-col gap-2">
            <h3 className="font-label text-label-md text-on-surface">Quizzes</h3>
            <ul className="divide-y divide-outline-variant">
              {done.map((a) => (
                <li key={a.id} className="py-2 flex justify-between gap-3 font-body text-body-sm">
                  <span>{a.quiz_title}<span className={`block ${SUBTLE}`}>{a.submitted_at && formatDateTime(a.submitted_at)}</span></span>
                  <span className="tabular-nums">{Math.round((Number(a.score) / Number(a.max_score)) * 100)}%</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </section>
  );
}

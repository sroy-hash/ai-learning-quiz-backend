import { LoadError } from '@/components/common/States';
import { useLoad } from '@/hooks/useLoad';
import { api } from '@/services/apiClient';
import { CARD, LABEL, SUBTLE } from './ui';

interface Stats {
  submitted_attempts: number;
  open_attempts: number;
  average_percent: number | null;
  median_percent: number | null;
  lowest_percent: number | null;
  highest_percent: number | null;
  distribution: number[];
  questions: {
    question_id: string; position: number; text: string; accuracy: number; attempts: number; answered: number;
    most_common_wrong_answer: { text: string; count: number } | null;
  }[];
}

const BANDS = ['0–19%', '20–39%', '40–59%', '60–79%', '80–100%'];

/** What the whole group did, hardest question first. `submitted` changes when a new result arrives. */
export function QuizStats({ quizId, submitted }: { quizId: string; submitted: number }) {
  const { data, error, reload } = useLoad(`${quizId}:${submitted}`, () => api.get<Stats>(`/analytics/quizzes/${quizId}`));

  if (error && !data) return <LoadError message={error} onRetry={() => void reload()} />;
  if (!data || (data.submitted_attempts === 0 && data.open_attempts === 0)) return null;
  const most = Math.max(1, ...data.distribution);
  const numbers: [string, string][] = [
    ['Median', data.median_percent], ['Lowest', data.lowest_percent], ['Highest', data.highest_percent],
  ].map(([label, value]) => [String(label), value === null ? '—' : `${Math.round(Number(value))}%`]);

  return (
    <>
      <section className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className={`${CARD} grid grid-cols-2 gap-4`}>
          {[...numbers, ['Still working on it', String(data.open_attempts)]].map(([label, value]) => (
            <div key={label}>
              <span className={LABEL}>{label}</span>
              <p className="font-display text-headline-sm text-on-surface tabular-nums">{value}</p>
            </div>
          ))}
        </div>
        <div className={`${CARD} flex flex-col gap-2`}>
          <h2 className="font-title text-title-md text-on-surface">Scores</h2>
          {data.distribution.map((count, i) => (
            <div key={BANDS[i]} className="grid grid-cols-[72px_1fr_24px] items-center gap-3 font-body text-body-sm text-on-surface-variant">
              <span>{BANDS[i]}</span>
              <span className="h-2.5 rounded-full bg-surface-container overflow-hidden" aria-hidden="true"><span className="block h-full rounded-full bg-primary" style={{ width: `${(count / most) * 100}%` }} /></span>
              <span className="text-on-surface tabular-nums text-right">{count}</span>
            </div>
          ))}
        </div>
      </section>
      {data.submitted_attempts > 0 && (
        <section aria-label="Questions, hardest first" className={`${CARD} flex flex-col gap-1`}>
          <h2 className="font-title text-title-md text-on-surface">Questions, hardest first</h2>
          <ul className="divide-y divide-outline-variant">
            {data.questions.map((q) => (
              <li key={q.question_id} className="py-3 flex items-start justify-between gap-4">
                <div className="min-w-0">
                  <p className="font-body text-body-md text-on-surface">{q.position}. {q.text}</p>
                  <p className={SUBTLE}>
                    {q.answered < q.attempts && `${q.attempts - q.answered} of ${q.attempts} did not answer. `}
                    {q.most_common_wrong_answer && `Most common wrong answer: “${q.most_common_wrong_answer.text}” (${q.most_common_wrong_answer.count}×)`}
                  </p>
                </div>
                <span className={`font-label text-label-md tabular-nums shrink-0 ${q.accuracy >= 0.7 ? 'text-success' : 'text-error'}`}>{Math.round(q.accuracy * 100)}% correct</span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}

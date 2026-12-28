import { Link, useParams } from 'react-router-dom';
import { CheckCircle2, Sparkles, XCircle } from 'lucide-react';
import { Loading, LoadError } from '@/components/common/States';
import { useAppData } from '@/context/AppDataContext';
import { useAuth } from '@/context/AuthContext';
import { useLoad } from '@/hooks/useLoad';
import { api } from '@/services/apiClient';
import { formatDateTime, formatDuration } from '@/services/format';
import { CARD, GOOD, HEADING, PRIMARY, SECONDARY, SUBTLE, WAIT } from './ui';

interface Result {
  id: string; quiz_id: string; quiz_title: string; status: string; started_at: string; submitted_at: string | null;
  score: number | null; max_score: number | null; is_late: boolean;
  questions: {
    id: string; type: 'mcq' | 'fill_blank'; text: string; options: string[] | null;
    answer: { selected_index?: number; text?: string } | null; is_correct: boolean | null;
    correct_index: number | null; accepted_answers: string[] | null; explanation: string | null;
  }[];
}

export function LiveQuizResult() {
  const { id = '' } = useParams();
  const { orgQuizzes, orgAttempts } = useAppData();
  const { effectiveRole } = useAuth();
  const { data: result, error, reload } = useLoad(id, () => api.get<Result>(`/attempts/${id}`));

  if (error && !result) return <LoadError message={error} onRetry={() => void reload()} />;
  if (!result) return <Loading />;
  const isLearner = effectiveRole === 'learner';
  if (result.status !== 'submitted') {
    return (
      <div className="max-w-xl mx-auto py-16 px-4 text-center flex flex-col items-center gap-3">
        <h1 className={HEADING}>This quiz is not finished yet</h1>
        {isLearner && <Link className={PRIMARY} to={`/quizzes/${result.quiz_id}/take`}>Continue</Link>}
      </div>
    );
  }

  const percent = result.max_score ? Math.round(((result.score ?? 0) / result.max_score) * 100) : 0;
  const passed = percent >= 70;
  const courseId = orgQuizzes.find((q) => q.id === result.quiz_id)?.courseId;
  const learner = orgAttempts.find((a) => a.id === id)?.userName;

  return (
    <div className="ml-enter max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-6 md:py-8 flex flex-col gap-6">
      <section className={`${CARD} !p-6 flex flex-wrap items-center justify-between gap-6`}>
        <div className="flex flex-col gap-1.5">
          <div className="flex gap-2">
            <span className={passed ? GOOD : WAIT}>{passed ? 'Passed' : 'Needs Review'}</span>
            {result.is_late && <span className={WAIT}>Late</span>}
          </div>
          <h1 className={HEADING}>{result.quiz_title}</h1>
          <p className={SUBTLE}>
            {!isLearner && learner ? `${learner} · ` : ''}Completed {formatDateTime(result.submitted_at)} in {formatDuration(result.started_at, result.submitted_at!)}
          </p>
        </div>
        <div className="text-center">
          <p className={`font-display text-display-lg tabular-nums ${passed ? 'text-success' : 'text-warning'}`}>{percent}%</p>
          <p className="font-label text-label-sm text-on-surface-variant">{result.score} / {result.max_score} points</p>
        </div>
      </section>

      <div className="flex flex-wrap gap-3">
        {isLearner ? (
          <>
            {courseId && <Link to={`/courses/${courseId}/tutor`} className={PRIMARY}><Sparkles className="w-4 h-4" /> Review with AI Tutor</Link>}
            <Link to="/progress" className={SECONDARY}>View Progress</Link>
          </>
        ) : (
          <Link to={`/quizzes/${result.quiz_id}/results`} className={SECONDARY}>All results of this quiz</Link>
        )}
      </div>

      <section className="flex flex-col gap-4">
        <h2 className="font-headline text-headline-sm text-on-surface">Question-by-Question Review</h2>
        {result.questions.map((q, i) => {
          const given = q.answer?.selected_index !== undefined ? q.options?.[q.answer.selected_index] : q.answer?.text;
          const right = q.type === 'mcq' ? q.options?.[q.correct_index ?? -1] : q.accepted_answers?.join(' or ');
          return (
            <article key={q.id} className={`bg-surface-container-lowest border rounded-md p-5 flex flex-col gap-2.5 ${q.is_correct ? 'border-success/50' : 'border-error/50'}`}>
              <div className="flex items-start justify-between gap-3">
                <span className="font-label text-label-sm text-on-surface-variant">Q{i + 1}</span>
                <span className={`inline-flex items-center gap-1 font-label text-label-sm ${q.is_correct ? 'text-success' : 'text-error'}`}>
                  {q.is_correct ? <CheckCircle2 className="w-4 h-4" /> : <XCircle className="w-4 h-4" />}
                  {q.is_correct ? 'Correct' : 'Incorrect'}
                </span>
              </div>
              <p className="font-title text-title-md text-on-surface whitespace-pre-wrap">{q.text}</p>
              <p className="font-body text-body-sm">
                <strong className="text-on-surface-variant">Answer given:</strong>{' '}
                <span className={q.is_correct ? 'text-success' : 'text-error'}>{given || 'None'}</span>
              </p>
              {!q.is_correct && (
                <p className="font-body text-body-sm">
                  <strong className="text-on-surface-variant">Correct answer:</strong> <span className="text-success">{right}</span>
                </p>
              )}
              {q.explanation && <p className="rounded bg-surface-container-low p-3 font-body text-body-sm text-on-surface">{q.explanation}</p>}
            </article>
          );
        })}
      </section>
    </div>
  );
}

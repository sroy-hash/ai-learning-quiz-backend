import { LIVE } from '@/config';
import { Link, useParams } from 'react-router-dom';
import { useAppData } from '@/context/AppDataContext';
import { questionCount } from '@/services/format';
import { useToast } from '@/context/ToastContext';
import { QuizStats } from '@/pages/live/QuizStats';

export function QuizResults() {
  const { id } = useParams();
  const { orgQuizzes, orgAttempts, isReadOnly } = useAppData();
  const { showToast } = useToast();

  const quiz = orgQuizzes.find((q) => q.id === id);
  const attempts = orgAttempts.filter((a) => a.quizId === id);

  if (!quiz) {
    return (
      <div className="max-w-xl mx-auto py-16 px-4 text-center flex flex-col gap-3">
        <h1 className="font-headline text-headline-md text-on-surface">Quiz not found</h1>
        <Link to="/quizzes" className="font-label text-primary hover:underline">Back to Quizzes</Link>
      </div>
    );
  }

  const avg =
    attempts.length > 0
      ? Math.round(attempts.reduce((s, a) => s + a.scorePercent, 0) / attempts.length)
      : 0;
  const passCount = attempts.filter((a) => a.scorePercent >= 70).length;
  const passRate = attempts.length > 0 ? Math.round((passCount / attempts.length) * 100) : 0;

  return (
    <div className="meridian-enter max-w-[1400px] mx-auto px-4 sm:px-6 lg:px-8 py-6 md:py-8 flex flex-col gap-6">
      <section className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <span className="font-label text-label-sm text-secondary">Trainer Quiz Analytics</span>
          <h1 className="font-headline text-headline-md md:text-headline-lg text-on-surface mt-0.5">
            {quiz.title}
          </h1>
          <p className="font-body text-body-sm text-on-surface-variant">
            {questionCount(quiz)} questions · {quiz.difficulty} · Due {quiz.dueDate}
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <Link
            to={`/quizzes/${quiz.id}/edit`}
            className="px-4 py-2 rounded border border-outline-variant font-label text-label-md text-on-surface hover:border-primary"
          >
            Edit Quiz
          </Link>
          {/* The backend has no reminders yet. */}
          {!LIVE && <button
            type="button"
            disabled={isReadOnly}
            onClick={() => showToast('Reminder sent to pending learners.', 'success')}
            className="px-4 py-2 rounded bg-primary text-on-primary font-label text-label-md hover:bg-on-primary-container cursor-pointer"
          >
            Remind Pending
          </button>}
        </div>
      </section>

      <section className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="bg-surface-container-lowest border border-outline-variant rounded-md p-5">
          <span className="font-label text-label-md text-on-surface-variant">Submissions</span>
          <p className="font-display text-headline-lg text-on-surface tabular-nums mt-1">{attempts.length}</p>
        </div>
        <div className="bg-surface-container-lowest border border-outline-variant rounded-md p-5">
          <span className="font-label text-label-md text-on-surface-variant">Cohort Average</span>
          <p className="font-display text-headline-lg text-primary tabular-nums mt-1">{attempts.length ? `${avg}%` : '—'}</p>
        </div>
        <div className="bg-surface-container-lowest border border-outline-variant rounded-md p-5">
          <span className="font-label text-label-md text-on-surface-variant">Pass Rate (≥70%)</span>
          <p className="font-display text-headline-lg text-success tabular-nums mt-1">{attempts.length ? `${passRate}%` : '—'}</p>
        </div>
      </section>

      <section className="bg-surface-container-lowest border border-outline-variant rounded-md overflow-hidden shadow-sm">
        <div className="px-5 py-4 border-b border-outline-variant">
          <h2 className="font-title text-title-md text-on-surface">Learner Attempts</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[600px] text-left border-collapse">
            <thead>
              <tr className="bg-surface-container-low border-b border-outline-variant font-label text-label-sm text-on-surface-variant">
                <th className="px-5 py-3">Learner</th>
                <th className="px-5 py-3">Score</th>
                <th className="px-5 py-3">Correct</th>
                <th className="px-5 py-3">Duration</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3">Completed</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-outline-variant">
              {attempts.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-5 py-10 text-center font-body text-body-md text-on-surface-variant">
                    No learner attempts submitted yet. Once a learner completes this quiz, results appear here automatically.
                  </td>
                </tr>
              ) : (
                attempts.map((a) => (
                  <tr key={a.id} className="hover:bg-surface-container-low/40">
                    <td className="px-5 py-3.5 font-label text-label-md text-on-surface">{LIVE ? <Link to={`/attempts/${a.id}`} className="text-primary hover:underline">{a.userName}</Link> : a.userName}</td>
                    <td className="px-5 py-3.5 font-display text-title-md tabular-nums">
                      <span className={a.scorePercent >= 70 ? 'text-success' : 'text-error'}>{a.scorePercent}%</span>
                    </td>
                    <td className="px-5 py-3.5 font-body text-body-sm tabular-nums">{a.correctCount} / {a.totalCount}</td>
                    <td className="px-5 py-3.5 font-mono text-mono-sm text-on-surface-variant">{a.duration}</td>
                    <td className="px-5 py-3.5">
                      <span
                        className={`px-2 py-0.5 rounded-full font-label text-[11px] ${
                          a.status === 'Passed'
                            ? 'bg-success-container text-on-success-container'
                            : 'bg-warning-container text-on-warning-container'
                        }`}
                      >
                        {a.status}
                      </span>
                    </td>
                    <td className="px-5 py-3.5 font-body text-body-sm text-on-surface-variant">{a.completedAt}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>
      {LIVE && <QuizStats quizId={quiz.id} submitted={attempts.length} />}
    </div>
  );
}

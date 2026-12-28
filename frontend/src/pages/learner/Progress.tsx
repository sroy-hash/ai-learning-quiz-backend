import { Link } from 'react-router-dom';
import { CheckCircle2, Play, Sparkles, TrendingDown } from 'lucide-react';
import { useAppData } from '@/context/AppDataContext';
import { useAuth } from '@/context/AuthContext';

export function Progress() {
  const { orgAttempts, orgWeakTopics, orgStrongTopics } = useAppData();
  const { currentUser } = useAuth();
  const myAttempts = orgAttempts.filter((a) => a.userId === currentUser?.id);
  const overallAvg =
    myAttempts.length > 0
      ? Math.round(myAttempts.reduce((s, a) => s + a.scorePercent, 0) / myAttempts.length)
      : 0;

  return (
    <div className="ml-enter max-w-[1400px] mx-auto px-4 sm:px-6 lg:px-8 py-6 md:py-8 flex flex-col gap-6">
      <section className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-headline text-headline-md md:text-headline-lg text-on-surface">
            Weak Topics &amp; Progress
          </h1>
          <p className="font-body text-body-md text-on-surface-variant">
            Pinpoint knowledge gaps automatically derived from your quiz attempts and focus your review.
          </p>
        </div>
        <div className="rounded-md border border-outline-variant bg-surface-container-lowest px-5 py-3 text-right">
          <span className="font-label text-[11px] text-on-surface-variant uppercase">Overall Quiz Avg</span>
          <p className="font-display text-headline-md text-primary tabular-nums">{myAttempts.length ? `${overallAvg}%` : '—'}</p>
        </div>
      </section>

      <section className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-7 flex flex-col gap-4">
          <div className="flex items-center gap-2">
            <TrendingDown className="w-5 h-5 text-warning" />
            <h2 className="font-headline text-headline-sm text-on-surface">Topics Needing Attention</h2>
          </div>
          {orgWeakTopics.length === 0 ? (
            <div className="bg-surface-container-lowest border border-outline-variant rounded-md p-8 text-center font-body text-body-sm text-on-surface-variant">
              No weak topics recorded in this organisation yet.
            </div>
          ) : (
            orgWeakTopics.map((wt) => (
            <article
              key={wt.id}
              className="bg-surface-container-lowest border border-outline-variant rounded-md p-5 flex flex-col gap-3"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="font-title text-title-md text-on-surface">{wt.name}</h3>
                  <p className="font-body text-body-sm text-on-surface-variant">{wt.missedCount} missed question(s)</p>
                </div>
                <span
                  className={`px-2.5 py-0.5 rounded-full font-mono text-label-sm tabular-nums ${
                    wt.severity === 'error'
                      ? 'bg-error-container text-on-error-container'
                      : 'bg-warning-container text-on-warning-container'
                  }`}
                >
                  {wt.mastery}% mastery
                </span>
              </div>
              <div className="h-2.5 rounded-full bg-surface-container overflow-hidden">
                <div
                  className={`h-full rounded-full ml-progress-fill ${wt.severity === 'error' ? 'bg-error' : 'bg-warning'}`}
                  style={{ width: `${wt.mastery}%` }}
                />
              </div>
              <p className="font-body text-body-sm text-on-surface-variant">{wt.description}</p>
              <div className="flex flex-wrap gap-2 pt-1">
                <Link
                  to={`/courses/${wt.courseId}/tutor`}
                  state={{ prompt: `Help me master "${wt.name}" with a concise explanation and 2 practice questions.` }}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded border border-secondary/50 bg-secondary-container/50 text-on-secondary-container font-label text-label-sm hover:bg-secondary hover:text-on-secondary"
                >
                  <Sparkles className="w-3.5 h-3.5" /> Ask AI Tutor
                </Link>
                <Link
                  to="/quizzes"
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-primary text-on-primary font-label text-label-sm hover:bg-on-primary-container"
                >
                  <Play className="w-3.5 h-3.5 fill-current" /> Practice Quiz
                </Link>
              </div>
            </article>
          ))
          )}
        </div>

        <div className="lg:col-span-5 flex flex-col gap-5">
          <div className="bg-surface-container-lowest border border-outline-variant rounded-md p-5 flex flex-col gap-4">
            <div className="flex items-center gap-2">
              <CheckCircle2 className="w-5 h-5 text-success" />
              <h2 className="font-title text-title-md text-on-surface">Strong Topics</h2>
            </div>
            <div className="flex flex-col gap-3">
              {orgStrongTopics.length === 0 ? (
                <p className="font-body text-body-sm text-on-surface-variant">No topic mastery records yet.</p>
              ) : (
                orgStrongTopics.map((st) => (
                  <div key={st.id} className="flex flex-col gap-1">
                    <div className="flex items-center justify-between text-body-sm">
                      <span className="font-label text-on-surface">{st.name}</span>
                      <span className="font-mono text-success tabular-nums">{st.mastery}%</span>
                    </div>
                    <div className="h-2 rounded-full bg-surface-container overflow-hidden">
                      <div className="h-full bg-success rounded-full" style={{ width: `${st.mastery}%` }} />
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>

          <div className="bg-surface-container-lowest border border-outline-variant rounded-md p-5 flex flex-col gap-3">
            <h2 className="font-title text-title-md text-on-surface">Recent Attempts</h2>
            {myAttempts.length === 0 ? (
              <p className="font-body text-body-sm text-on-surface-variant">No quiz attempts logged yet.</p>
            ) : (
              <ul className="divide-y divide-outline-variant">
                {myAttempts.slice(0, 6).map((a) => (
                  <li key={a.id} className="py-2.5 flex items-center justify-between gap-2">
                    <div className="min-w-0">
                      <Link to={`/attempts/${a.id}`} className="font-label text-label-sm text-primary hover:underline truncate block">
                        {a.quizTitle}
                      </Link>
                      <span className="font-body text-[11px] text-on-surface-variant">{a.completedAt}</span>
                    </div>
                    <span className={`font-display text-title-md tabular-nums ${a.scorePercent >= 70 ? 'text-success' : 'text-error'}`}>
                      {a.scorePercent}%
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </section>
    </div>
  );
}

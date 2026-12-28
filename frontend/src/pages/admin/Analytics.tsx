import { useAppData } from '@/context/AppDataContext';
import { computeNormalizedAverageQuizScore } from '@/services/platformService';

export function Analytics() {
  const { activeOrg, orgCourses, orgAttempts } = useAppData();
  const orgAvg = computeNormalizedAverageQuizScore(orgAttempts);

  return (
    <div className="meridian-enter max-w-[1400px] mx-auto px-4 sm:px-6 lg:px-8 py-6 md:py-8 flex flex-col gap-6">
      <section className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <span className="font-label text-label-sm text-secondary uppercase tracking-wider">
            {activeOrg?.name ?? 'Organisation'}
          </span>
          <h1 className="font-headline text-headline-md md:text-headline-lg text-on-surface">
            Organisation Analytics
          </h1>
          <p className="font-body text-body-md text-on-surface-variant">
            Score distributions, course completion rates, and engagement metrics.
          </p>
        </div>
        <div className="rounded-md border border-outline-variant bg-surface-container-lowest px-5 py-3 text-right">
          <span className="font-label text-[11px] uppercase text-on-surface-variant">
            Average Quiz Score
          </span>
          <p className="font-display text-headline-md text-primary tabular-nums">
            {orgAvg !== null ? `${orgAvg}%` : '—'}
          </p>
        </div>
      </section>

      {orgCourses.length === 0 ? (
        <div className="bg-surface-container-lowest border border-outline-variant rounded-md p-10 text-center font-body text-body-md text-on-surface-variant">
          No analytics data available yet for this organisation.
        </div>
      ) : (
        <section className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <div className="bg-surface-container-lowest border border-outline-variant rounded-md p-5 flex flex-col gap-4">
            <h2 className="font-title text-title-md text-on-surface">Average Quiz Score by Course</h2>
            <div className="flex flex-col gap-3">
              {orgCourses.map((c) => {
                const courseAvg = computeNormalizedAverageQuizScore(
                  orgAttempts.filter((a) => a.courseId === c.id)
                );
                const pct = courseAvg ?? c.avgScore ?? 0;
                return (
                  <div key={c.id} className="flex flex-col gap-1">
                    <div className="flex items-center justify-between text-body-sm">
                      <span className="font-label text-on-surface">{c.title}</span>
                      <span className="font-mono text-primary tabular-nums">
                        {pct > 0 ? `${pct}%` : '—'}
                      </span>
                    </div>
                    <div className="h-2.5 rounded-full bg-surface-container overflow-hidden">
                      <div
                        className="h-full bg-primary rounded-full ml-progress-fill"
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="bg-surface-container-lowest border border-outline-variant rounded-md p-5 flex flex-col gap-4">
            <h2 className="font-title text-title-md text-on-surface">Enrolment Share</h2>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
              {orgCourses.map((c) => (
                <div
                  key={c.id}
                  className="rounded-md border border-outline-variant p-3.5 bg-surface-container-low/40"
                >
                  <p className="font-mono text-[11px] text-on-surface-variant">{c.code}</p>
                  <p className="font-display text-headline-md text-secondary tabular-nums mt-0.5">
                    {c.enrolledCount}
                  </p>
                  <p className="font-body text-body-sm text-on-surface truncate">{c.shortTitle}</p>
                </div>
              ))}
            </div>
          </div>
        </section>
      )}
    </div>
  );
}

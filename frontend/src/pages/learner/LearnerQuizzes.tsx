import { LIVE } from '@/config';
import { Link } from 'react-router-dom';
import { ArrowRight, CheckCircle2, Clock } from 'lucide-react';
import { useAppData } from '@/context/AppDataContext';
import { questionCount, timeLimit } from '@/services/format';
import { useAuth } from '@/context/AuthContext';

export function LearnerQuizzes() {
  const { orgQuizzes, orgCourses, orgAttempts } = useAppData();
  const { currentUser } = useAuth();
  const published = orgQuizzes.filter((q) => q.status === 'Published');
  const myAttempts = orgAttempts.filter((a) => a.userId === currentUser?.id);

  return (
    <div className="ml-enter max-w-[1400px] mx-auto px-4 sm:px-6 lg:px-8 py-6 md:py-8 flex flex-col gap-6">
      <header>
        <h1 className="font-headline text-headline-md md:text-headline-lg text-on-surface">Quizzes</h1>
        <p className="font-body text-body-md text-on-surface-variant">
          All published quizzes assigned to your cohort. Completing a quiz automatically updates your progress and notifies your trainer.
        </p>
      </header>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {published.map((q) => {
          const course = orgCourses.find((c) => c.id === q.courseId);
          const attempt = myAttempts.find((a) => a.quizId === q.id);

          return (
            <article
              key={q.id}
              className="ml-card-hover bg-surface-container-lowest border border-outline-variant rounded-md p-5 flex flex-col gap-3"
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <span className="font-mono text-[11px] text-secondary">{course?.title ?? q.courseId}</span>
                  <h2 className="font-title text-title-md text-on-surface mt-0.5">{q.title}</h2>
                </div>
                <span className="px-2 py-0.5 rounded-full bg-surface-container-low font-label text-[11px] text-on-surface">
                  {q.difficulty}
                </span>
              </div>
              <p className="font-body text-body-sm text-on-surface-variant flex-1">
                {q.description ?? `Covers ${q.topic}.`}
              </p>
              <div className="flex items-center gap-4 text-body-sm text-on-surface-variant">
                <span className="inline-flex items-center gap-1"><Clock className="w-3.5 h-3.5" /> {timeLimit(q)}</span>
                <span>{questionCount(q)} questions</span>
                <span>Due {q.dueDate}</span>
              </div>
              <div className="pt-3 border-t border-outline-variant flex items-center justify-between gap-2">
                {attempt ? (
                  <Link
                    to={`/attempts/${attempt.id}`}
                    className="inline-flex items-center gap-1 font-label text-label-sm text-success hover:underline"
                  >
                    <CheckCircle2 className="w-4 h-4" /> Last Score: {attempt.scorePercent}%
                  </Link>
                ) : (
                  <span className="font-body text-body-sm text-on-surface-variant">Not attempted yet</span>
                )}
                {/* The backend allows one attempt per quiz. */}
                {!(LIVE && attempt) && (
                  <Link
                    to={`/quizzes/${q.id}/take`}
                    className="inline-flex items-center gap-1 px-4 py-1.5 rounded bg-primary text-on-primary font-label text-label-sm hover:bg-on-primary-container"
                  >
                    {attempt ? 'Retake Quiz' : q.openAttemptId ? 'Continue Quiz' : 'Take Quiz'}
                    <ArrowRight className="w-3.5 h-3.5" />
                  </Link>
                )}
              </div>
            </article>
          );
        })}
      </div>
    </div>
  );
}

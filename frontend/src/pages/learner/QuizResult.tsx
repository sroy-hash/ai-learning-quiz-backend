import { Link, useParams } from 'react-router-dom';
import { CheckCircle2, Sparkles, XCircle } from 'lucide-react';
import { useAppData } from '@/context/AppDataContext';

export function QuizResult() {
  const { id } = useParams();
  const { orgAttempts } = useAppData();
  const attempt = orgAttempts.find((a) => a.id === id);

  if (!attempt) {
    return (
      <div className="max-w-xl mx-auto py-16 px-4 text-center flex flex-col gap-3">
        <h1 className="font-headline text-headline-md text-on-surface">Quiz result not found in this organisation</h1>
        <Link to="/quizzes" className="font-label text-primary hover:underline">Back to Quizzes</Link>
      </div>
    );
  }

  return (
    <div className="ml-enter max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-6 md:py-8 flex flex-col gap-6">
      <section className="bg-surface-container-lowest border border-outline-variant rounded-md p-6 flex flex-wrap items-center justify-between gap-6 shadow-sm">
        <div className="flex flex-col gap-1.5">
          <span
            className={`self-start px-2.5 py-0.5 rounded-full font-label text-label-sm ${
              attempt.scorePercent >= 70
                ? 'bg-success-container text-on-success-container'
                : 'bg-warning-container text-on-warning-container'
            }`}
          >
            {attempt.status}
          </span>
          <h1 className="font-headline text-headline-md md:text-headline-lg text-on-surface">
            {attempt.quizTitle}
          </h1>
          <p className="font-body text-body-sm text-on-surface-variant">
            {attempt.courseTitle} · Completed {attempt.completedAt} in {attempt.duration}
          </p>
        </div>

        <div className="text-center">
          <p className={`font-display text-display-lg tabular-nums ${attempt.scorePercent >= 70 ? 'text-success' : 'text-warning'}`}>
            {attempt.scorePercent}%
          </p>
          <p className="font-label text-label-sm text-on-surface-variant">
            {attempt.correctCount} / {attempt.totalCount} correct
          </p>
        </div>
      </section>

      <div className="flex flex-wrap items-center gap-3">
        <Link
          to={`/quizzes/${attempt.quizId}/take`}
          className="px-4 py-2 rounded bg-primary text-on-primary font-label text-label-md hover:bg-on-primary-container"
        >
          Retake Quiz
        </Link>
        <Link
          to={`/courses/${attempt.courseId}/tutor`}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded border border-secondary/50 bg-secondary-container/50 text-on-secondary-container font-label text-label-md hover:bg-secondary hover:text-on-secondary"
        >
          <Sparkles className="w-4 h-4" />
          Review with AI Tutor
        </Link>
        <Link
          to="/progress"
          className="px-4 py-2 rounded border border-outline-variant font-label text-label-md text-on-surface hover:border-primary"
        >
          View Progress
        </Link>
      </div>

      {attempt.answers.length > 0 && (
        <section className="flex flex-col gap-4">
          <h2 className="font-headline text-headline-sm text-on-surface">Question-by-Question Review</h2>
          {attempt.answers.map((ans, idx) => (
            <article
              key={ans.questionId}
              className={`bg-surface-container-lowest border rounded-md p-5 flex flex-col gap-2.5 ${
                ans.isCorrect ? 'border-success/50' : 'border-error/50'
              }`}
            >
              <div className="flex items-start justify-between gap-3">
                <span className="font-label text-label-sm text-on-surface-variant">
                  Q{idx + 1} · {ans.topic}
                </span>
                {ans.isCorrect ? (
                  <span className="inline-flex items-center gap-1 font-label text-label-sm text-success">
                    <CheckCircle2 className="w-4 h-4" /> Correct
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 font-label text-label-sm text-error">
                    <XCircle className="w-4 h-4" /> Incorrect
                  </span>
                )}
              </div>
              <p className="font-title text-title-md text-on-surface">{ans.prompt}</p>
              <p className="font-body text-body-sm">
                <strong className="text-on-surface-variant">Your answer:</strong>{' '}
                <span className={ans.isCorrect ? 'text-success' : 'text-error'}>{ans.userAnswer}</span>
              </p>
              {!ans.isCorrect && (
                <p className="font-body text-body-sm">
                  <strong className="text-on-surface-variant">Correct answer:</strong>{' '}
                  <span className="text-success">{ans.correctAnswer}</span>
                </p>
              )}
              <p className="rounded bg-surface-container-low p-3 font-body text-body-sm text-on-surface">
                {ans.explanation}
              </p>
            </article>
          ))}
        </section>
      )}
    </div>
  );
}

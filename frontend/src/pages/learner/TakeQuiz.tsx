import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, ArrowRight, CheckCircle2, Clock } from 'lucide-react';
import { useAppData } from '@/context/AppDataContext';
import { useAuth } from '@/context/AuthContext';
import { useToast } from '@/context/ToastContext';

export function TakeQuiz() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { orgCourses, orgQuizzes, submitQuizAttempt, isReadOnly } = useAppData();
  const { currentUser } = useAuth();
  const { showToast } = useToast();

  const quiz = orgQuizzes.find((q) => q.id === id);
  const [currentIdx, setCurrentIdx] = useState(0);
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const [secondsElapsed, setSecondsElapsed] = useState(0);

  useEffect(() => {
    if (isReadOnly) return;
    const timer = window.setInterval(() => setSecondsElapsed((s) => s + 1), 1000);
    return () => window.clearInterval(timer);
  }, [isReadOnly]);

  if (!quiz) {
    return (
      <div className="max-w-xl mx-auto py-16 px-4 text-center flex flex-col gap-3">
        <h1 className="font-headline text-headline-md text-on-surface">Quiz not found in this organisation</h1>
        <Link to="/quizzes" className="font-label text-primary hover:underline">Back to Quizzes</Link>
      </div>
    );
  }

  const course = orgCourses.find((c) => c.id === quiz.courseId);
  const question = quiz.questions[currentIdx];
  const answeredCount = Object.keys(answers).length;
  const mins = Math.floor(secondsElapsed / 60);
  const secs = String(secondsElapsed % 60).padStart(2, '0');

  const handleSubmit = () => {
    if (isReadOnly) {
      showToast('Read-only View As mode: quiz submission is disabled.', 'warning');
      return;
    }
    const detailed = quiz.questions.map((q) => {
      const pickedIdx = answers[q.id];
      const isCorrect = pickedIdx === q.correctIndex;
      return {
        questionId: q.id,
        topic: q.topic,
        prompt: q.prompt,
        userAnswer: pickedIdx !== undefined ? q.options[pickedIdx] : 'Unanswered',
        correctAnswer: q.options[q.correctIndex],
        isCorrect,
        explanation: q.explanation,
      };
    });
    const correctCount = detailed.filter((d) => d.isCorrect).length;
    const unansweredCount = quiz.questions.length - answeredCount;
    const incorrectCount = quiz.questions.length - correctCount - unansweredCount;
    const scorePercent =
      quiz.questions.length > 0 ? Math.round((correctCount / quiz.questions.length) * 100) : 0;

    const attempt = submitQuizAttempt({
      quizId: quiz.id,
      quizTitle: quiz.title,
      courseId: quiz.courseId,
      courseTitle: course?.title ?? quiz.courseId,
      userId: currentUser?.id ?? 'u-learner',
      userName: currentUser?.name ?? 'Asha Kulkarni',
      scorePercent,
      correctCount,
      totalCount: quiz.questions.length,
      incorrectCount,
      unansweredCount,
      duration: `${mins}m ${secs}s`,
      completedAt: new Date().toLocaleDateString('en-US', { month: 'short', day: '2-digit', year: 'numeric' }),
      status: scorePercent >= 70 ? 'Passed' : 'Needs Review',
      answers: detailed,
    });

    if (!attempt) return;
    showToast(`Quiz submitted! Score: ${scorePercent}%`, scorePercent >= 70 ? 'success' : 'warning');
    navigate(`/attempts/${attempt.id}`, { replace: true });
  };

  return (
    <div className="ml-enter max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-6 md:py-8 flex flex-col gap-6">
      <header className="bg-surface-container-lowest border border-outline-variant rounded-md p-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <span className="font-label text-label-sm text-secondary">{course?.title ?? quiz.courseId}</span>
          <h1 className="font-headline text-headline-sm md:text-headline-md text-on-surface">{quiz.title}</h1>
        </div>
        <div className="flex items-center gap-3">
          <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-surface-container-low font-mono text-mono-sm text-on-surface tabular-nums">
            <Clock className="w-4 h-4 text-primary" />
            {mins}:{secs}
          </span>
          <span className="font-label text-label-sm text-on-surface-variant tabular-nums">
            {answeredCount} / {quiz.questions.length} answered
          </span>
        </div>
      </header>

      {/* Progress pills */}
      <div className="flex flex-wrap gap-2">
        {quiz.questions.map((q, idx) => {
          const isCurrent = idx === currentIdx;
          const isAnswered = answers[q.id] !== undefined;
          return (
            <button
              key={q.id}
              type="button"
              onClick={() => setCurrentIdx(idx)}
              className={`w-9 h-9 rounded font-label text-label-sm cursor-pointer ${
                isCurrent
                  ? 'bg-primary text-on-primary ring-2 ring-primary/30'
                  : isAnswered
                  ? 'bg-success-container text-on-success-container'
                  : 'bg-surface-container-lowest border border-outline-variant text-on-surface-variant'
              }`}
            >
              {idx + 1}
            </button>
          );
        })}
      </div>

      {question && (
        <section className="bg-surface-container-lowest border border-outline-variant rounded-md p-6 flex flex-col gap-5 shadow-sm">
          <div className="flex items-center justify-between gap-2">
            <span className="px-2.5 py-0.5 rounded-full bg-primary-container text-on-primary-container font-label text-label-sm">
              Question {currentIdx + 1} of {quiz.questions.length}
            </span>
            <span className="font-label text-label-sm text-secondary">{question.topic}</span>
          </div>

          <h2 className="font-headline text-headline-sm text-on-surface leading-snug">
            {question.prompt}
          </h2>

          <div className="flex flex-col gap-3">
            {question.options.map((opt, optIdx) => {
              const selected = answers[question.id] === optIdx;
              return (
                <button
                  key={optIdx}
                  type="button"
                  onClick={() => setAnswers((prev) => ({ ...prev, [question.id]: optIdx }))}
                  className={`w-full text-left rounded-md border p-4 flex items-start gap-3 cursor-pointer transition-colors ${
                    selected
                      ? 'border-primary bg-primary-container/50 text-on-surface'
                      : 'border-outline-variant bg-surface hover:border-primary/60'
                  }`}
                >
                  <span
                    className={`w-6 h-6 rounded-full border flex items-center justify-center font-label text-label-sm shrink-0 ${
                      selected
                        ? 'border-primary bg-primary text-on-primary'
                        : 'border-outline text-on-surface-variant'
                    }`}
                  >
                    {String.fromCharCode(65 + optIdx)}
                  </span>
                  <span className="font-body text-body-md text-on-surface">{opt}</span>
                </button>
              );
            })}
          </div>

          <div className="pt-4 border-t border-outline-variant flex flex-wrap items-center justify-between gap-3">
            <button
              type="button"
              disabled={currentIdx === 0}
              onClick={() => setCurrentIdx((i) => Math.max(0, i - 1))}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded border border-outline-variant font-label text-label-md text-on-surface cursor-pointer"
            >
              <ArrowLeft className="w-4 h-4" /> Previous
            </button>

            {currentIdx < quiz.questions.length - 1 ? (
              <button
                type="button"
                onClick={() => setCurrentIdx((i) => Math.min(quiz.questions.length - 1, i + 1))}
                className="inline-flex items-center gap-1.5 px-5 py-2 rounded bg-primary text-on-primary font-label text-label-md hover:bg-on-primary-container cursor-pointer"
              >
                Next <ArrowRight className="w-4 h-4" />
              </button>
            ) : (
              <button
                type="button"
                disabled={isReadOnly}
                onClick={handleSubmit}
                className="inline-flex items-center gap-1.5 px-6 py-2.5 rounded bg-success text-on-success font-label text-label-md hover:opacity-90 cursor-pointer"
              >
                <CheckCircle2 className="w-4 h-4" /> Submit Quiz
              </button>
            )}
          </div>
        </section>
      )}
    </div>
  );
}

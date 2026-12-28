import { LIVE } from '@/config';
import { Link, useParams } from 'react-router-dom';
import { CheckCircle2, Edit3, Plus, BarChart3, Trash2 } from 'lucide-react';
import { CourseLayout } from '@/layouts/CourseLayout';
import { useAppData } from '@/context/AppDataContext';
import { questionCount, timeLimit } from '@/services/format';

export function QuizList({ global = false }: { global?: boolean }) {
  const { id } = useParams();
  const { orgQuizzes, orgCourses, orgAttempts, publishQuiz, deleteQuiz, isReadOnly } = useAppData();
  const quizzes = global || !id ? orgQuizzes : orgQuizzes.filter((q) => q.courseId === id);

  const content = (
    <div className="meridian-enter max-w-[1400px] mx-auto px-4 sm:px-6 lg:px-8 py-6 flex flex-col gap-6">
      <section className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="font-headline text-headline-md text-on-surface">
            {global ? 'All Trainer Quizzes' : 'Course Quizzes'}
          </h2>
          <p className="font-body text-body-sm text-on-surface-variant">
            Review AI-generated drafts, publish quizzes to learners, and inspect cohort results.
          </p>
        </div>
        <Link
          to={id ? `/courses/${id}/quizzes/new` : LIVE ? '/courses' : '/courses/c1/quizzes/new'}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-md hover:bg-on-primary-container"
        >
          <Plus className="w-4 h-4" aria-hidden="true" />
          Generate Quiz
        </Link>
      </section>

      <section className="bg-surface-container-lowest border border-outline-variant rounded-md overflow-hidden shadow-sm">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] text-left border-collapse">
            <thead>
              <tr className="bg-surface-container-low border-b border-outline-variant font-label text-label-sm text-on-surface-variant">
                <th className="px-5 py-3">Quiz</th>
                {global && <th className="px-5 py-3">Course</th>}
                <th className="px-5 py-3">Difficulty</th>
                <th className="px-5 py-3">Questions</th>
                <th className="px-5 py-3">Attempts</th>
                <th className="px-5 py-3">Avg Score</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-outline-variant">
              {quizzes.length === 0 ? (
                <tr>
                  <td colSpan={global ? 8 : 7} className="px-5 py-10 text-center font-body text-body-md text-on-surface-variant">
                    No quizzes created for this course yet. Click &quot;Generate Quiz&quot; to draft one.
                  </td>
                </tr>
              ) : (
                quizzes.map((q) => {
                  const course = orgCourses.find((c) => c.id === q.courseId);
                  const attempts = orgAttempts.filter((a) => a.quizId === q.id);
                  const avg =
                    attempts.length > 0
                      ? Math.round(attempts.reduce((s, a) => s + a.scorePercent, 0) / attempts.length)
                      : null;

                  return (
                    <tr key={q.id} className="hover:bg-surface-container-low/40">
                      <td className="px-5 py-3.5">
                        <p className="font-label text-label-md text-on-surface">{q.title}</p>
                        <p className="font-body text-[11px] text-on-surface-variant">Due {q.dueDate} · {timeLimit(q)}</p>
                      </td>
                      {global && (
                        <td className="px-5 py-3.5 font-body text-body-sm text-on-surface-variant">
                          {course?.shortTitle ?? q.courseId}
                        </td>
                      )}
                      <td className="px-5 py-3.5 font-body text-body-sm text-on-surface">{q.difficulty}</td>
                      <td className="px-5 py-3.5 font-body text-body-sm tabular-nums">{questionCount(q)}</td>
                      <td className="px-5 py-3.5 font-body text-body-sm tabular-nums">{attempts.length}</td>
                      <td className="px-5 py-3.5 font-label text-label-md tabular-nums">
                        {avg !== null ? `${avg}%` : '—'}
                      </td>
                      <td className="px-5 py-3.5">
                        <span
                          className={`px-2 py-0.5 rounded-full font-label text-[11px] ${
                            q.status === 'Published'
                              ? 'bg-success-container text-on-success-container'
                              : 'bg-warning-container text-on-warning-container'
                          }`}
                        >
                          {q.status}
                        </span>
                      </td>
                      <td className="px-5 py-3.5 text-right">
                        <div className="inline-flex items-center gap-2">
                          {q.status === 'Draft' && (
                            <button
                              type="button"
                              disabled={isReadOnly}
                              onClick={() => publishQuiz(q.id)}
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-primary text-on-primary font-label text-label-sm hover:bg-on-primary-container cursor-pointer"
                            >
                              <CheckCircle2 className="w-3.5 h-3.5" /> Publish
                            </button>
                          )}
                          <Link
                            to={`/quizzes/${q.id}/edit`}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-outline-variant font-label text-label-sm text-on-surface hover:border-primary"
                          >
                            <Edit3 className="w-3.5 h-3.5" /> Edit
                          </Link>
                          <Link
                            to={`/quizzes/${q.id}/results`}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-outline-variant font-label text-label-sm text-primary hover:border-primary"
                          >
                            <BarChart3 className="w-3.5 h-3.5" /> Results
                          </Link>
                          <button
                            type="button"
                            disabled={isReadOnly}
                            onClick={() => (!LIVE || window.confirm(`Delete "${q.title}"?`)) && deleteQuiz(q.id)}
                            aria-label={`Delete ${q.title}`}
                            className="p-1.5 rounded text-error hover:bg-error-container cursor-pointer"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );

  return global || !id ? content : <CourseLayout>{content}</CourseLayout>;
}

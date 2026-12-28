import { Link } from 'react-router-dom';
import { Icon } from '@/components/common/Icon';
import { useAppData } from '@/context/AppDataContext';
import { questionCount, timeLimit } from '@/services/format';

export function AdminQuizzesHub() {
  const { orgQuizzes, orgCourses, orgAttempts } = useAppData();

  return (
    <div className="meridian-enter max-w-[1400px] mx-auto px-4 sm:px-6 lg:px-8 py-6 md:py-8 flex flex-col gap-6">
      <section className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-headline text-headline-md md:text-headline-lg text-on-surface">
            Quizzes Hub
          </h1>
          <p className="font-body text-body-md text-on-surface-variant">
            Organisation-wide overview of all published and draft assessments.
          </p>
        </div>
        <Link
          to="/courses"
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-md hover:bg-on-primary-container"
        >
          <Icon name="menu_book" className="text-[18px]" />
          Browse Courses
        </Link>
      </section>

      <section className="bg-surface-container-lowest border border-outline-variant rounded-md overflow-hidden shadow-sm">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[640px] text-left border-collapse">
            <thead>
              <tr className="bg-surface-container-low border-b border-outline-variant font-label text-label-sm text-on-surface-variant">
                <th className="px-5 py-3">Quiz</th>
                <th className="px-5 py-3">Course</th>
                <th className="px-5 py-3">Questions</th>
                <th className="px-5 py-3">Attempts</th>
                <th className="px-5 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-outline-variant">
              {orgQuizzes.length === 0 ? (
                <tr>
                  <td
                    colSpan={5}
                    className="px-5 py-10 text-center font-body text-body-md text-on-surface-variant"
                  >
                    No quizzes exist in this organisation yet.
                  </td>
                </tr>
              ) : (
                orgQuizzes.map((q) => {
                  const course = orgCourses.find((c) => c.id === q.courseId);
                  const attemptCount = orgAttempts.filter((a) => a.quizId === q.id).length;
                  return (
                    <tr key={q.id} className="hover:bg-surface-container-low/40">
                      <td className="px-5 py-3.5">
                        <p className="font-label text-label-md text-on-surface">{q.title}</p>
                        <p className="font-body text-[11px] text-on-surface-variant">
                          {q.difficulty} · {timeLimit(q)}
                        </p>
                      </td>
                      <td className="px-5 py-3.5 font-body text-body-sm text-on-surface-variant">
                        {course?.shortTitle ?? q.courseId}
                      </td>
                      <td className="px-5 py-3.5 font-body text-body-sm tabular-nums">
                        {questionCount(q)}
                      </td>
                      <td className="px-5 py-3.5 font-body text-body-sm tabular-nums">
                        {attemptCount}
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
}

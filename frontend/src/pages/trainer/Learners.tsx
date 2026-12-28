import { useState } from 'react';
import { useParams } from 'react-router-dom';
import { CourseLayout } from '@/layouts/CourseLayout';
import { Icon } from '@/components/common/Icon';
import { LIVE } from '@/config';
import { useAppData } from '@/context/AppDataContext';
import { LearnerProgress } from '@/pages/live/LearnerProgress';

export function Learners() {
  const { id = 'c1' } = useParams();
  const { orgCourses, orgMembers, orgAttempts, enrollLearnerInCourse, removeLearnerFromCourse, isReadOnly } = useAppData();
  const course = orgCourses.find((c) => c.id === id);
  const [search, setSearch] = useState('');
  const [shown, setShown] = useState<{ id: string; name: string } | null>(null);

  const allLearners = orgMembers.filter((m) => m.orgRole === 'learner');
  const enrolled = allLearners.filter((m) => course?.enrolledMemberIds.includes(m.id));
  const eligible = allLearners.filter((m) => !course?.enrolledMemberIds.includes(m.id));

  const filteredEnrolled = enrolled.filter(
    (m) =>
      m.name.toLowerCase().includes(search.toLowerCase()) ||
      m.email.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <CourseLayout>
      <div className="meridian-enter max-w-[1400px] mx-auto px-4 sm:px-6 lg:px-8 py-6 flex flex-col gap-6">
        <section className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex-1 min-w-[220px] max-w-md">
            <input
              id="learner-search"
              name="learnerSearch"
              type="search"
              aria-label="Search enrolled learners"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search enrolled learners..."
              className="w-full rounded border border-outline-variant bg-surface-container-lowest px-3.5 py-2 font-body text-body-md focus:border-primary focus:outline-none"
            />
          </div>
          <span className="font-label text-label-md text-on-surface-variant">
            {enrolled.length} enrolled · {eligible.length} eligible to add
          </span>
        </section>

        {shown && <LearnerProgress courseId={id} learner={shown} onClose={() => setShown(null)} />}

        <section className="grid grid-cols-1 xl:grid-cols-12 gap-5">
          <div className="xl:col-span-8 bg-surface-container-lowest border border-outline-variant rounded-md overflow-hidden shadow-sm">
            <div className="px-5 py-4 border-b border-outline-variant">
              <h2 className="font-title text-title-md text-on-surface">Enrolled Learners</h2>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[540px] text-left border-collapse">
                <thead>
                  <tr className="bg-surface-container-low border-b border-outline-variant font-label text-label-sm text-on-surface-variant">
                    <th className="px-5 py-3">Learner</th>
                    <th className="px-5 py-3">Attempts</th>
                    <th className="px-5 py-3">Avg Score</th>
                    <th className="px-5 py-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-outline-variant">
                  {filteredEnrolled.map((learner) => {
                    const userAttempts = orgAttempts.filter((a) => a.userId === learner.id);
                    const avg =
                      userAttempts.length > 0
                        ? Math.round(userAttempts.reduce((s, a) => s + a.scorePercent, 0) / userAttempts.length)
                        : null;
                    return (
                      <tr key={learner.id} className="hover:bg-surface-container-low/40">
                        <td className="px-5 py-3.5">
                          <div className="flex items-center gap-2.5">
                            <span className="w-8 h-8 rounded-full bg-primary-container text-on-primary-container font-label text-label-sm flex items-center justify-center">
                              {learner.initials}
                            </span>
                            <div>
                              <p className="font-label text-label-md text-on-surface">{learner.name}</p>
                              <p className="font-body text-[11px] text-on-surface-variant">{learner.email}</p>
                            </div>
                          </div>
                        </td>
                        <td className="px-5 py-3.5 font-body text-body-sm tabular-nums">{userAttempts.length}</td>
                        <td className="px-5 py-3.5 font-label text-label-md tabular-nums">
                          {avg !== null ? `${avg}%` : '—'}
                        </td>
                        <td className="px-5 py-3.5 text-right whitespace-nowrap">
                          {LIVE && (
                            <button type="button" onClick={() => setShown(learner)} className="mr-4 font-label text-label-sm text-primary hover:underline cursor-pointer">
                              Progress
                            </button>
                          )}
                          <button
                            type="button"
                            disabled={isReadOnly}
                            onClick={() => removeLearnerFromCourse(id, learner.id)}
                            className="font-label text-label-sm text-error hover:underline cursor-pointer"
                          >
                            Remove
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>

          <aside className="xl:col-span-4 bg-surface-container-lowest border border-outline-variant rounded-md p-5 flex flex-col gap-3">
            <h2 className="font-title text-title-md text-on-surface">Enroll Learners</h2>
            {eligible.length === 0 ? (
              <p className="font-body text-body-sm text-on-surface-variant">
                All workspace learners are already enrolled in this course.
              </p>
            ) : (
              <ul className="flex flex-col gap-2.5">
                {eligible.map((learner) => (
                  <li key={learner.id} className="rounded border border-outline-variant p-3 flex items-center justify-between gap-2">
                    <div className="min-w-0">
                      <p className="font-label text-label-md text-on-surface truncate">{learner.name}</p>
                      <p className="font-body text-[11px] text-on-surface-variant truncate">{learner.email}</p>
                    </div>
                    <button
                      type="button"
                      disabled={isReadOnly}
                      onClick={() => enrollLearnerInCourse(id, learner.id)}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-primary text-on-primary font-label text-label-sm hover:bg-on-primary-container cursor-pointer shrink-0"
                    >
                      <Icon name="person_add" className="text-[15px]" />
                      Enroll
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </aside>
        </section>
      </div>
    </CourseLayout>
  );
}

import { Link, useParams } from 'react-router-dom';
import { CheckCircle2, Circle, Clock, Play, Sparkles } from 'lucide-react';
import { CourseLayout } from '@/layouts/CourseLayout';
import { useAppData } from '@/context/AppDataContext';
import { useAuth } from '@/context/AuthContext';

export function CourseDetail() {
  const { id } = useParams();
  const { orgCourses, orgQuizzes, orgMaterials, toggleLessonComplete, isReadOnly } = useAppData();
  const { effectiveRole } = useAuth();
  const role = effectiveRole ?? 'learner';

  const course = orgCourses.find((c) => c.id === id);
  if (!course) {
    return (
      <div className="max-w-xl mx-auto py-16 px-4 text-center flex flex-col gap-3">
        <h1 className="font-headline text-headline-md text-on-surface">Course not found in this organisation</h1>
        <Link to="/courses" className="font-label text-primary hover:underline">Back to Courses</Link>
      </div>
    );
  }

  const courseQuizzes = orgQuizzes.filter((q) => q.courseId === course.id && (role !== 'learner' || q.status === 'Published'));
  const courseMaterials = orgMaterials.filter((m) => m.courseId === course.id);
  const totalLessons = course.modules.reduce((s, m) => s + m.lessons.length, 0);
  const doneLessons = course.modules.reduce((s, m) => s + m.lessons.filter((l) => l.completed).length, 0);

  return (
    <CourseLayout>
      <div className="meridian-enter max-w-[1400px] mx-auto px-4 sm:px-6 lg:px-8 py-6 grid grid-cols-1 xl:grid-cols-12 gap-6">
        {/* Curriculum & Lesson Checklist (migrated from Madhusmita's CoursesScreen!) */}
        <section className="xl:col-span-8 flex flex-col gap-5">
          <div className="bg-surface-container-lowest border border-outline-variant rounded-md p-5 md:p-6 flex flex-col gap-4">
            <div className="flex flex-wrap items-start justify-between gap-4 pb-4 border-b border-outline-variant">
              <div className="max-w-xl">
                <span className="font-label text-label-sm px-2 py-0.5 rounded-full bg-primary-container text-on-primary-container">
                  Course Overview &amp; Curriculum
                </span>
                <p className="font-body text-body-md text-on-surface-variant mt-2">
                  {course.description}
                </p>
              </div>
              <div className="text-right">
                <p className="font-display text-headline-md text-primary tabular-nums">{course.progress}%</p>
                <p className="font-body text-body-sm text-on-surface-variant tabular-nums">
                  {doneLessons} of {totalLessons} lessons done
                </p>
              </div>
            </div>

            <div className="flex flex-col gap-4">
              {course.modules.map((mod) => {
                const modDone = mod.lessons.filter((l) => l.completed).length;
                return (
                  <div key={mod.id} className="border border-outline-variant rounded-md overflow-hidden">
                    <div className="px-4 py-3 bg-surface-container-low/70 flex items-center justify-between gap-2">
                      <h2 className="font-title text-title-md text-on-surface">{mod.title}</h2>
                      <span className="font-label text-label-sm text-on-surface-variant tabular-nums">
                        {modDone}/{mod.lessons.length} complete
                      </span>
                    </div>
                    <ul className="divide-y divide-outline-variant">
                      {mod.lessons.map((lesson) => (
                        <li key={lesson.id}>
                          <button
                            type="button"
                            disabled={isReadOnly}
                            onClick={() => toggleLessonComplete(course.id, mod.id, lesson.id)}
                            className="w-full px-4 py-3 flex items-center justify-between gap-3 text-left hover:bg-surface-container-low/40 cursor-pointer"
                          >
                            <span className="flex items-center gap-3 min-w-0">
                              {lesson.completed ? (
                                <CheckCircle2 className="w-5 h-5 text-success shrink-0" />
                              ) : (
                                <Circle className="w-5 h-5 text-outline shrink-0" />
                              )}
                              <span
                                className={`font-body text-body-md ${
                                  lesson.completed ? 'text-on-surface-variant line-through' : 'text-on-surface'
                                }`}
                              >
                                {lesson.title}
                              </span>
                            </span>
                            <span className="inline-flex items-center gap-1 font-label text-label-sm text-on-surface-variant shrink-0">
                              <Clock className="w-3.5 h-3.5" /> {lesson.duration}
                            </span>
                          </button>
                        </li>
                      ))}
                    </ul>
                  </div>
                );
              })}
            </div>
          </div>
        </section>

        {/* Right Side Actions & Summary */}
        <aside className="xl:col-span-4 flex flex-col gap-4">
          <div className="bg-surface-container-lowest border border-outline-variant rounded-md p-5 flex flex-col gap-3">
            <h3 className="font-title text-title-md text-on-surface">Up Next</h3>
            <p className="font-label text-label-sm text-secondary">{course.lastModuleLabel}</p>
            <p className="font-body text-body-md text-on-surface">{course.lastLesson}</p>

            <div className="flex flex-col gap-2 pt-2">
              {role === 'learner' && (
                <>
                  <Link
                    to={courseQuizzes[0] ? `/quizzes/${courseQuizzes[0].id}/take` : '/quizzes'}
                    className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded bg-primary text-on-primary font-label text-label-md hover:bg-on-primary-container"
                  >
                    <Play className="w-4 h-4 fill-current" />
                    Practice Module Quiz
                  </Link>
                  <Link
                    to={`/courses/${course.id}/tutor`}
                    state={{
                      prompt: `Summarize the key concepts from "${course.lastLesson}" in ${course.title} with a short code example.`,
                    }}
                    className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded border border-secondary/40 bg-secondary-container/50 text-on-secondary-container font-label text-label-md hover:bg-secondary hover:text-on-secondary"
                  >
                    <Sparkles className="w-4 h-4" />
                    Ask AI Tutor About This Lesson
                  </Link>
                  <Link
                    to={`/courses/${course.id}/assignments`}
                    className="w-full inline-flex items-center justify-center px-4 py-2.5 rounded border border-outline-variant text-on-surface font-label text-label-md hover:border-primary hover:text-primary"
                  >
                    View Related Assignments
                  </Link>
                </>
              )}

              {role === 'trainer' && (
                <>
                  <Link
                    to={`/courses/${course.id}/quizzes/new`}
                    className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded bg-primary text-on-primary font-label text-label-md hover:bg-on-primary-container"
                  >
                    <Sparkles className="w-4 h-4" />
                    Generate Quiz
                  </Link>
                  <Link
                    to={`/courses/${course.id}/material`}
                    className="w-full inline-flex items-center justify-center px-4 py-2.5 rounded border border-outline-variant text-on-surface font-label text-label-md hover:border-primary"
                  >
                    Manage Materials ({courseMaterials.length})
                  </Link>
                  <Link
                    to={`/courses/${course.id}/assignments`}
                    className="w-full inline-flex items-center justify-center px-4 py-2.5 rounded border border-outline-variant text-on-surface font-label text-label-md hover:border-primary"
                  >
                    Manage Assignments
                  </Link>
                </>
              )}

              {role === 'admin' && (
                <Link
                  to="/analytics"
                  className="w-full inline-flex items-center justify-center px-4 py-2.5 rounded bg-primary text-on-primary font-label text-label-md hover:bg-on-primary-container"
                >
                  View Organisation Analytics
                </Link>
              )}
            </div>
          </div>

          <div className="bg-surface-container-low/60 border border-outline-variant rounded-md p-5 flex flex-col gap-2">
            <p className="font-label text-label-sm text-on-surface-variant">Instructor</p>
            <p className="font-title text-title-md text-on-surface">{course.instructor}</p>
            <p className="font-body text-body-sm text-on-surface-variant">
              Check off any lesson to update your course progress across the dashboard automatically.
            </p>
          </div>
        </aside>
      </div>
    </CourseLayout>
  );
}

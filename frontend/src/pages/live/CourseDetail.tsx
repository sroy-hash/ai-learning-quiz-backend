import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { Play, Sparkles } from 'lucide-react';
import { CourseLayout } from '@/layouts/CourseLayout';
import { Alert } from '@/components/common/States';
import { useAppData } from '@/context/AppDataContext';
import { useAuth } from '@/context/AuthContext';
import { useLive } from '@/context/LiveContext';
import { useToast } from '@/context/ToastContext';
import { api, errorText } from '@/services/apiClient';
import { questionCount, timeLimit } from '@/services/format';
import { CARD, DANGER, INPUT, LABEL, PAGE, PRIMARY, SECONDARY, SUBTLE } from './ui';

export function LiveCourseDetail() {
  const { id = '' } = useParams();
  const { orgCourses, orgTopics, orgQuizzes, orgAttempts, orgAssignments } = useAppData();
  const { effectiveRole } = useAuth();
  const { reload } = useLive();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const course = orgCourses.find((c) => c.id === id);
  const isLearner = effectiveRole === 'learner';

  const [editing, setEditing] = useState(false);
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [error, setError] = useState('');

  if (!course) return <CourseLayout>{null}</CourseLayout>;
  const topics = orgTopics.filter((t) => t.courseId === id);
  const quizzes = orgQuizzes.filter((q) => q.courseId === id && q.status === 'Published');
  const next = quizzes.find((q) => !orgAttempts.some((a) => a.quizId === q.id));

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.patch(`/courses/${id}`, { title: title.trim(), description: description.trim() || null });
      await reload();
      setEditing(false);
      setError('');
      showToast('Course saved.', 'success');
    } catch (err) {
      setError(errorText(err));
    }
  };

  const remove = async () => {
    const question = `Delete "${course.title}" with all its materials, quizzes, assignments and results? This cannot be undone.`;
    if (!window.confirm(question)) return;
    try {
      await api.delete(`/courses/${id}`);
      navigate('/courses', { replace: true });
      await reload();
      showToast('Course deleted.', 'success');
    } catch (err) {
      setError(errorText(err));
    }
  };

  return (
    <CourseLayout>
      <div className={`${PAGE} xl:grid xl:grid-cols-12`}>
        <section className="xl:col-span-8 flex flex-col gap-5">
          <div className={`${CARD} flex flex-col gap-4`}>
            {error && <Alert>{error}</Alert>}
            {editing ? (
              <form onSubmit={save} className="flex flex-col gap-3">
                <label className={LABEL} htmlFor="course-title">Course title</label>
                <input id="course-title" className={INPUT} required maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} />
                <label className={LABEL} htmlFor="course-description">Description</label>
                <textarea id="course-description" className={INPUT} rows={3} maxLength={5000} value={description} onChange={(e) => setDescription(e.target.value)} />
                <div className="flex flex-wrap justify-end gap-2">
                  <button type="button" className={DANGER} onClick={() => void remove()}>Delete course</button>
                  <button type="button" className={SECONDARY} onClick={() => setEditing(false)}>Cancel</button>
                  <button type="submit" className={PRIMARY}>Save</button>
                </div>
              </form>
            ) : (
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div className="max-w-xl">
                  <span className="font-label text-label-sm px-2 py-0.5 rounded-full bg-primary-container text-on-primary-container">
                    Course Overview
                  </span>
                  <p className="font-body text-body-md text-on-surface-variant mt-2">
                    {course.description || 'No description yet.'}
                  </p>
                </div>
                {isLearner ? (
                  <div className="text-right">
                    <p className="font-display text-headline-md text-primary tabular-nums">{course.progress}%</p>
                    <p className={SUBTLE}>of quizzes done</p>
                  </div>
                ) : (
                  <button
                    type="button"
                    className={SECONDARY}
                    onClick={() => {
                      setTitle(course.title);
                      setDescription(course.description);
                      setEditing(true);
                    }}
                  >
                    Edit course
                  </button>
                )}
              </div>
            )}
          </div>

          <div className={`${CARD} flex flex-col gap-3`}>
            <h2 className="font-title text-title-md text-on-surface">Topics</h2>
            {topics.length === 0 && <p className={SUBTLE}>No topics yet.</p>}
            <ol className="divide-y divide-outline-variant">
              {topics.map((t, i) => (
                <li key={t.id} className="py-3 flex items-center gap-3 font-body text-body-md text-on-surface">
                  <span className="px-2 py-0.5 rounded bg-primary-container text-on-primary-container font-mono text-[11px]">{i + 1}</span>
                  {t.title}
                </li>
              ))}
            </ol>
          </div>

          <div className={`${CARD} flex flex-col gap-3`}>
            <h2 className="font-title text-title-md text-on-surface">Quizzes</h2>
            {quizzes.length === 0 && <p className={SUBTLE}>No published quizzes yet.</p>}
            {quizzes.map((q) => {
              const mine = isLearner ? orgAttempts.find((a) => a.quizId === q.id) : undefined;
              return (
                <div key={q.id} className="rounded-md border border-outline-variant p-4 flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <p className="font-label text-label-md text-on-surface">{q.title}</p>
                    <p className={SUBTLE}>{questionCount(q)} questions · {timeLimit(q)} · Due {q.dueDate}</p>
                  </div>
                  <Link
                    className={mine || !isLearner ? SECONDARY : PRIMARY}
                    to={!isLearner ? `/quizzes/${q.id}/results` : mine ? `/attempts/${mine.id}` : `/quizzes/${q.id}/take`}
                  >
                    {!isLearner ? 'Results' : mine ? `Result: ${mine.scorePercent}%` : q.openAttemptId ? 'Continue' : 'Start'}
                  </Link>
                </div>
              );
            })}
          </div>
        </section>

        <aside className="xl:col-span-4 flex flex-col gap-4">
          <div className={`${CARD} flex flex-col gap-2`}>
            <h3 className="font-title text-title-md text-on-surface mb-1">{isLearner ? 'Up Next' : 'Manage'}</h3>
            {isLearner ? (
              <>
                <p className={SUBTLE}>{course.lastLesson}</p>
                {next && (
                  <Link to={`/quizzes/${next.id}/take`} className={PRIMARY}>
                    <Play className="w-4 h-4 fill-current" /> Take this quiz
                  </Link>
                )}
                <Link to={`/courses/${id}/tutor`} className={SECONDARY}><Sparkles className="w-4 h-4" /> Ask AI Tutor</Link>
                <Link to={`/courses/${id}/assignments`} className={SECONDARY}>
                  Assignments ({orgAssignments.filter((a) => a.courseId === id).length})
                </Link>
              </>
            ) : (
              <>
                <Link to={`/courses/${id}/quizzes/new`} className={PRIMARY}><Sparkles className="w-4 h-4" /> Generate Quiz</Link>
                <Link to={`/courses/${id}/material`} className={SECONDARY}>Materials ({course.readyDocuments} ready)</Link>
                <Link to={`/courses/${id}/topics`} className={SECONDARY}>Topics ({topics.length})</Link>
                <Link to={`/courses/${id}/learners`} className={SECONDARY}>Learners ({course.enrolledCount})</Link>
                <Link to={`/courses/${id}/assignments`} className={SECONDARY}>Assignments</Link>
              </>
            )}
          </div>
          <div className={CARD}>
            <p className={LABEL}>Instructor</p>
            <p className="font-title text-title-md text-on-surface">{course.instructor}</p>
          </div>
        </aside>
      </div>
    </CourseLayout>
  );
}

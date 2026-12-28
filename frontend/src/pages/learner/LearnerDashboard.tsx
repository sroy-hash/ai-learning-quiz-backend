import { LIVE } from '@/config';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  BookOpen,
  ClipboardList,
  Flame,
  HelpCircle,
  Play,
  Sparkles,
  TrendingUp,
} from 'lucide-react';
import { useAppData } from '@/context/AppDataContext';
import { questionCount, timeLimit } from '@/services/format';
import { useAuth } from '@/context/AuthContext';

export function LearnerDashboard() {
  const { orgCourses, orgQuizzes, orgAttempts, orgAssignments, orgSubmissions, orgWeakTopics } = useAppData();
  const { currentUser } = useAuth();

  const enrolledCourses = orgCourses.filter(
    (c) => currentUser?.enrolledCourseIds.includes(c.id)
  );
  const displayCourses = enrolledCourses.length > 0 ? enrolledCourses : orgCourses;
  const publishedQuizzes = orgQuizzes.filter((q) => q.status === 'Published');
  const myAttempts = orgAttempts.filter((a) => a.userId === currentUser?.id);
  const avgScore =
    myAttempts.length > 0
      ? Math.round(myAttempts.reduce((s, a) => s + a.scorePercent, 0) / myAttempts.length)
      : 0;
  const openAssignments = orgAssignments.filter((a) => a.status !== 'Draft');
  const pendingAssignments = openAssignments.filter(
    (a) => !orgSubmissions.some((s) => s.assignmentId === a.id && s.learnerId === currentUser?.id)
  );
  const primaryCourse = displayCourses[0] ?? null;
  // The backend allows one attempt per quiz.
  const nextQuiz = LIVE ? publishedQuizzes.find((q) => !myAttempts.some((a) => a.quizId === q.id)) : publishedQuizzes[0];

  return (
    <div className="ml-enter max-w-[1400px] mx-auto px-4 sm:px-6 lg:px-8 py-6 md:py-8 flex flex-col gap-6">
      <section className="flex flex-wrap items-center justify-between gap-4">
        <div>
          {!LIVE && (
            <span className="font-label text-label-sm text-secondary uppercase tracking-wider">
              {currentUser?.cohort ?? 'Cohort 2026-Q4 · Applied AI'}
            </span>
          )}
          <h1 className="font-headline text-headline-md md:text-headline-lg text-on-surface mt-0.5">
            Welcome back, {currentUser?.name.split(' ')[0] ?? 'Learner'}
          </h1>
          <p className="font-body text-body-md text-on-surface-variant">
            Continue your courses, tackle upcoming quizzes, and practice weak topics with your AI Tutor.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <Link
            to={primaryCourse ? `/courses/${primaryCourse.id}/tutor` : '/courses'}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded border border-secondary/50 bg-secondary-container/50 text-on-secondary-container font-label text-label-md hover:bg-secondary hover:text-on-secondary"
          >
            <Sparkles className="w-4 h-4" />
            Ask AI Tutor
          </Link>
          {nextQuiz && (
            <Link
              to={`/quizzes/${nextQuiz.id}/take`}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-md hover:bg-on-primary-container"
            >
              <Play className="w-4 h-4 fill-current" />
              Take Next Quiz
            </Link>
          )}
        </div>
      </section>

      <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {[
          { label: 'Enrolled Courses', value: String(displayCourses.length), meta: LIVE ? 'Take quizzes to progress' : 'Check off lessons to progress', icon: BookOpen, tone: 'bg-primary-container text-on-primary-container', to: '/courses' },
          { label: 'Pending Assignments', value: String(pendingAssignments.length), meta: `${openAssignments.length} total open`, icon: ClipboardList, tone: 'bg-warning-container text-on-warning-container', to: primaryCourse ? `/courses/${primaryCourse.id}/assignments` : '/courses' },
          { label: 'Quiz Average', value: myAttempts.length ? `${avgScore}%` : '—', meta: `${myAttempts.length} attempt(s) logged`, icon: HelpCircle, tone: 'bg-success-container text-on-success-container', to: '/quizzes' },
          { label: 'Weak Topics to Review', value: String(orgWeakTopics.length), meta: 'Targeted practice ready', icon: TrendingUp, tone: 'bg-secondary-container text-on-secondary-container', to: '/progress' },
        ].map((kpi) => {
          const IconComp = kpi.icon;
          return (
            <Link
              key={kpi.label}
              to={kpi.to}
              className="ml-card-hover bg-surface-container-lowest border border-outline-variant rounded-md p-5 flex flex-col gap-3"
            >
              <div className="flex items-center justify-between">
                <span className="font-label text-label-md text-on-surface-variant">{kpi.label}</span>
                <span className={`w-9 h-9 rounded flex items-center justify-center ${kpi.tone}`}>
                  <IconComp className="w-4 h-4" />
                </span>
              </div>
              <p className="font-display text-headline-lg text-on-surface tabular-nums">{kpi.value}</p>
              <p className="font-body text-body-sm text-on-surface-variant">{kpi.meta}</p>
            </Link>
          );
        })}
      </section>

      <section className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-8 flex flex-col gap-5">
          <div className="bg-surface-container-lowest border border-outline-variant rounded-md p-5 flex flex-col gap-4">
            <div className="flex items-center justify-between">
              <h2 className="font-headline text-headline-sm text-on-surface">Continue Learning</h2>
              <Link to="/courses" className="font-label text-label-md text-primary hover:underline">
                All Courses
              </Link>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {displayCourses.slice(0, 4).map((course) => (
                <Link
                  key={course.id}
                  to={`/courses/${course.id}`}
                  className="ml-card-hover rounded-md border border-outline-variant p-4 flex flex-col gap-2.5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[11px] text-on-surface-variant">{course.code}</span>
                    <span className="px-2 py-0.5 rounded-full bg-surface-container-low font-label text-[11px] tabular-nums">
                      {course.progress}%
                    </span>
                  </div>
                  <h3 className="font-title text-title-md text-on-surface">{course.title}</h3>
                  <p className="font-body text-body-sm text-on-surface-variant truncate">
                    Next: {course.lastLesson}
                  </p>
                  <div className="h-2 rounded-full bg-surface-container overflow-hidden">
                    <div className="h-full bg-primary rounded-full ml-progress-fill" style={{ width: `${course.progress}%` }} />
                  </div>
                </Link>
              ))}
            </div>
          </div>

          <div className="bg-surface-container-lowest border border-outline-variant rounded-md p-5 flex flex-col gap-4">
            <div className="flex items-center justify-between">
              <h2 className="font-headline text-headline-sm text-on-surface">Available Published Quizzes</h2>
              <Link to="/quizzes" className="font-label text-label-md text-primary hover:underline">
                Quizzes Hub
              </Link>
            </div>
            <div className="flex flex-col gap-3">
              {publishedQuizzes.slice(0, 4).map((q) => {
                const attempt = myAttempts.find((a) => a.quizId === q.id);
                return (
                  <div
                    key={q.id}
                    className="rounded-md border border-outline-variant p-4 flex flex-wrap items-center justify-between gap-3"
                  >
                    <div>
                      <p className="font-label text-label-md text-on-surface">{q.title}</p>
                      <p className="font-body text-body-sm text-on-surface-variant">
                        {questionCount(q)} questions · {q.difficulty} · {timeLimit(q)} · Due {q.dueDate}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      {attempt && (
                        <Link
                          to={`/attempts/${attempt.id}`}
                          className="px-3 py-1.5 rounded border border-outline-variant font-label text-label-sm text-success hover:border-success"
                        >
                          Last: {attempt.scorePercent}%
                        </Link>
                      )}
                      {!(LIVE && attempt) && (
                        <Link
                          to={`/quizzes/${q.id}/take`}
                          className="inline-flex items-center gap-1 px-3.5 py-1.5 rounded bg-primary text-on-primary font-label text-label-sm hover:bg-on-primary-container"
                        >
                          {attempt ? 'Retake' : q.openAttemptId ? 'Continue' : 'Start Quiz'}
                          <ArrowRight className="w-3.5 h-3.5" />
                        </Link>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>

        <aside className="xl:col-span-4 flex flex-col gap-5">
          <div className="ml-tutor-card bg-surface-container-lowest border border-secondary/40 rounded-md p-5 flex flex-col gap-3">
            <div className="flex items-center gap-2 text-secondary">
              <Sparkles className="w-5 h-5" />
              <h2 className="font-title text-title-md text-on-surface">AI Study Tutor</h2>
            </div>
            <p className="font-body text-body-sm text-on-surface-variant">
              {LIVE ? 'Ask a question and get an answer from your course material, with its sources.' : 'Stuck on TaskGroups, hybrid RAG retrieval, or a quiz question? Chat directly with your indexed course notes.'}
            </p>
            <Link
              to={primaryCourse ? `/courses/${primaryCourse.id}/tutor` : '/courses'}
              className="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded bg-secondary text-on-secondary font-label text-label-md hover:bg-on-secondary-container"
            >
              Open AI Tutor
              <ArrowRight className="w-4 h-4" />
            </Link>
          </div>

          <div className="bg-surface-container-lowest border border-outline-variant rounded-md p-5 flex flex-col gap-3">
            <div className="flex items-center justify-between">
              <h2 className="font-title text-title-md text-on-surface">Weak Topics Focus</h2>
              <Link to="/progress" className="font-label text-label-sm text-primary hover:underline">
                View All
              </Link>
            </div>
            <div className="flex flex-col gap-3">
              {orgWeakTopics.slice(0, 3).map((wt) => (
                <div key={wt.id} className="flex flex-col gap-1">
                  <div className="flex items-center justify-between text-body-sm">
                    <span className="font-label text-on-surface truncate">{wt.name}</span>
                    <span className={`font-mono tabular-nums ${wt.severity === 'error' ? 'text-error' : 'text-warning'}`}>
                      {wt.mastery}%
                    </span>
                  </div>
                  <div className="h-2 rounded-full bg-surface-container overflow-hidden">
                    <div
                      className={`h-full rounded-full ${wt.severity === 'error' ? 'bg-error' : 'bg-warning'}`}
                      style={{ width: `${wt.mastery}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>

          {!LIVE && (
          <div className="bg-surface-container-low/60 border border-outline-variant rounded-md p-4 flex items-center gap-3">
            <span className="w-10 h-10 rounded-full bg-warning-container text-on-warning-container flex items-center justify-center shrink-0">
              <Flame className="w-5 h-5" />
            </span>
            <div>
              <p className="font-label text-label-md text-on-surface">Weekly Goal: 3 / {currentUser?.weeklyGoalSessions ?? 5} sessions</p>
              <p className="font-body text-body-sm text-on-surface-variant">Complete 2 more sessions to hit your target!</p>
            </div>
          </div>
          )}
        </aside>
      </section>
    </div>
  );
}

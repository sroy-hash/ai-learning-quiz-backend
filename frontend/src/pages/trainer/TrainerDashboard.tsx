import { LIVE } from '@/config';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  ArrowRight,
  BookOpen,
  ClipboardCheck,
  FileUp,
  HelpCircle,
  Sparkles,
  Users,
} from 'lucide-react';
import { useAppData } from '@/context/AppDataContext';
import { questionCount } from '@/services/format';
import { useAuth } from '@/context/AuthContext';

export function TrainerDashboard() {
  const {
    orgCourses,
    orgMaterials,
    orgQuizzes,
    orgAttempts,
    orgAssignments,
    orgSubmissions,
    orgMembers,
    orgEvaluationRuns,
  } = useAppData();
  const { currentUser } = useAuth();

  const primaryCourseId = orgCourses[0]?.id ?? null;
  const pendingSubmissions = orgSubmissions.filter((s) => s.status === 'Submitted');
  const draftQuizzes = orgQuizzes.filter((q) => q.status === 'Draft');
  const failedMaterials = orgMaterials.filter((m) => m.status === 'Failed');
  const totalLearners = orgCourses.reduce((s, c) => s + c.enrolledCount, 0);
  const avgQuizScore =
    orgAttempts.length > 0
      ? Math.round(orgAttempts.reduce((s, a) => s + a.scorePercent, 0) / orgAttempts.length)
      : 0;
  const latestEval = orgEvaluationRuns[orgEvaluationRuns.length - 1];

  return (
    <div className="meridian-enter max-w-[1400px] mx-auto px-4 sm:px-6 lg:px-8 py-6 md:py-8 flex flex-col gap-6">
      <section className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <span className="font-label text-label-sm text-secondary uppercase tracking-wider">
            Trainer Workspace{LIVE ? '' : ` · ${currentUser?.designation ?? 'Lead AI Curriculum Trainer'}`}
          </span>
          <h1 className="font-headline text-headline-md md:text-headline-lg text-on-surface mt-0.5">
            Welcome back, {currentUser?.name.split(' ')[0] ?? 'Trainer'}
          </h1>
          <p className="font-body text-body-md text-on-surface-variant">
            Manage courses, generate curriculum-grounded quizzes, grade submissions, and track cohort mastery.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <Link
            to={primaryCourseId ? `/courses/${primaryCourseId}/material` : '/courses'}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded border border-outline-variant bg-surface-container-lowest font-label text-label-md text-on-surface hover:border-primary hover:text-primary"
          >
            <FileUp className="w-4 h-4" aria-hidden="true" />
            Upload Material
          </Link>
          <Link
            to={primaryCourseId ? `/courses/${primaryCourseId}/quizzes/new` : '/courses'}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-md hover:bg-on-primary-container"
          >
            <Sparkles className="w-4 h-4" aria-hidden="true" />
            Generate Quiz
          </Link>
        </div>
      </section>

      <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {[
          { label: 'Active Courses', value: String(orgCourses.filter((c) => c.status === 'Active').length), meta: `${orgMaterials.filter((m) => m.status === 'Ready').length} materials ready`, icon: BookOpen, tone: 'bg-primary-container text-on-primary-container', to: '/courses' },
          { label: 'Enrolled Seats', value: String(totalLearners), meta: `${orgMembers.filter((m) => m.orgRole === 'learner').length} active learners`, icon: Users, tone: 'bg-secondary-container text-on-secondary-container', to: primaryCourseId ? `/courses/${primaryCourseId}/learners` : '/courses' },
          { label: 'Pending Grading', value: String(pendingSubmissions.length), meta: `${draftQuizzes.length} quiz drafts`, icon: ClipboardCheck, tone: 'bg-warning-container text-on-warning-container', to: pendingSubmissions[0] ? `/assignments/${pendingSubmissions[0].assignmentId}/submissions` : primaryCourseId ? `/courses/${primaryCourseId}/assignments` : '/courses' },
          { label: 'Avg Cohort Score', value: orgAttempts.length > 0 ? `${avgQuizScore}%` : '—', meta: LIVE ? `${orgAttempts.length} quiz attempt(s)` : `AI Quality ${latestEval?.compositeScore ?? '—'}%`, icon: HelpCircle, tone: 'bg-success-container text-on-success-container', to: LIVE ? '/quizzes' : primaryCourseId ? `/courses/${primaryCourseId}/evaluation` : '/courses' },
        ].map((kpi) => {
          const IconComp = kpi.icon;
          return (
            <Link
              key={kpi.label}
              to={kpi.to}
              className="meridian-card-hover bg-surface-container-lowest border border-outline-variant rounded-md p-5 flex flex-col gap-3"
            >
              <div className="flex items-center justify-between">
                <span className="font-label text-label-md text-on-surface-variant">{kpi.label}</span>
                <span className={`w-9 h-9 rounded flex items-center justify-center ${kpi.tone}`}>
                  <IconComp className="w-4 h-4" aria-hidden="true" />
                </span>
              </div>
              <p className="font-display text-headline-lg text-on-surface tabular-nums">{kpi.value}</p>
              <p className="font-body text-body-sm text-on-surface-variant">{kpi.meta}</p>
            </Link>
          );
        })}
      </section>

      <section className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-7 flex flex-col gap-5">
          <div className="bg-surface-container-lowest border border-outline-variant rounded-md p-5 flex flex-col gap-4">
            <div className="flex items-center justify-between">
              <h2 className="font-headline text-headline-sm text-on-surface">Pending Trainer Actions</h2>
              <span className="px-2 py-0.5 rounded-full bg-warning-container text-on-warning-container font-label text-[11px] tabular-nums">
                {pendingSubmissions.length + draftQuizzes.length + failedMaterials.length} open
              </span>
            </div>

            <div className="flex flex-col gap-3">
              {pendingSubmissions.slice(0, 3).map((sub) => {
                const assign = orgAssignments.find((a) => a.id === sub.assignmentId);
                return (
                  <div
                    key={sub.id}
                    className="rounded-md border border-outline-variant p-4 flex flex-wrap items-center justify-between gap-3 hover:bg-surface-container-low/40"
                  >
                    <div className="min-w-0">
                      <p className="font-label text-label-md text-on-surface">
                        Grade {sub.learnerName}&apos;s submission
                      </p>
                      <p className="font-body text-body-sm text-on-surface-variant">
                        {assign?.title ?? sub.assignmentId} · AI pre-score: {sub.aiMarks ?? '—'}/{assign?.totalMarks ?? 100}
                      </p>
                    </div>
                    <Link
                      to={`/assignments/${sub.assignmentId}/submissions`}
                      className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded bg-primary text-on-primary font-label text-label-sm hover:bg-on-primary-container"
                    >
                      Grade Now
                      <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                    </Link>
                  </div>
                );
              })}

              {draftQuizzes.map((q) => (
                <div
                  key={q.id}
                  className="rounded-md border border-outline-variant p-4 flex flex-wrap items-center justify-between gap-3 hover:bg-surface-container-low/40"
                >
                  <div>
                    <p className="font-label text-label-md text-on-surface">Quiz draft awaiting publication</p>
                    <p className="font-body text-body-sm text-on-surface-variant">
                      {q.title} · {questionCount(q)} questions
                    </p>
                  </div>
                  <Link
                    to={`/quizzes/${q.id}/edit`}
                    className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded border border-outline-variant font-label text-label-sm text-on-surface hover:border-primary hover:text-primary"
                  >
                    Review Quiz
                  </Link>
                </div>
              ))}

              {failedMaterials.map((m) => (
                <div
                  key={m.id}
                  className="rounded-md border border-error/40 bg-error-container/40 p-4 flex flex-wrap items-center justify-between gap-3"
                >
                  <div className="flex items-start gap-2.5">
                    <AlertCircle className="w-4 h-4 text-error mt-0.5 shrink-0" aria-hidden="true" />
                    <div>
                      <p className="font-label text-label-md text-error">{LIVE ? 'Material could not be processed' : 'Material parse timeout'}</p>
                      <p className="font-body text-body-sm text-on-surface-variant">{m.title}</p>
                    </div>
                  </div>
                  <Link
                    to={`/courses/${m.courseId}/material`}
                    className="px-3.5 py-1.5 rounded border border-error text-error font-label text-label-sm hover:bg-error-container"
                  >
                    Retry Upload
                  </Link>
                </div>
              ))}
            </div>
          </div>

          <div className="bg-surface-container-lowest border border-outline-variant rounded-md overflow-hidden">
            <div className="px-5 py-4 border-b border-outline-variant flex items-center justify-between">
              <h2 className="font-headline text-headline-sm text-on-surface">Recent Quiz Attempts</h2>
              <Link to="/quizzes" className="font-label text-label-md text-primary hover:underline">
                All Quizzes
              </Link>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[480px] text-left border-collapse">
                <thead>
                  <tr className="bg-surface-container-low/70 border-b border-outline-variant font-label text-label-sm text-on-surface-variant">
                    <th className="px-5 py-3">Learner</th>
                    <th className="px-5 py-3">Quiz</th>
                    <th className="px-5 py-3">Score</th>
                    <th className="px-5 py-3">Date</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-outline-variant">
                  {orgAttempts.slice(0, 5).map((att) => (
                    <tr key={att.id} className="hover:bg-surface-container-low/40">
                      <td className="px-5 py-3 font-label text-label-md text-on-surface">{att.userName}</td>
                      <td className="px-5 py-3">
                        <Link to={`/quizzes/${att.quizId}/results`} className="font-body text-body-sm text-primary hover:underline">
                          {att.quizTitle}
                        </Link>
                      </td>
                      <td className="px-5 py-3 font-label text-label-md tabular-nums">
                        <span className={att.scorePercent >= 70 ? 'text-success' : 'text-error'}>
                          {att.scorePercent}%
                        </span>
                      </td>
                      <td className="px-5 py-3 font-body text-body-sm text-on-surface-variant">{att.completedAt}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>

        <div className="xl:col-span-5 flex flex-col gap-5">
          <div className="bg-surface-container-lowest border border-outline-variant rounded-md p-5 flex flex-col gap-3">
            <h2 className="font-title text-title-md text-on-surface">Your Courses</h2>
            <div className="flex flex-col gap-3">
              {orgCourses.slice(0, 4).map((c) => (
                <div key={c.id} className="rounded-md border border-outline-variant p-3.5 flex flex-col gap-2">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <span className="font-mono text-[11px] text-on-surface-variant">{c.code}</span>
                      <Link to={`/courses/${c.id}`} className="block font-label text-label-md text-on-surface hover:text-primary">
                        {c.title}
                      </Link>
                    </div>
                    <span className="font-label text-label-sm text-primary tabular-nums">{c.avgScore}% avg</span>
                  </div>
                  <div className="flex flex-wrap gap-2 text-[11px] font-label">
                    <Link to={`/courses/${c.id}/material`} className="px-2 py-1 rounded bg-surface-container-low text-on-surface hover:bg-primary-container hover:text-primary">Materials</Link>
                    <Link to={`/courses/${c.id}/topics`} className="px-2 py-1 rounded bg-surface-container-low text-on-surface hover:bg-primary-container hover:text-primary">Topics</Link>
                    <Link to={`/courses/${c.id}/quizzes`} className="px-2 py-1 rounded bg-surface-container-low text-on-surface hover:bg-primary-container hover:text-primary">Quizzes</Link>
                    <Link to={`/courses/${c.id}/assignments`} className="px-2 py-1 rounded bg-surface-container-low text-on-surface hover:bg-primary-container hover:text-primary">Assignments</Link>
                    {!LIVE && <Link to={`/courses/${c.id}/evaluation`} className="px-2 py-1 rounded bg-surface-container-low text-on-surface hover:bg-primary-container hover:text-primary">AI Quality</Link>}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Live: only admins may see AI quality, on the course's own tab. */}
          {!LIVE && (
          <div className="bg-surface-container-lowest border border-outline-variant rounded-md p-5 flex flex-col gap-3">
            <div className="flex items-center justify-between">
              <h2 className="font-title text-title-md text-on-surface">AI Quality Snapshot</h2>
              <Link to={primaryCourseId ? `/courses/${primaryCourseId}/evaluation` : '/courses'} className="font-label text-label-sm text-primary hover:underline">
                Full Report
              </Link>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="rounded bg-surface-container-low p-3">
                <p className="font-body text-[11px] text-on-surface-variant">Faithfulness</p>
                <p className="font-display text-headline-sm text-success tabular-nums">{latestEval ? `${latestEval.faithfulness}%` : '—'}</p>
              </div>
              <div className="rounded bg-surface-container-low p-3">
                <p className="font-body text-[11px] text-on-surface-variant">Hallucination Rate</p>
                <p className="font-display text-headline-sm text-primary tabular-nums">{latestEval ? `${latestEval.hallucinationRate}%` : '—'}</p>
              </div>
            </div>
          </div>
          )}
        </div>
      </section>
    </div>
  );
}

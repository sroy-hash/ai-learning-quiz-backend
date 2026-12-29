import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  BookOpen,
  ClipboardList,
  HelpCircle,
  Loader2,
  Mail,
  ShieldCheck,
  UserPlus,
  Users,
} from 'lucide-react';
import { useAppData } from '@/context/AppDataContext';
import { useAuth } from '@/context/AuthContext';
import { api, errorText } from '@/services/apiClient';
import { Unauthorized } from '@/pages/errors/Unauthorized';

interface ApiUserRow {
  id: string;
  role: 'super_admin' | 'admin' | 'trainer' | 'learner';
  is_active?: boolean;
}

interface ApiInviteRow {
  id: string;
  status: string;
}

interface ApiEvalRow {
  id: string;
  status: string;
  metrics?: Record<string, unknown> | null;
}

function formatFaithfulness(evals: ApiEvalRow[]): string {
  const latest = evals[0];
  if (!latest?.metrics) return evals.length > 0 ? latest.status : 'No runs yet';
  const raw = latest.metrics.faithfulness;
  if (typeof raw !== 'number' || Number.isNaN(raw)) {
    return latest.status;
  }
  const pct = raw <= 1 ? Math.round(raw * 100) : Math.round(raw);
  return `Latest: Faithfulness ${pct}%`;
}

export function LiveSuperAdminHome() {
  const { authenticatedUser } = useAuth();
  const { activeOrg, orgCourses, orgQuizzes, orgAssignments } = useAppData();

  const isLiveSuperAdmin = authenticatedUser?.designation === 'Super admin';

  const [users, setUsers] = useState<ApiUserRow[]>([]);
  const [invites, setInvites] = useState<ApiInviteRow[]>([]);
  const [evals, setEvals] = useState<ApiEvalRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isLiveSuperAdmin) {
      setLoading(false);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setError(null);
    Promise.all([
      api.get<{ items?: ApiUserRow[] } | ApiUserRow[]>('/users?page=1&page_size=100'),
      api.get<{ items?: ApiInviteRow[] } | ApiInviteRow[]>('/invitations?page=1&page_size=100'),
      api.get<ApiEvalRow[]>('/evaluations').catch(() => [] as ApiEvalRow[]),
    ])
      .then(([uRes, iRes, eRes]) => {
        if (cancelled) return;
        setUsers(Array.isArray(uRes) ? uRes : uRes.items ?? []);
        setInvites(Array.isArray(iRes) ? iRes : iRes.items ?? []);
        setEvals(Array.isArray(eRes) ? eRes : []);
      })
      .catch((err) => {
        if (!cancelled) setError(errorText(err));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [isLiveSuperAdmin]);

  if (!isLiveSuperAdmin) {
    return <Unauthorized />;
  }

  const orgName = activeOrg?.name ?? 'Nisum';
  const firstName = authenticatedUser?.name?.split(' ')[0] ?? 'Super';

  const activeUsers = users.filter((u) => u.is_active !== false).length;
  const inactiveUsers = users.length - activeUsers;
  const superAdminCount = users.filter((u) => u.role === 'super_admin').length;
  const adminCount = users.filter((u) => u.role === 'admin').length;
  const trainerCount = users.filter((u) => u.role === 'trainer').length;
  const learnerCount = users.filter((u) => u.role === 'learner').length;
  const pendingInvites = invites.filter((i) => i.status?.toLowerCase() === 'pending').length;

  const publishedQuizzes = orgQuizzes.filter((q) => q.status === 'Published').length;
  const publishedAssignments = orgAssignments.filter((a) => a.status !== 'Draft').length;

  const kpis = [
    {
      label: 'Total Users',
      value: users.length,
      meta: `${activeUsers} active · ${inactiveUsers} inactive`,
      icon: Users,
      tone: 'bg-primary-container text-on-primary-container',
      to: '/settings/team',
    },
    {
      label: 'Admins & Super Admins',
      value: superAdminCount + adminCount,
      meta: `${superAdminCount} super admin · ${adminCount} admin`,
      icon: ShieldCheck,
      tone: 'bg-secondary-container text-on-secondary-container',
      to: '/settings/team',
    },
    {
      label: 'Trainers & Learners',
      value: trainerCount + learnerCount,
      meta: `${trainerCount} trainer · ${learnerCount} learner`,
      icon: Users,
      tone: 'bg-success-container text-on-success-container',
      to: '/settings/team',
    },
    {
      label: 'Pending Invitations',
      value: pendingInvites,
      meta: `Onboarding invites for ${orgName}`,
      icon: Mail,
      tone: 'bg-warning-container text-on-warning-container',
      to: '/settings/team?tab=invitations',
    },
    {
      label: 'Total Courses',
      value: orgCourses.length,
      meta: `${orgCourses.length} courses in ${orgName}`,
      icon: BookOpen,
      tone: 'bg-primary-container text-on-primary-container',
      to: '/courses',
    },
    {
      label: 'Published Quizzes',
      value: publishedQuizzes,
      meta: `Across ${orgCourses.length} courses`,
      icon: HelpCircle,
      tone: 'bg-success-container text-on-success-container',
      to: '/quizzes',
    },
    {
      label: 'Published Assignments',
      value: publishedAssignments,
      meta: `${orgAssignments.length} total across ${orgCourses.length} courses`,
      icon: ClipboardList,
      tone: 'bg-warning-container text-on-warning-container',
      to: orgCourses[0] ? `/courses/${orgCourses[0].id}/assignments` : '/courses',
    },
    {
      label: 'AI Evaluation Runs',
      value: evals.length,
      meta: formatFaithfulness(evals),
      icon: ShieldCheck,
      tone: 'bg-secondary-container text-on-secondary-container',
      to: '/analytics',
    },
  ];

  return (
    <div className="meridian-enter max-w-[1400px] mx-auto px-4 sm:px-6 lg:px-8 py-6 md:py-8 flex flex-col gap-6">
      <section className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <span className="font-label text-label-sm text-on-surface-variant uppercase tracking-wider">
            {orgName} · Super Admin
          </span>
          <h1 className="font-headline text-headline-md md:text-headline-lg text-on-surface mt-0.5">
            Welcome back, {firstName}
          </h1>
          <p className="font-body text-body-md text-on-surface-variant">
            Single-organisation oversight across {orgName} users, roles, invitations, courses, assessments, and AI quality.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <Link
            to="/settings/team?tab=invitations"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded border border-outline-variant bg-surface-container-lowest text-on-surface font-label text-label-md hover:border-primary"
          >
            <UserPlus className="w-4 h-4" aria-hidden="true" />
            Invite Member
          </Link>
          <Link
            to="/settings/team"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-md hover:bg-on-primary-container"
          >
            <Users className="w-4 h-4" aria-hidden="true" />
            Manage Users &amp; Roles
          </Link>
        </div>
      </section>

      {error && (
        <div className="rounded-md border border-error/40 bg-error-container px-4 py-3 text-on-error-container font-body text-body-sm">
          {error}
        </div>
      )}

      {loading ? (
        <div className="py-12 flex items-center justify-center gap-2 text-on-surface-variant font-body">
          <Loader2 className="w-5 h-5 animate-spin" /> Loading live workspace overview...
        </div>
      ) : (
        <>
          <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
            {kpis.map((kpi) => {
              const IconComp = kpi.icon;
              return (
                <Link
                  key={kpi.label}
                  to={kpi.to}
                  className="meridian-card-hover bg-surface-container-lowest border border-outline-variant rounded-md p-5 flex flex-col gap-3"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-label text-label-md text-on-surface-variant">{kpi.label}</span>
                    <span className={`w-9 h-9 rounded flex items-center justify-center shrink-0 ${kpi.tone}`}>
                      <IconComp className="w-4 h-4" aria-hidden="true" />
                    </span>
                  </div>
                  <p className="font-display text-headline-lg text-on-surface tabular-nums">{kpi.value}</p>
                  <p className="font-body text-body-sm text-on-surface-variant truncate">{kpi.meta}</p>
                </Link>
              );
            })}
          </section>

          <section className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="bg-surface-container-lowest border border-outline-variant rounded-md p-5 flex flex-col gap-3">
              <h2 className="font-title text-title-md text-on-surface">
                Organisation &amp; Access Management
              </h2>
              <p className="font-body text-body-sm text-on-surface-variant">
                Manage {orgName} accounts, role assignments (including Super Admin protections enforced by the backend), and pending onboarding invitations.
              </p>
              <div className="flex flex-wrap gap-2 pt-1">
                <Link
                  to="/settings/team"
                  className="px-3.5 py-1.5 rounded border border-outline-variant font-label text-label-sm text-on-surface hover:border-primary"
                >
                  Users &amp; Roles
                </Link>
                <Link
                  to="/settings/team?tab=invitations"
                  className="px-3.5 py-1.5 rounded border border-outline-variant font-label text-label-sm text-on-surface hover:border-primary"
                >
                  Invitations
                </Link>
              </div>
            </div>

            <div className="bg-surface-container-lowest border border-outline-variant rounded-md p-5 flex flex-col gap-3">
              <h2 className="font-title text-title-md text-on-surface">
                Courses, Assessments &amp; Analytics
              </h2>
              <p className="font-body text-body-sm text-on-surface-variant">
                Jump directly to {orgName} courses, quizzes, assignments, analytics, and evaluation suites.
              </p>
              <div className="flex flex-wrap gap-2 pt-1">
                <Link
                  to="/courses"
                  className="px-3.5 py-1.5 rounded border border-outline-variant font-label text-label-sm text-on-surface hover:border-primary"
                >
                  Courses
                </Link>
                <Link
                  to="/quizzes"
                  className="px-3.5 py-1.5 rounded border border-outline-variant font-label text-label-sm text-on-surface hover:border-primary"
                >
                  Quizzes Hub
                </Link>
                <Link
                  to="/analytics"
                  className="px-3.5 py-1.5 rounded border border-outline-variant font-label text-label-sm text-on-surface hover:border-primary"
                >
                  Analytics
                </Link>
              </div>
            </div>
          </section>
        </>
      )}
    </div>
  );
}

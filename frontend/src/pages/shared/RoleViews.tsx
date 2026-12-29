import { Navigate } from 'react-router-dom';
import { useAuth } from '@/context/AuthContext';
import { AdminDashboard } from '@/pages/admin/AdminDashboard';
import { AdminQuizzesHub } from '@/pages/admin/AdminQuizzesHub';
import { OrgSettings } from '@/pages/admin/OrgSettings';
import { TrainerDashboard } from '@/pages/trainer/TrainerDashboard';
import { TrainerAssignments } from '@/pages/trainer/TrainerAssignments';
import { QuizList } from '@/pages/trainer/QuizList';
import { TrainerProfile } from '@/pages/trainer/TrainerProfile';
import { LearnerDashboard } from '@/pages/learner/LearnerDashboard';
import { LearnerAssignments } from '@/pages/learner/LearnerAssignments';
import { LearnerQuizzes } from '@/pages/learner/LearnerQuizzes';
import { LearnerSettings } from '@/pages/learner/LearnerSettings';
import { LIVE } from '@/config';
import { LiveLearnerAssignments } from '@/pages/live/LearnerAssignments';
import { LiveTrainerAssignments } from '@/pages/live/TrainerAssignments';
import { Unauthorized } from '@/pages/errors/Unauthorized';

export function RoleDashboard() {
  const { authenticatedUser, isSuperAdmin, selectedOrgId, isReadOnly, effectiveRole } = useAuth();

  if ((isSuperAdmin && !selectedOrgId && !isReadOnly) || (LIVE && authenticatedUser?.designation === 'Super admin' && !isReadOnly)) {
    return <Navigate to="/platform" replace />;
  }

  if (effectiveRole === 'admin') return <AdminDashboard />;
  if (effectiveRole === 'trainer') return <TrainerDashboard />;
  if (effectiveRole === 'learner') return <LearnerDashboard />;
  return <Unauthorized />;
}

export function RoleAssignments() {
  const { isSuperAdmin, selectedOrgId, isReadOnly, effectiveRole } = useAuth();
  if (isSuperAdmin && !selectedOrgId && !isReadOnly) {
    return <Navigate to="/platform" replace />;
  }
  if (effectiveRole === 'trainer' || effectiveRole === 'admin') {
    return LIVE ? <LiveTrainerAssignments /> : <TrainerAssignments />;
  }
  if (effectiveRole === 'learner') {
    return LIVE ? <LiveLearnerAssignments /> : <LearnerAssignments />;
  }
  return <Unauthorized />;
}

export function RoleQuizzes() {
  const { isSuperAdmin, selectedOrgId, isReadOnly, effectiveRole } = useAuth();
  if (isSuperAdmin && !selectedOrgId && !isReadOnly) {
    return <Navigate to="/platform" replace />;
  }
  // Live: admins manage every quiz, so they get the list with the actions.
  if (effectiveRole === 'admin') return LIVE ? <QuizList global /> : <AdminQuizzesHub />;
  if (effectiveRole === 'trainer') return <QuizList global />;
  if (effectiveRole === 'learner') return <LearnerQuizzes />;
  return <Unauthorized />;
}

export function RoleSettings() {
  const { isSuperAdmin, selectedOrgId, isReadOnly, effectiveRole } = useAuth();
  if (isSuperAdmin && !selectedOrgId && !isReadOnly) {
    return <Navigate to="/platform" replace />;
  }
  if (effectiveRole === 'admin') return <OrgSettings />;
  if (effectiveRole === 'trainer') return <TrainerProfile />;
  if (effectiveRole === 'learner') return <LearnerSettings />;
  return <Unauthorized />;
}

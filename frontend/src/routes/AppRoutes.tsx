import { Navigate, Route, Routes } from 'react-router-dom';
import { ProtectedRoute } from './ProtectedRoute';
import { RoleBasedRoute } from './RoleBasedRoute';
import { SuperAdminRoute } from './SuperAdminRoute';
import { AppLayout } from '@/layouts/AppLayout';

// Auth / Public
import { Landing } from '@/pages/auth/Landing';
import { Login } from '@/pages/auth/Login';
import { Signup } from '@/pages/auth/Signup';
import { AcceptInvitation } from '@/pages/auth/AcceptInvitation';

// Platform (Super Admin)
import { PlatformConsole } from '@/pages/platform/PlatformConsole';
import { AIUsageCost } from '@/pages/platform/AIUsageCost';

// Shared
import { CourseList } from '@/pages/shared/CourseList';
import { CourseDetail } from '@/pages/shared/CourseDetail';
import { RoleAssignments, RoleDashboard, RoleQuizzes, RoleSettings } from '@/pages/shared/RoleViews';

// Admin
import { TeamInvitations } from '@/pages/admin/TeamInvitations';
import { Analytics } from '@/pages/admin/Analytics';

// Trainer
import { MaterialUpload } from '@/pages/trainer/MaterialUpload';
import { Topics } from '@/pages/trainer/Topics';
import { Learners } from '@/pages/trainer/Learners';
import { GenerateQuiz } from '@/pages/trainer/GenerateQuiz';
import { QuizReviewEdit } from '@/pages/trainer/QuizReviewEdit';
import { QuizList } from '@/pages/trainer/QuizList';
import { QuizResults } from '@/pages/trainer/QuizResults';
import { GradeSubmissions } from '@/pages/trainer/GradeSubmissions';
import { AIQualityReport } from '@/pages/trainer/AIQualityReport';
import { TrainerProfile } from '@/pages/trainer/TrainerProfile';

// Learner
import { TakeQuiz } from '@/pages/learner/TakeQuiz';
import { QuizResult } from '@/pages/learner/QuizResult';
import { TutorChat } from '@/pages/learner/TutorChat';
import { Progress } from '@/pages/learner/Progress';
import { HelpCenter } from '@/pages/learner/HelpCenter';

// Pages that work with the real API
import { LIVE } from '@/config';
import { LiveCourseDetail } from '@/pages/live/CourseDetail';
import { LiveGenerateQuiz } from '@/pages/live/GenerateQuiz';
import { LiveGradeSubmissions } from '@/pages/live/GradeSubmissions';
import { LiveMaterials } from '@/pages/live/Materials';
import { LiveQuality } from '@/pages/live/Quality';
import { LiveQuizEdit } from '@/pages/live/QuizEdit';
import { LiveQuizResult } from '@/pages/live/QuizResult';
import { LiveSettings } from '@/pages/live/Settings';
import { LiveSuperAdminHome } from '@/pages/live/SuperAdminHome';
import { LiveTakeQuiz } from '@/pages/live/TakeQuiz';
import { LiveTeam } from '@/pages/live/Team';
import { LiveTopics } from '@/pages/live/Topics';
import { LiveTutor } from '@/pages/live/Tutor';
import { LiveUsage } from '@/pages/live/Usage';
import { ResetPassword } from '@/pages/live/ResetPassword';

// Errors
import { NotFound } from '@/pages/errors/NotFound';
import { Unauthorized } from '@/pages/errors/Unauthorized';

export function AppRoutes() {
  return (
    <Routes>
      {/* Public routes */}
      <Route path="/welcome" element={<Landing />} />
      <Route path="/login" element={<Login />} />
      <Route path="/signup" element={LIVE ? <Navigate to="/login" replace /> : <Signup />} />
      {LIVE && <Route path="/reset-password/:token" element={<ResetPassword />} />}
      <Route path="/invite/:token" element={<AcceptInvitation />} />

      {/* Authenticated shell */}
      <Route element={<ProtectedRoute />}>
        <Route element={<AppLayout />}>
          {/* Super Admin Platform Console */}
          {LIVE ? (
            <Route element={<RoleBasedRoute allowedRoles={['admin']} />}>
              <Route path="/platform" element={<LiveSuperAdminHome />} />
            </Route>
          ) : (
            <Route element={<SuperAdminRoute requirePlatformContext />}>
              <Route path="/platform" element={<PlatformConsole />} />
              <Route path="/platform/usage" element={<AIUsageCost />} />
            </Route>
          )}

          {/* Shared authenticated routes */}
          <Route path="/" element={<RoleDashboard />} />
          <Route path="/courses" element={<CourseList />} />
          <Route path="/courses/:id" element={LIVE ? <LiveCourseDetail /> : <CourseDetail />} />
          <Route path="/quizzes" element={<RoleQuizzes />} />
          <Route path="/settings" element={LIVE ? <LiveSettings /> : <RoleSettings />} />
          <Route path="/courses/:id/assignments" element={<RoleAssignments />} />
          <Route path="/unauthorized" element={<Unauthorized />} />

          {/* Admin-only routes */}
          <Route element={<RoleBasedRoute allowedRoles={['admin']} />}>
            <Route path="/settings/team" element={LIVE ? <LiveTeam /> : <TeamInvitations />} />
            <Route path="/analytics" element={<Analytics />} />
          </Route>

          {/* Live: the backend lets only admins run evaluations and see the AI cost */}
          <Route element={<RoleBasedRoute allowedRoles={LIVE ? ['admin'] : ['trainer', 'admin']} />}>
            <Route path="/courses/:id/evaluation" element={LIVE ? <LiveQuality /> : <AIQualityReport />} />
            {LIVE && <Route path="/usage" element={<LiveUsage />} />}
          </Route>

          {/* Live: staff may open a learner's result and use the tutor themselves */}
          <Route element={<RoleBasedRoute allowedRoles={LIVE ? ['admin', 'trainer', 'learner'] : ['learner']} />}>
            <Route path="/attempts/:id" element={LIVE ? <LiveQuizResult /> : <QuizResult />} />
            <Route path="/courses/:id/tutor" element={LIVE ? <LiveTutor /> : <TutorChat />} />
          </Route>

          {/* Trainer routes. Admins may do everything a trainer may. */}
          <Route element={<RoleBasedRoute allowedRoles={['trainer', 'admin']} />}>
            <Route path="/courses/:id/material" element={LIVE ? <LiveMaterials /> : <MaterialUpload />} />
            <Route path="/courses/:id/topics" element={LIVE ? <LiveTopics /> : <Topics />} />
            <Route path="/courses/:id/learners" element={<Learners />} />
            <Route path="/courses/:id/quizzes/new" element={LIVE ? <LiveGenerateQuiz /> : <GenerateQuiz />} />
            <Route path="/quizzes/:id/edit" element={LIVE ? <LiveQuizEdit /> : <QuizReviewEdit />} />
            <Route path="/courses/:id/quizzes" element={<QuizList />} />
            <Route path="/quizzes/:id/results" element={<QuizResults />} />
            <Route path="/assignments/:id/submissions" element={LIVE ? <LiveGradeSubmissions /> : <GradeSubmissions />} />
            <Route path="/profile" element={LIVE ? <LiveSettings /> : <TrainerProfile />} />
          </Route>

          {/* Learner-only routes */}
          <Route element={<RoleBasedRoute allowedRoles={['learner']} />}>
            <Route path="/quizzes/:id/take" element={LIVE ? <LiveTakeQuiz /> : <TakeQuiz />} />
            <Route path="/progress" element={<Progress />} />
          </Route>

          {/* Shared Help Center */}
          <Route path="/help" element={<HelpCenter />} />

          {/* Convenience redirect */}
          <Route path="/dashboard" element={<Navigate to="/" replace />} />

          {/* Catch-all inside shell */}
          <Route path="*" element={<NotFound />} />
        </Route>
      </Route>
    </Routes>
  );
}

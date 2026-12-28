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

// Errors
import { NotFound } from '@/pages/errors/NotFound';
import { Unauthorized } from '@/pages/errors/Unauthorized';

export function AppRoutes() {
  return (
    <Routes>
      {/* Public routes */}
      <Route path="/welcome" element={<Landing />} />
      <Route path="/login" element={<Login />} />
      <Route path="/signup" element={<Signup />} />
      <Route path="/invite/:token" element={<AcceptInvitation />} />

      {/* Authenticated shell */}
      <Route element={<ProtectedRoute />}>
        <Route element={<AppLayout />}>
          {/* Super Admin Platform Console */}
          <Route element={<SuperAdminRoute requirePlatformContext />}>
            <Route path="/platform" element={<PlatformConsole />} />
            <Route path="/platform/usage" element={<AIUsageCost />} />
          </Route>

          {/* Shared authenticated routes */}
          <Route path="/" element={<RoleDashboard />} />
          <Route path="/courses" element={<CourseList />} />
          <Route path="/courses/:id" element={<CourseDetail />} />
          <Route path="/quizzes" element={<RoleQuizzes />} />
          <Route path="/settings" element={<RoleSettings />} />
          <Route path="/courses/:id/assignments" element={<RoleAssignments />} />
          <Route path="/unauthorized" element={<Unauthorized />} />

          {/* Admin-only routes */}
          <Route element={<RoleBasedRoute allowedRoles={['admin']} />}>
            <Route path="/settings/team" element={<TeamInvitations />} />
            <Route path="/analytics" element={<Analytics />} />
          </Route>

          {/* Trainer-only routes */}
          <Route element={<RoleBasedRoute allowedRoles={['trainer']} />}>
            <Route path="/courses/:id/material" element={<MaterialUpload />} />
            <Route path="/courses/:id/topics" element={<Topics />} />
            <Route path="/courses/:id/learners" element={<Learners />} />
            <Route path="/courses/:id/quizzes/new" element={<GenerateQuiz />} />
            <Route path="/quizzes/:id/edit" element={<QuizReviewEdit />} />
            <Route path="/courses/:id/quizzes" element={<QuizList />} />
            <Route path="/quizzes/:id/results" element={<QuizResults />} />
            <Route path="/assignments/:id/submissions" element={<GradeSubmissions />} />
            <Route path="/courses/:id/evaluation" element={<AIQualityReport />} />
            <Route path="/profile" element={<TrainerProfile />} />
          </Route>

          {/* Learner-only routes */}
          <Route element={<RoleBasedRoute allowedRoles={['learner']} />}>
            <Route path="/quizzes/:id/take" element={<TakeQuiz />} />
            <Route path="/attempts/:id" element={<QuizResult />} />
            <Route path="/courses/:id/tutor" element={<TutorChat />} />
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

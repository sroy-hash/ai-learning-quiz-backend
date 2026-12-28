import { useState } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { Sidebar } from '@/components/navigation/Sidebar';
import { Header } from '@/components/navigation/Header';
import { MobileNavigation } from '@/components/navigation/MobileNavigation';
import { Footer } from '@/components/common/Footer';
import { OrganizationContextBanner } from '@/components/platform/OrganizationContextBanner';
import { ViewAsBanner } from '@/components/platform/ViewAsBanner';
import type { BreadcrumbItem } from '@/components/navigation/Breadcrumbs';
import { useAppData } from '@/context/AppDataContext';

function useBreadcrumbs(): BreadcrumbItem[] {
  const { pathname } = useLocation();
  const { orgCourses, orgQuizzes, orgAssignments } = useAppData();

  if (pathname === '/platform') return [{ label: 'Platform Console' }];
  if (pathname === '/platform/usage') {
    return [{ label: 'Platform Console', to: '/platform' }, { label: 'AI Usage & Cost' }];
  }
  if (pathname === '/') return [{ label: 'Dashboard' }];
  if (pathname === '/courses') return [{ label: 'Courses' }];
  if (pathname === '/quizzes') return [{ label: 'Quizzes' }];
  if (pathname === '/progress') return [{ label: 'My Progress' }];
  if (pathname === '/analytics') return [{ label: 'Analytics' }];
  if (pathname === '/settings/team') return [{ label: 'Administration' }, { label: 'Team & Invitations' }];
  if (pathname === '/settings') return [{ label: 'Settings' }];
  if (pathname === '/profile') return [{ label: 'Trainer Profile' }];
  if (pathname === '/help') return [{ label: 'Help Center' }];

  const courseMatch = pathname.match(/^\/courses\/([^/]+)(?:\/([^/]+)(?:\/([^/]+))?)?/);
  if (courseMatch) {
    const [, courseId, section, sub] = courseMatch;
    const course = orgCourses.find((c) => c.id === courseId);
    const items: BreadcrumbItem[] = [
      { label: 'Courses', to: '/courses' },
      { label: course?.shortTitle ?? courseId, to: `/courses/${courseId}` },
    ];
    if (section === 'material') items.push({ label: 'Materials' });
    else if (section === 'topics') items.push({ label: 'Topics' });
    else if (section === 'learners') items.push({ label: 'Learners' });
    else if (section === 'quizzes' && sub === 'new') {
      items.push({ label: 'Quizzes', to: `/courses/${courseId}/quizzes` });
      items.push({ label: 'Generate Quiz' });
    } else if (section === 'quizzes') items.push({ label: 'Quizzes' });
    else if (section === 'assignments') items.push({ label: 'Assignments' });
    else if (section === 'evaluation') items.push({ label: 'AI Quality Report' });
    else if (section === 'tutor') items.push({ label: 'AI Tutor' });
    return items;
  }

  const quizMatch = pathname.match(/^\/quizzes\/([^/]+)\/(edit|results|take)/);
  if (quizMatch) {
    const [, quizId, action] = quizMatch;
    const quiz = orgQuizzes.find((q) => q.id === quizId);
    return [
      { label: 'Quizzes', to: '/quizzes' },
      { label: quiz?.title ?? quizId },
      { label: action === 'edit' ? 'Review & Edit' : action === 'results' ? 'Results' : 'Take Quiz' },
    ];
  }

  if (pathname.startsWith('/attempts/')) {
    return [{ label: 'Quizzes', to: '/quizzes' }, { label: 'Quiz Result' }];
  }

  const assignMatch = pathname.match(/^\/assignments\/([^/]+)\/submissions/);
  if (assignMatch) {
    const a = orgAssignments.find((x) => x.id === assignMatch[1]);
    return [
      { label: 'Assignments', to: a ? `/courses/${a.courseId}/assignments` : '/courses' },
      { label: a?.title ?? assignMatch[1] },
      { label: 'Grade Submissions' },
    ];
  }

  return [{ label: 'Meridian Learn' }];
}

export function AppLayout() {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const breadcrumbs = useBreadcrumbs();

  return (
    <div className="min-h-screen flex flex-col bg-surface text-on-surface overflow-x-hidden">
      <div className="flex-1 flex min-w-0">
        <aside
          className={`hidden lg:flex shrink-0 sticky top-0 self-start h-screen bg-surface-container-lowest border-r border-outline-variant flex-col p-4 ml-sidebar-transition ${
            collapsed ? 'w-[76px]' : 'w-64'
          }`}
        >
          <Sidebar collapsed={collapsed} onToggleCollapse={() => setCollapsed((c) => !c)} />
        </aside>

        <MobileNavigation open={mobileOpen} onClose={() => setMobileOpen(false)} />

        <div className="flex-1 flex flex-col min-w-0">
          <Header breadcrumbs={breadcrumbs} onOpenMobileMenu={() => setMobileOpen(true)} />
          <OrganizationContextBanner />
          <ViewAsBanner />
          <main className="flex-1 min-w-0">
            <Outlet />
          </main>
        </div>
      </div>

      <Footer />
    </div>
  );
}

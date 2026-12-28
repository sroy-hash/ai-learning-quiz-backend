import { NavLink } from 'react-router-dom';
import { COURSE_TABS } from '@/constants/navigation';
import { useAuth } from '@/context/AuthContext';

export function CourseTabs({ courseId }: { courseId: string }) {
  const { effectiveRole } = useAuth();
  const role = effectiveRole ?? 'learner';
  const tabs = COURSE_TABS.filter((t) => t.roles.includes(role));

  return (
    <nav
      aria-label="Course sections"
      className="bg-surface-container-lowest border-b border-outline-variant px-gutter-md lg:px-gutter-xl flex items-center gap-gutter-lg overflow-x-auto"
    >
      {tabs.map((tab) => (
        <NavLink
          key={tab.id}
          to={tab.path(courseId)}
          end={tab.id === 'overview'}
          className={({ isActive }) =>
            `py-3 border-b-2 font-label text-label-md whitespace-nowrap shrink-0 transition-colors ${
              isActive
                ? 'border-primary text-primary'
                : 'border-transparent text-on-surface-variant hover:text-on-surface'
            }`
          }
        >
          {tab.label}
        </NavLink>
      ))}
    </nav>
  );
}

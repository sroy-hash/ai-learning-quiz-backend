import { NavLink, useLocation, useNavigate } from 'react-router-dom';
import { ChevronLeft, X } from 'lucide-react';
import {
  getNavForRole,
  LIVE_SUPER_ADMIN_NAV,
  PLATFORM_NAV,
  ROLE_LABELS,
  type NavItemConfig,
} from '@/constants/navigation';
import { LIVE } from '@/config';
import { useAppData } from '@/context/AppDataContext';
import { useAuth } from '@/context/AuthContext';
import { Icon } from '@/components/common/Icon';

interface SidebarProps {
  collapsed: boolean;
  onToggleCollapse: () => void;
  mobile?: boolean;
  onCloseMobile?: () => void;
}

export function Sidebar({ collapsed, onToggleCollapse, mobile = false, onCloseMobile }: SidebarProps) {
  const {
    authenticatedUser,
    effectiveUser,
    effectiveRole,
    isSuperAdmin,
    selectedOrgId,
    isReadOnly,
  } = useAuth();
  const { activeOrg, orgCourses, orgAssignments, orgSubmissions, orgQuizzes } = useAppData();
  const location = useLocation();
  const navigate = useNavigate();

  const isPlatformMode = isSuperAdmin && !selectedOrgId && !isReadOnly;
  const isLiveSuperAdmin = LIVE && authenticatedUser?.designation === 'Super admin' && !isReadOnly;
  const isCollapsed = mobile ? false : collapsed;
  const primaryCourseId = orgCourses[0]?.id ?? null;

  const navItems = isPlatformMode
    ? PLATFORM_NAV
    : isLiveSuperAdmin
    ? LIVE_SUPER_ADMIN_NAV
    : effectiveRole
    ? getNavForRole(effectiveRole, primaryCourseId)
    : [];

  const workspaceItems = navItems.filter(
    (i) => !i.section || i.section === 'workspace' || i.section === 'platform'
  );
  const adminItems = navItems.filter((i) => i.section === 'admin');
  const footerItems = navItems.filter((i) => i.section === 'footer');

  const pendingAssignmentsCount = orgAssignments.filter((a) => {
    if (a.status === 'Draft') return false;
    const sub = orgSubmissions.find(
      (s) => s.assignmentId === a.id && s.learnerId === effectiveUser?.id
    );
    return !sub;
  }).length;
  const pendingGradingCount = orgSubmissions.filter((s) => s.status === 'Submitted').length;
  const draftQuizzesCount = orgQuizzes.filter((q) => q.status === 'Draft').length;

  const getBadge = (item: NavItemConfig) => {
    if (item.badgeKey === 'pendingAssignments' && pendingAssignmentsCount > 0)
      return pendingAssignmentsCount;
    if (item.badgeKey === 'pendingGrading' && pendingGradingCount > 0)
      return pendingGradingCount;
    if (item.badgeKey === 'draftQuizzes' && draftQuizzesCount > 0) return draftQuizzesCount;
    return undefined;
  };

  const isActiveItem = (item: NavItemConfig) => {
    if (isPlatformMode) {
      if (item.path === '/platform/usage') {
        return location.pathname === '/platform/usage';
      }
      if (item.anchorId === 'overview') {
        return location.pathname === '/platform' && (!location.hash || location.hash === '#overview');
      }
      if (item.anchorId) {
        return location.pathname === '/platform' && location.hash === `#${item.anchorId}`;
      }
    }

    const cleanPath = item.path.split('?')[0];
    if (item.path.includes('?tab=invitations')) {
      return location.pathname === '/settings/team' && location.search.includes('tab=invitations');
    }
    if (cleanPath === '/settings/team' && location.search.includes('tab=invitations')) {
      return false;
    }
    if (cleanPath === '/') return location.pathname === '/';
    if (location.pathname === cleanPath) return true;
    if (item.matchPrefixes && item.matchPrefixes.length > 0) {
      return item.matchPrefixes.some((prefix) => location.pathname.startsWith(prefix));
    }
    return false;
  };

  const handlePlatformAnchor = (anchorId: string) => {
    if (mobile) onCloseMobile?.();
    if (location.pathname !== '/platform') {
      navigate(anchorId === 'overview' ? '/platform' : `/platform#${anchorId}`);
      window.setTimeout(() => {
        const el = document.getElementById(anchorId);
        el?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }, 60);
      return;
    }
    navigate(anchorId === 'overview' ? '/platform' : `/platform#${anchorId}`, { replace: true });
    const el = document.getElementById(anchorId);
    el?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  const renderLink = (item: NavItemConfig) => {
    const active = isActiveItem(item);
    const badge = getBadge(item);

    if (isPlatformMode && item.anchorId) {
      return (
        <button
          key={item.id}
          type="button"
          onClick={() => handlePlatformAnchor(item.anchorId!)}
          title={isCollapsed ? item.label : undefined}
          aria-current={active ? 'page' : undefined}
          className={`w-full flex items-center gap-3 px-3 py-2 rounded font-label text-label-md transition-colors whitespace-nowrap cursor-pointer ${
            isCollapsed ? 'justify-center px-0' : ''
          } ${
            active
              ? 'bg-primary text-on-primary shadow-sm'
              : 'text-on-surface-variant hover:bg-surface-container-low hover:text-on-surface'
          }`}
        >
          <Icon name={item.icon} className="text-[20px] shrink-0" />
          {!isCollapsed && <span className="truncate flex-1 text-left">{item.label}</span>}
        </button>
      );
    }

    return (
      <NavLink
        key={item.id}
        to={item.path}
        onClick={() => mobile && onCloseMobile?.()}
        title={isCollapsed ? item.label : undefined}
        className={`flex items-center gap-3 px-3 py-2 rounded font-label text-label-md transition-colors whitespace-nowrap ${
          isCollapsed ? 'justify-center px-0' : ''
        } ${
          active
            ? 'bg-primary text-on-primary shadow-sm'
            : item.tintSecondary
            ? 'text-secondary hover:bg-secondary-container/60'
            : 'text-on-surface-variant hover:bg-surface-container-low hover:text-on-surface'
        }`}
      >
        <Icon name={item.icon} className="text-[20px] shrink-0" />
        {!isCollapsed && (
          <>
            <span className="truncate flex-1">{item.label}</span>
            {badge !== undefined && (
              <span
                className={`px-1.5 py-0.5 rounded-full text-[11px] font-label tabular-nums ${
                  active
                    ? 'bg-on-primary/20 text-on-primary'
                    : 'bg-warning-container text-on-warning-container'
                }`}
              >
                {badge}
              </span>
            )}
          </>
        )}
      </NavLink>
    );
  };

  const brandSubtitle = isPlatformMode
    ? 'Super Admin Console'
    : isLiveSuperAdmin
    ? `${activeOrg?.name ?? 'Nisum'} · Super Admin`
    : effectiveRole
    ? ROLE_LABELS[effectiveRole]
    : 'Meridian Learn';

  return (
    <div className="flex flex-col justify-between h-full">
      <div className="flex flex-col gap-6 overflow-y-auto">
        <div
          className={`flex items-center pt-1 ${
            isCollapsed ? 'flex-col gap-2.5 justify-center' : 'justify-between gap-2'
          }`}
        >
          <button
            type="button"
            onClick={() => {
              navigate(isPlatformMode ? '/platform' : '/');
              if (mobile) onCloseMobile?.();
            }}
            className="flex items-center gap-2.5 min-w-0 text-left cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary rounded"
          >
            <span className="w-9 h-9 rounded bg-primary text-on-primary flex items-center justify-center shrink-0">
              <Icon name="school" className="text-[20px]" />
            </span>
            {!isCollapsed && (
              <div className="min-w-0">
                <span className="block font-headline text-title-md text-on-surface leading-tight truncate">
                  Meridian Learn
                </span>
                <span className="block font-body text-[12px] text-on-surface-variant truncate">
                  {brandSubtitle}
                </span>
              </div>
            )}
          </button>

          {mobile ? (
            <button
              type="button"
              onClick={onCloseMobile}
              aria-label="Close navigation menu"
              className="w-8 h-8 rounded border border-outline-variant bg-surface-container-lowest text-on-surface-variant hover:text-on-surface flex items-center justify-center shrink-0 cursor-pointer"
            >
              <X className="w-4 h-4" aria-hidden="true" />
            </button>
          ) : (
            <button
              type="button"
              onClick={onToggleCollapse}
              aria-label={isCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
              aria-expanded={!isCollapsed}
              className="w-7 h-7 rounded border border-outline-variant bg-surface-container-lowest text-on-surface-variant hover:text-primary hover:border-outline flex items-center justify-center shrink-0 cursor-pointer"
            >
              <ChevronLeft
                className={`w-4 h-4 transition-transform duration-200 ${
                  isCollapsed ? 'rotate-180' : ''
                }`}
                aria-hidden="true"
              />
            </button>
          )}
        </div>

        <nav
          aria-label={isPlatformMode ? 'Platform navigation' : 'Primary navigation'}
          className="flex flex-col gap-1"
        >
          {!isCollapsed && (
            <span className="px-3 pb-1 font-label text-[11px] uppercase tracking-wider text-on-surface-variant">
              {isPlatformMode || isLiveSuperAdmin ? 'Platform' : 'Workspace'}
            </span>
          )}
          {workspaceItems.map(renderLink)}
        </nav>

        {adminItems.length > 0 && (
          <nav aria-label="Administration" className="flex flex-col gap-1">
            {!isCollapsed && (
              <span className="px-3 pb-1 font-label text-[11px] uppercase tracking-wider text-on-surface-variant">
                Administration
              </span>
            )}
            {adminItems.map(renderLink)}
          </nav>
        )}
      </div>

      {footerItems.length > 0 && (
        <div className="pt-4 border-t border-outline-variant flex flex-col gap-2">
          {footerItems.map(renderLink)}
        </div>
      )}
    </div>
  );
}

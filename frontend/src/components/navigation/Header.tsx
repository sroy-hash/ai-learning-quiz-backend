import { Menu } from 'lucide-react';
import { Breadcrumbs, type BreadcrumbItem } from './Breadcrumbs';
import { NotificationCenter } from './NotificationCenter';
import { ProfileDropdown } from './ProfileDropdown';
import { OrganizationSwitcher } from '@/components/platform/OrganizationSwitcher';
import { useAuth } from '@/context/AuthContext';

export function Header({
  breadcrumbs,
  onOpenMobileMenu,
}: {
  breadcrumbs: BreadcrumbItem[];
  onOpenMobileMenu: () => void;
}) {
  const { isSuperAdmin, isReadOnly, selectedOrgId } = useAuth();
  const showNotifications = !isReadOnly && !(isSuperAdmin && !selectedOrgId);

  return (
    <header className="sticky top-0 z-30 h-16 bg-surface-container-lowest/95 backdrop-blur-sm border-b border-outline-variant px-gutter-md lg:px-gutter-xl flex items-center justify-between gap-2 sm:gap-4">
      <div className="flex items-center gap-2 sm:gap-3 min-w-0">
        <button
          type="button"
          onClick={onOpenMobileMenu}
          aria-label="Open navigation menu"
          className="lg:hidden inline-flex items-center justify-center w-9 h-9 rounded border border-outline-variant bg-surface-container-lowest text-on-surface hover:border-primary cursor-pointer shrink-0"
        >
          <Menu className="w-4 h-4" aria-hidden="true" />
        </button>
        <Breadcrumbs items={breadcrumbs} />
      </div>

      <div className="flex items-center gap-2 sm:gap-2.5 shrink-0">
        <OrganizationSwitcher />
        {showNotifications && <NotificationCenter />}
        <ProfileDropdown />
      </div>
    </header>
  );
}

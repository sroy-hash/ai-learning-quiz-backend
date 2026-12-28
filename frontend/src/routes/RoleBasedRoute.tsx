import { Navigate, Outlet } from 'react-router-dom';
import { useAuth } from '@/context/AuthContext';
import type { UserRole } from '@/types';

export function RoleBasedRoute({ allowedRoles }: { allowedRoles: UserRole[] }) {
  const { isAuthenticated, effectiveRole, isSuperAdmin, selectedOrgId, isReadOnly } = useAuth();

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  // Super Admin outside an organisation belongs on the Platform Console
  if (isSuperAdmin && !selectedOrgId && !isReadOnly) {
    return <Navigate to="/platform" replace />;
  }

  if (!effectiveRole || !allowedRoles.includes(effectiveRole)) {
    return <Navigate to="/unauthorized" replace />;
  }

  return <Outlet />;
}

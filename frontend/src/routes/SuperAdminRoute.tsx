import { Navigate, Outlet } from 'react-router-dom';
import { useAuth } from '@/context/AuthContext';

export function SuperAdminRoute({
  requirePlatformContext = false,
}: {
  requirePlatformContext?: boolean;
}) {
  const { isAuthenticated, isSuperAdmin, isReadOnly, selectedOrgId } = useAuth();

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  if (!isSuperAdmin) {
    return <Navigate to="/unauthorized" replace />;
  }

  // Prevent privileged platform actions while inspecting a user in read-only View As mode
  if (isReadOnly) {
    return <Navigate to="/" replace />;
  }

  // Block platform-wide analytics while Super Admin is acting inside an organisation Admin context
  if (requirePlatformContext && selectedOrgId !== null) {
    return <Navigate to="/" replace />;
  }

  return <Outlet />;
}

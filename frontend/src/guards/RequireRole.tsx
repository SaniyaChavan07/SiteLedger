import { Navigate, Outlet } from 'react-router-dom';
import { useAuth } from '../auth';
import type { UserRole } from '../types/auth';

interface RequireRoleProps {
  role: UserRole;
  /** Where to send an authenticated user with the wrong role. */
  fallback?: string;
}

/** Must be nested inside <RequireAuth>. Renders <Outlet /> when the
 *  authenticated user's role matches; otherwise redirects to fallback. */
export function RequireRole({ role, fallback }: RequireRoleProps) {
  const { user } = useAuth();

  // user is guaranteed non-null here because RequireAuth is the outer guard
  if (!user || user.role !== role) {
    const dest = fallback ?? '/login';
    return <Navigate to={dest} replace />;
  }

  return <Outlet />;
}

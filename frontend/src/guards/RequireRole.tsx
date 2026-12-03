import { Navigate, Outlet } from 'react-router-dom';
import { useAuth } from '../auth';
import type { UserRole } from '../types/auth';

interface RequireRoleProps {
  role: UserRole;
  /** Where to send a user that is authenticated but has the wrong role.
   *  Defaults to their own dashboard so they are not stuck. */
  fallback?: string;
}

/** Must be nested inside <RequireAuth>. Renders <Outlet /> when the
 *  authenticated user's role matches; otherwise redirects to fallback. */
export function RequireRole({ role, fallback }: RequireRoleProps) {
  const { user } = useAuth();

  // user is guaranteed non-null here because RequireAuth is the outer guard
  if (!user || user.role !== role) {
    const dest = fallback ?? (user?.role === 'ADMIN' ? '/admin' : '/operator');
    return <Navigate to={dest} replace />;
  }

  return <Outlet />;
}

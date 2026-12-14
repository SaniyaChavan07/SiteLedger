import { Navigate } from 'react-router-dom';
import { useAuth } from '../auth';

/** Wraps public-only pages like /login and sends admins to the dashboard. */
export function RedirectIfAuth({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();

  // Still checking session -- render nothing to prevent flash
  if (loading) return null;

  if (user) {
    return <Navigate to='/admin' replace />;
  }

  return <>{children}</>;
}

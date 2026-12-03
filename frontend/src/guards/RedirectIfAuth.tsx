import { Navigate } from 'react-router-dom';
import { useAuth } from '../auth';

/** Wraps public-only pages like /login.
 *  Authenticated users are sent to their role dashboard immediately. */
export function RedirectIfAuth({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();

  // Still checking session -- render nothing to prevent flash
  if (loading) return null;

  if (user) {
    const dest = user.role === 'ADMIN' ? '/admin' : '/operator';
    return <Navigate to={dest} replace />;
  }

  return <>{children}</>;
}

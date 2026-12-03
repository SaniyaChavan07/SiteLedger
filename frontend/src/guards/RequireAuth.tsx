import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '../auth';

/** Wraps protected route subtrees.
 *  - Shows a full-page spinner while the session is being restored.
 *  - Redirects unauthenticated visitors to /login, preserving the intended URL.
 *  - Renders <Outlet /> once a valid session exists. */
export function RequireAuth() {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return <AuthLoadingScreen />;
  }

  if (!user) {
    return <Navigate to='/login' state={{ from: location }} replace />;
  }

  return <Outlet />;
}

function AuthLoadingScreen() {
  return (
    <div style={{
      minHeight: '100vh',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      background: 'var(--color-bg)',
    }}>
      <div style={{ textAlign: 'center', color: 'var(--color-text-secondary)' }}>
        <Spinner />
        <p style={{ marginTop: '12px', fontSize: 'var(--text-sm)' }}>Loading...</p>
      </div>
    </div>
  );
}

function Spinner() {
  return (
    <svg
      width='32'
      height='32'
      viewBox='0 0 32 32'
      fill='none'
      style={{ animation: 'sl-spin 0.8s linear infinite', display: 'inline-block' }}
    >
      <circle cx='16' cy='16' r='13' stroke='var(--color-border)' strokeWidth='3' />
      <path d='M16 3a13 13 0 0 1 13 13' stroke='var(--color-primary)' strokeWidth='3' strokeLinecap='round' />
    </svg>
  );
}

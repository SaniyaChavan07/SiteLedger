import { render, screen, waitFor } from '@testing-library/react';
import type { ReactNode } from 'react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import * as authApi from '../api/authApi';
import { AuthProvider } from '../auth/AuthProvider';
import { RequireAuth } from '../guards/RequireAuth';
import { RequireRole } from '../guards/RequireRole';
import { RedirectIfAuth } from '../guards/RedirectIfAuth';
import {
  clearMockToken,
  MOCK_ADMIN_USER,
  MOCK_OPERATOR_USER,
  setMockToken,
} from './helpers';

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function ProtectedPage() {
  return <div>Protected Content</div>;
}
function LoginPage() {
  return <div>Login Page</div>;
}
function AdminPage() {
  return <div>Admin Dashboard</div>;
}
function OperatorPage() {
  return <div>Operator Dashboard</div>;
}

function renderWithAuth(ui: ReactNode, initialPath = '/') {
  return render(
    <MemoryRouter initialEntries={[initialPath]}>
      <AuthProvider>{ui}</AuthProvider>
    </MemoryRouter>
  );
}

afterEach(() => {
  clearMockToken();
  vi.restoreAllMocks();
  sessionStorage.clear();
});

// ---------------------------------------------------------------------------
// RequireAuth
// ---------------------------------------------------------------------------

describe('RequireAuth', () => {
  it('redirects unauthenticated user to /login', async () => {
    renderWithAuth(
      <Routes>
        <Route path='/login' element={<LoginPage />} />
        <Route element={<RequireAuth />}>
          <Route path='/' element={<ProtectedPage />} />
        </Route>
      </Routes>
    );
    await waitFor(() => {
      expect(screen.queryByText('Login Page')).toBeInTheDocument();
      expect(screen.queryByText('Protected Content')).not.toBeInTheDocument();
    });
  });

  it('renders protected content for authenticated user', async () => {
    setMockToken();
    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_ADMIN_USER);
    renderWithAuth(
      <Routes>
        <Route path='/login' element={<LoginPage />} />
        <Route element={<RequireAuth />}>
          <Route path='/' element={<ProtectedPage />} />
        </Route>
      </Routes>
    );
    await waitFor(() => {
      expect(screen.getByText('Protected Content')).toBeInTheDocument();
    });
  });
});

// ---------------------------------------------------------------------------
// RequireRole
// ---------------------------------------------------------------------------

describe('RequireRole', () => {
  it('allows ADMIN to access admin routes', async () => {
    setMockToken();
    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_ADMIN_USER);
    renderWithAuth(
      <Routes>
        <Route element={<RequireAuth />}>
          <Route element={<RequireRole role='ADMIN' />}>
            <Route path='/' element={<AdminPage />} />
          </Route>
        </Route>
      </Routes>
    );
    await waitFor(() => {
      expect(screen.getByText('Admin Dashboard')).toBeInTheDocument();
    });
  });

  it('allows SITE_OPERATOR to access operator routes', async () => {
    setMockToken();
    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_OPERATOR_USER);
    renderWithAuth(
      <Routes>
        <Route element={<RequireAuth />}>
          <Route element={<RequireRole role='SITE_OPERATOR' />}>
            <Route path='/' element={<OperatorPage />} />
          </Route>
        </Route>
      </Routes>
    );
    await waitFor(() => {
      expect(screen.getByText('Operator Dashboard')).toBeInTheDocument();
    });
  });

  it('redirects SITE_OPERATOR away from ADMIN-only routes', async () => {
    setMockToken();
    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_OPERATOR_USER);
    renderWithAuth(
      <Routes>
        <Route path='/operator' element={<OperatorPage />} />
        <Route element={<RequireAuth />}>
          <Route element={<RequireRole role='ADMIN' fallback='/operator' />}>
            <Route path='/' element={<AdminPage />} />
          </Route>
        </Route>
      </Routes>
    );
    await waitFor(() => {
      expect(screen.queryByText('Admin Dashboard')).not.toBeInTheDocument();
      expect(screen.getByText('Operator Dashboard')).toBeInTheDocument();
    });
  });
});

// ---------------------------------------------------------------------------
// RedirectIfAuth
// ---------------------------------------------------------------------------

describe('RedirectIfAuth', () => {
  it('shows login page for unauthenticated users', async () => {
    renderWithAuth(
      <Routes>
        <Route
          path='/'
          element={
            <RedirectIfAuth>
              <LoginPage />
            </RedirectIfAuth>
          }
        />
        <Route path='/admin' element={<AdminPage />} />
      </Routes>
    );
    await waitFor(() => {
      expect(screen.getByText('Login Page')).toBeInTheDocument();
    });
  });

  it('redirects authenticated ADMIN away from login', async () => {
    setMockToken();
    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_ADMIN_USER);
    renderWithAuth(
      <Routes>
        <Route
          path='/'
          element={
            <RedirectIfAuth>
              <LoginPage />
            </RedirectIfAuth>
          }
        />
        <Route path='/admin' element={<AdminPage />} />
      </Routes>
    );
    await waitFor(() => {
      expect(screen.queryByText('Login Page')).not.toBeInTheDocument();
      expect(screen.getByText('Admin Dashboard')).toBeInTheDocument();
    });
  });

  it('redirects authenticated SITE_OPERATOR to operator dashboard', async () => {
    setMockToken();
    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_OPERATOR_USER);
    renderWithAuth(
      <Routes>
        <Route
          path='/'
          element={
            <RedirectIfAuth>
              <LoginPage />
            </RedirectIfAuth>
          }
        />
        <Route path='/operator' element={<OperatorPage />} />
      </Routes>
    );
    await waitFor(() => {
      expect(screen.queryByText('Login Page')).not.toBeInTheDocument();
      expect(screen.getByText('Operator Dashboard')).toBeInTheDocument();
    });
  });
});

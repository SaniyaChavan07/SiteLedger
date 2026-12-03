import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import * as authApi from '../api/authApi';
import * as dashboardApi from '../api/dashboardApi';
import * as siteApi from '../api/siteApi';
import { AuthProvider } from '../auth/AuthProvider';
import { RequireAuth } from '../guards/RequireAuth';
import { RequireRole } from '../guards/RequireRole';
import { OperatorDashboardPage } from '../pages/OperatorDashboardPage';
import { SitesPage } from '../pages/SitesPage';
import { MOCK_OPERATOR_USER, setMockToken } from './helpers';

afterEach(() => { vi.restoreAllMocks(); sessionStorage.clear(); });

function OperatorDash() { return <div>Operator Dashboard</div>; }

function renderAsOperator(adminPath: string) {
  setMockToken();
  vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_OPERATOR_USER);
  return render(
    <MemoryRouter initialEntries={[adminPath]}>
      <AuthProvider>
        <Routes>
          <Route path='/operator' element={<OperatorDash />} />
          <Route element={<RequireAuth />}>
            <Route element={<RequireRole role='ADMIN' fallback='/operator' />}>
              <Route path='/admin/sites' element={<SitesPage />} />
              <Route path='/admin/users' element={<div>Admin Users</div>} />
            </Route>
          </Route>
        </Routes>
      </AuthProvider>
    </MemoryRouter>
  );
}

describe('Admin route access control', () => {
  it('redirects operator away from /admin/sites', async () => {
    vi.spyOn(siteApi, 'listSites').mockResolvedValue([]);
    renderAsOperator('/admin/sites');
    await waitFor(() => {
      expect(screen.queryByText(/Sites/i)).not.toBeInTheDocument();
      expect(screen.getByText('Operator Dashboard')).toBeInTheDocument();
    });
  });

  it('redirects operator away from /admin/users', async () => {
    renderAsOperator('/admin/users');
    await waitFor(() => {
      expect(screen.queryByText('Admin Users')).not.toBeInTheDocument();
      expect(screen.getByText('Operator Dashboard')).toBeInTheDocument();
    });
  });

  it('operator dashboard contains no financial fields', async () => {
    const spy = vi.spyOn(dashboardApi, 'fetchOperatorDashboard').mockResolvedValue({
      assigned_sites: 1, draft_expenses: 0, submitted_expenses: 0,
      returned_expenses: 0, approved_expenses: 0,
    });
    setMockToken();
    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_OPERATOR_USER);
    render(
      <MemoryRouter><AuthProvider><OperatorDashboardPage /></AuthProvider></MemoryRouter>
    );
    await waitFor(() => expect(spy).toHaveBeenCalled());
    expect(screen.queryByText(/approved_total/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/total_paid/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/outstanding/i)).not.toBeInTheDocument();
  });
});

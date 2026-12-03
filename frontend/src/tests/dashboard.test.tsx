import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import * as dashboardApi from '../api/dashboardApi';
import * as authApi from '../api/authApi';
import { AuthProvider } from '../auth/AuthProvider';
import { AdminDashboardPage } from '../pages/AdminDashboardPage';
import { OperatorDashboardPage } from '../pages/OperatorDashboardPage';
import { MOCK_ADMIN_USER, MOCK_OPERATOR_USER, setMockToken } from './helpers';

function renderAdmin() {
  setMockToken();
  vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_ADMIN_USER);
  return render(
    <MemoryRouter><AuthProvider><AdminDashboardPage /></AuthProvider></MemoryRouter>
  );
}

function renderOperator() {
  setMockToken();
  vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_OPERATOR_USER);
  return render(
    <MemoryRouter><AuthProvider><OperatorDashboardPage /></AuthProvider></MemoryRouter>
  );
}

afterEach(() => { vi.restoreAllMocks(); sessionStorage.clear(); });

describe('AdminDashboardPage', () => {
  it('shows loading dashes initially', () => {
    vi.spyOn(dashboardApi, 'fetchAdminDashboard').mockReturnValue(new Promise(() => {}));
    renderAdmin();
    expect(screen.getAllByText('-').length).toBeGreaterThan(0);
  });

  it('renders stat labels after data loads', async () => {
    vi.spyOn(dashboardApi, 'fetchAdminDashboard').mockResolvedValue({
      total_sites: 5, active_sites: 3, total_expenses: 10,
      pending_approval: 2, approved_total: '50000', total_paid: '20000', total_outstanding: '30000',
    });
    renderAdmin();
    await waitFor(() => expect(screen.getByText('Total Sites')).toBeInTheDocument());
    expect(screen.getByText('Active Sites')).toBeInTheDocument();
    expect(screen.getByText('Pending Approvals')).toBeInTheDocument();
  });

  it('formats INR currency', async () => {
    vi.spyOn(dashboardApi, 'fetchAdminDashboard').mockResolvedValue({
      total_sites: 1, active_sites: 1, total_expenses: 1,
      pending_approval: 0, approved_total: '125000.50', total_paid: '0', total_outstanding: '0',
    });
    renderAdmin();
    await waitFor(() => expect(screen.getByText(/1,25,000/)).toBeInTheDocument());
  });

  it('shows ErrorBanner on API failure', async () => {
    vi.spyOn(dashboardApi, 'fetchAdminDashboard').mockRejectedValue(new Error('Server error'));
    renderAdmin();
    await waitFor(() => expect(screen.getByText('Server error')).toBeInTheDocument());
  });

  it('calls API again on retry click', async () => {
    const spy = vi.spyOn(dashboardApi, 'fetchAdminDashboard').mockRejectedValue(new Error('err'));
    renderAdmin();
    await waitFor(() => screen.getByText('Try again'));
    await userEvent.click(screen.getByText('Try again'));
    expect(spy).toHaveBeenCalledTimes(2);
  });
});

describe('OperatorDashboardPage', () => {
  it('renders operator stat labels', async () => {
    vi.spyOn(dashboardApi, 'fetchOperatorDashboard').mockResolvedValue({
      assigned_sites: 2, draft_expenses: 1, submitted_expenses: 3,
      returned_expenses: 0, approved_expenses: 5,
    });
    renderOperator();
    await waitFor(() => expect(screen.getByText('Assigned Sites')).toBeInTheDocument());
    expect(screen.getByText('Draft')).toBeInTheDocument();
    expect(screen.getByText('Submitted')).toBeInTheDocument();
  });

  it('does not render financial fields', async () => {
    vi.spyOn(dashboardApi, 'fetchOperatorDashboard').mockResolvedValue({
      assigned_sites: 1, draft_expenses: 0, submitted_expenses: 0,
      returned_expenses: 0, approved_expenses: 0,
    });
    renderOperator();
    await waitFor(() => screen.getByText('Assigned Sites'));
    expect(screen.queryByText(/approved_total/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/total_paid/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/outstanding/i)).not.toBeInTheDocument();
  });

  it('shows ErrorBanner on API failure', async () => {
    vi.spyOn(dashboardApi, 'fetchOperatorDashboard').mockRejectedValue(new Error('Operator error'));
    renderOperator();
    await waitFor(() => expect(screen.getByText('Operator error')).toBeInTheDocument());
  });
});

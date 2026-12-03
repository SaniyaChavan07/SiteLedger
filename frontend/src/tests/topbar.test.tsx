import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import * as authApi from '../api/authApi';
import { AuthProvider } from '../auth/AuthProvider';
import { Topbar } from '../layouts/Topbar';
import {
  clearMockToken,
  MOCK_ADMIN_USER,
  MOCK_OPERATOR_USER,
  setMockToken,
} from './helpers';

function renderTopbar() {
  return render(
    <MemoryRouter>
      <AuthProvider>
        <Topbar pageTitle='Dashboard' onMenuToggle={() => {}} />
      </AuthProvider>
    </MemoryRouter>
  );
}

afterEach(() => {
  clearMockToken();
  vi.restoreAllMocks();
  sessionStorage.clear();
});

describe('Topbar profile', () => {
  it('shows initials from full name for admin user', async () => {
    setMockToken();
    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_ADMIN_USER);
    renderTopbar();
    // 'Test Admin' -> 'TA'
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /user menu/i })).toHaveTextContent('TA');
    });
  });

  it('shows initials for operator user', async () => {
    setMockToken();
    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_OPERATOR_USER);
    renderTopbar();
    // 'Test Operator' -> 'TO'
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /user menu/i })).toHaveTextContent('TO');
    });
  });

  it('opens dropdown and shows user info on click', async () => {
    setMockToken();
    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_ADMIN_USER);
    renderTopbar();
    await waitFor(() => screen.getByRole('button', { name: /user menu/i }));
    await userEvent.click(screen.getByRole('button', { name: /user menu/i }));
    expect(screen.getByText('Test Admin')).toBeInTheDocument();
    expect(screen.getByText('admin@example.com')).toBeInTheDocument();
    expect(screen.getByText('Admin')).toBeInTheDocument();
  });

  it('shows role label as Site Operator for SITE_OPERATOR', async () => {
    setMockToken();
    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_OPERATOR_USER);
    renderTopbar();
    await waitFor(() => screen.getByRole('button', { name: /user menu/i }));
    await userEvent.click(screen.getByRole('button', { name: /user menu/i }));
    expect(screen.getByText('Site Operator')).toBeInTheDocument();
  });

  it('calls logout when Sign out is clicked', async () => {
    setMockToken();
    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_ADMIN_USER);
    renderTopbar();
    await waitFor(() => screen.getByRole('button', { name: /user menu/i }));
    await userEvent.click(screen.getByRole('button', { name: /user menu/i }));
    await userEvent.click(screen.getByRole('menuitem', { name: /sign out/i }));
    // After logout the token is cleared
    expect(sessionStorage.getItem('sl_access_token')).toBeNull();
  });

  it('contains no hardcoded profile information', () => {
    // Render without setting a session -- should show 'U' fallback
    render(
      <MemoryRouter>
        <AuthProvider>
          <Topbar pageTitle='Test' onMenuToggle={() => {}} />
        </AuthProvider>
      </MemoryRouter>
    );
    const btn = screen.getByRole('button', { name: /user menu/i });
    expect(btn).not.toHaveTextContent('Admin');
    expect(btn).not.toHaveTextContent('Operator');
  });
});

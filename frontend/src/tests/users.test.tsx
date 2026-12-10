import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import * as userApi from '../api/userApi';
import * as authApi from '../api/authApi';
import { ApiError } from '../api/apiClient';
import { AuthProvider } from '../auth/AuthProvider';
import { UsersPage } from '../pages/UsersPage';
import { UserFormModal } from '../pages/UserFormModal';
import { MOCK_ADMIN_USER, setMockToken } from './helpers';

function wrapper({ children }: { children: React.ReactNode }) {
  setMockToken();
  vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_ADMIN_USER);
  return <MemoryRouter><AuthProvider>{children}</AuthProvider></MemoryRouter>;
}

afterEach(() => { vi.restoreAllMocks(); sessionStorage.clear(); });

const MOCK_USER = {
  id: 10, full_name: 'Jane Doe', email: 'jane@example.com',
  role: 'SITE_OPERATOR', is_active: true, created_at: '2024-01-01T00:00:00Z',
};

describe('UsersPage', () => {
  it('shows user name and role label', async () => {
    vi.spyOn(userApi, 'listUsersPage').mockResolvedValue({ items: [MOCK_USER], total: 1, page: 1, page_size: 10, total_pages: 1 });
    render(<UsersPage />, { wrapper });
    await waitFor(() => expect(screen.getByText('Jane Doe')).toBeInTheDocument());
    expect(screen.getByText('Site Operator')).toBeInTheDocument();
  });

  it('deactivate button is enabled', async () => {
    vi.spyOn(userApi, 'listUsersPage').mockResolvedValue({ items: [MOCK_USER], total: 1, page: 1, page_size: 10, total_pages: 1 });
    render(<UsersPage />, { wrapper });
    await waitFor(() => screen.getByText('Jane Doe'));
    const btn = screen.getByRole('button', { name: /deactivate/i });
    expect(btn).toBeEnabled();
  });
});

describe('UserFormModal', () => {
  it('shows 409 email collision error', async () => {
    vi.spyOn(userApi, 'createUser').mockRejectedValue(new ApiError('Email already registered', 409));
    render(<MemoryRouter><UserFormModal onClose={() => {}} onSuccess={() => {}} /></MemoryRouter>);
    await userEvent.type(screen.getByLabelText('Full Name'), 'Jane Doe');
    await userEvent.type(screen.getByLabelText('Email'), 'jane@example.com');
    await userEvent.type(screen.getByLabelText('Password'), 'password123');
    await userEvent.click(screen.getByText('Create User'));
    expect(await screen.findByText('Email already registered')).toBeInTheDocument();
  });

  it('calls onSuccess on successful creation', async () => {
    vi.spyOn(userApi, 'createUser').mockResolvedValue(MOCK_USER);
    const onSuccess = vi.fn();
    render(<MemoryRouter><UserFormModal onClose={() => {}} onSuccess={onSuccess} /></MemoryRouter>);
    await userEvent.type(screen.getByLabelText('Full Name'), 'Jane Doe');
    await userEvent.type(screen.getByLabelText('Email'), 'jane@example.com');
    await userEvent.type(screen.getByLabelText('Password'), 'password123');
    await userEvent.click(screen.getByText('Create User'));
    await waitFor(() => expect(onSuccess).toHaveBeenCalled());
  });
});

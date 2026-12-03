import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import * as authApi from '../api/authApi';
import { ApiError } from '../api/apiClient';
import { AuthProvider } from '../auth/AuthProvider';
import { LoginPage } from '../pages/LoginPage';
import { MOCK_ADMIN_USER, MOCK_TOKEN } from './helpers';

function renderLogin() {
  return render(
    <MemoryRouter>
      <AuthProvider>
        <LoginPage />
      </AuthProvider>
    </MemoryRouter>
  );
}

describe('LoginPage -- validation', () => {
  afterEach(() => vi.restoreAllMocks());

  it('shows error when email is empty', async () => {
    renderLogin();
    fireEvent.click(screen.getByRole('button', { name: /sign in/i }));
    expect(await screen.findByText(/email address is required/i)).toBeInTheDocument();
  });

  it('shows error when password is empty', async () => {
    renderLogin();
    await userEvent.type(screen.getByLabelText(/email address/i), 'test@example.com');
    fireEvent.click(screen.getByRole('button', { name: /sign in/i }));
    expect(await screen.findByText(/password is required/i)).toBeInTheDocument();
  });

  it('shows error for invalid email format', async () => {
    renderLogin();
    await userEvent.type(screen.getByLabelText(/email address/i), 'notanemail');
    fireEvent.click(screen.getByRole('button', { name: /sign in/i }));
    expect(await screen.findByText(/valid email/i)).toBeInTheDocument();
  });
});

describe('LoginPage -- API integration', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    sessionStorage.clear();
  });

  it('shows loading state during submission', async () => {
    // Never resolves so we can observe the loading state
    vi.spyOn(authApi, 'loginRequest').mockReturnValue(new Promise(() => {}));
    renderLogin();
    await userEvent.type(screen.getByLabelText(/email address/i), 'admin@example.com');
    await userEvent.type(screen.getByLabelText('Password'), 'password123');
    fireEvent.click(screen.getByRole('button', { name: /sign in/i }));
    expect(await screen.findByText(/signing in/i)).toBeInTheDocument();
  });

  it('shows invalid credentials error on 401', async () => {
    vi.spyOn(authApi, 'loginRequest').mockRejectedValue(
      new ApiError('Invalid credentials', 401)
    );
    renderLogin();
    await userEvent.type(screen.getByLabelText(/email address/i), 'admin@example.com');
    await userEvent.type(screen.getByLabelText('Password'), 'wrongpassword');
    fireEvent.click(screen.getByRole('button', { name: /sign in/i }));
    expect(await screen.findByText(/invalid credentials/i)).toBeInTheDocument();
  });

  it('shows connection error when backend is unavailable', async () => {
    vi.spyOn(authApi, 'loginRequest').mockRejectedValue(new TypeError('Failed to fetch'));
    renderLogin();
    await userEvent.type(screen.getByLabelText(/email address/i), 'admin@example.com');
    await userEvent.type(screen.getByLabelText('Password'), 'anypassword');
    fireEvent.click(screen.getByRole('button', { name: /sign in/i }));
    expect(await screen.findByText(/cannot reach the server/i)).toBeInTheDocument();
  });

  it('succeeds and login is called with correct credentials', async () => {
    vi.spyOn(authApi, 'loginRequest').mockResolvedValue(MOCK_TOKEN);
    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_ADMIN_USER);
    renderLogin();
    await userEvent.type(screen.getByLabelText(/email address/i), 'admin@example.com');
    await userEvent.type(screen.getByLabelText('Password'), 'correctpassword');
    fireEvent.click(screen.getByRole('button', { name: /sign in/i }));
    await waitFor(() => {
      expect(authApi.loginRequest).toHaveBeenCalledWith(expect.objectContaining({ email: 'admin@example.com', password: 'correctpassword' }));
    });
  });

  it('show/hide password toggle works', async () => {
    renderLogin();
    const passwordInput = screen.getByLabelText(/^password$/i);
    expect(passwordInput).toHaveAttribute('type', 'password');
    const toggleBtn = screen.getByRole('button', { name: /show password/i });
    await userEvent.click(toggleBtn);
    expect(passwordInput).toHaveAttribute('type', 'text');
    await userEvent.click(screen.getByRole('button', { name: /hide password/i }));
    expect(passwordInput).toHaveAttribute('type', 'password');
  });
});

import { act, renderHook, waitFor } from '@testing-library/react';
import type { ReactNode } from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import * as authApi from '../api/authApi';
import { clearToken, getToken, setToken } from '../api/apiClient';
import { AuthProvider } from '../auth/AuthProvider';
import { useAuth } from '../auth/useAuth';
import {
  clearMockToken,
  MOCK_ADMIN_USER,
  MOCK_INACTIVE_USER,
  MOCK_OPERATOR_USER,
  MOCK_TOKEN,
  setMockToken,
} from './helpers';

// Wrapper that provides BrowserRouter context
function wrapper({ children }: { children: ReactNode }) {
  return <MemoryRouter><AuthProvider>{children}</AuthProvider></MemoryRouter>;
}

describe('Session restoration', () => {
  afterEach(() => {
    clearMockToken();
    vi.restoreAllMocks();
  });

  it('loading becomes false with no token and user stays null', async () => {
    const { result } = renderHook(() => useAuth(), { wrapper });
    // loading may resolve synchronously in jsdom -- just assert final state
    await waitFor(() => expect(result.current.loading).toBe(false));
    expect(result.current.user).toBeNull();
  });

  it('restores user when token + /me succeed', async () => {
    setMockToken();
    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_ADMIN_USER);
    const { result } = renderHook(() => useAuth(), { wrapper });
    await waitFor(() => expect(result.current.loading).toBe(false));
    expect(result.current.user).toMatchObject({ email: 'admin@example.com', role: 'ADMIN' });
  });

  it('clears session when token is invalid (401)', async () => {
    setMockToken('bad-token');
    vi.spyOn(authApi, 'fetchCurrentUser').mockRejectedValue(new Error('401'));
    const { result } = renderHook(() => useAuth(), { wrapper });
    await waitFor(() => expect(result.current.loading).toBe(false));
    expect(result.current.user).toBeNull();
    expect(getToken()).toBeNull();
  });

  it('clears session for inactive user', async () => {
    setMockToken();
    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_INACTIVE_USER);
    const { result } = renderHook(() => useAuth(), { wrapper });
    await waitFor(() => expect(result.current.loading).toBe(false));
    expect(result.current.user).toBeNull();
    expect(getToken()).toBeNull();
  });
});

describe('login()', () => {
  afterEach(() => {
    clearMockToken();
    vi.restoreAllMocks();
  });

  it('stores token and sets user on success', async () => {
    vi.spyOn(authApi, 'loginRequest').mockResolvedValue(MOCK_TOKEN);
    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_ADMIN_USER);
    const { result } = renderHook(() => useAuth(), { wrapper });
    await waitFor(() => expect(result.current.loading).toBe(false));

    await act(async () => {
      await result.current.login('admin@example.com', 'secret');
    });

    expect(getToken()).toBe('mock.jwt.token');
    expect(result.current.user?.email).toBe('admin@example.com');
  });

  it('stores token for SITE_OPERATOR', async () => {
    vi.spyOn(authApi, 'loginRequest').mockResolvedValue(MOCK_TOKEN);
    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_OPERATOR_USER);
    const { result } = renderHook(() => useAuth(), { wrapper });
    await waitFor(() => expect(result.current.loading).toBe(false));

    await act(async () => {
      await result.current.login('operator@example.com', 'secret');
    });

    expect(result.current.user?.role).toBe('SITE_OPERATOR');
  });

  it('throws and clears token for inactive user after login', async () => {
    vi.spyOn(authApi, 'loginRequest').mockResolvedValue(MOCK_TOKEN);
    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_INACTIVE_USER);
    const { result } = renderHook(() => useAuth(), { wrapper });
    await waitFor(() => expect(result.current.loading).toBe(false));

    await expect(
      act(() => result.current.login('inactive@example.com', 'secret'))
    ).rejects.toThrow('Account is disabled');

    expect(getToken()).toBeNull();
  });

  it('propagates API errors (invalid credentials)', async () => {
    const { ApiError } = await import('../api/apiClient');
    vi.spyOn(authApi, 'loginRequest').mockRejectedValue(
      new ApiError('Invalid credentials', 401)
    );
    const { result } = renderHook(() => useAuth(), { wrapper });
    await waitFor(() => expect(result.current.loading).toBe(false));

    await expect(
      act(() => result.current.login('wrong@example.com', 'bad'))
    ).rejects.toMatchObject({ status: 401 });
  });
});

describe('logout()', () => {
  afterEach(() => {
    clearMockToken();
    vi.restoreAllMocks();
  });

  it('clears token and user state', async () => {
    setMockToken();
    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_ADMIN_USER);
    const { result } = renderHook(() => useAuth(), { wrapper });
    await waitFor(() => expect(result.current.user).not.toBeNull());

    act(() => result.current.logout());

    expect(getToken()).toBeNull();
    expect(result.current.user).toBeNull();
  });
});

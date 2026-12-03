import type { RenderResult } from '@testing-library/react';
import { render } from '@testing-library/react';
import type { ReactElement } from 'react';
import { MemoryRouter } from 'react-router-dom';
import type { AuthUser, TokenResponse } from '../types/auth';
import { AuthProvider } from '../auth/AuthProvider';
import * as authApi from '../api/authApi';
import { vi } from 'vitest';

export const MOCK_TOKEN: TokenResponse = {
  access_token: 'mock.jwt.token',
  token_type: 'bearer',
  expires_at: '2099-01-01T00:00:00Z',
};

export const MOCK_ADMIN_USER: AuthUser = {
  id: 1,
  full_name: 'Test Admin',
  email: 'admin@example.com',
  role: 'ADMIN',
  is_active: true,
  created_at: '2024-01-01T00:00:00Z',
};

export const MOCK_OPERATOR_USER: AuthUser = {
  id: 2,
  full_name: 'Test Operator',
  email: 'operator@example.com',
  role: 'SITE_OPERATOR',
  is_active: true,
  created_at: '2024-01-01T00:00:00Z',
};

export const MOCK_INACTIVE_USER: AuthUser = {
  ...MOCK_ADMIN_USER,
  id: 3,
  is_active: false,
  email: 'inactive@example.com',
};

export function setMockToken(token = 'mock.jwt.token') {
  sessionStorage.setItem('sl_access_token', token);
}

export function clearMockToken() {
  sessionStorage.removeItem('sl_access_token');
}

interface RenderOptions {
  path?: string;
  user?: AuthUser;
}

export function renderWithProviders(
  ui: ReactElement,
  opts: RenderOptions = {}
): RenderResult {
  const { path = '/', user = MOCK_ADMIN_USER } = opts;
  setMockToken();
  vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(user);
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>{ui}</AuthProvider>
    </MemoryRouter>
  );
}

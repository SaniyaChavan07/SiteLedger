/** Auth-specific API calls.
 *  Keeps all auth network logic in one place, separate from context. */

import { apiFetch } from './apiClient';
import type { AuthUser, TokenResponse } from '../types/auth';

export interface LoginPayload {
  email: string;
  password: string;
}

/** POST /api/v1/auth/login */
export async function loginRequest(payload: LoginPayload): Promise<TokenResponse> {
  return apiFetch<TokenResponse>('/api/v1/auth/login', {
    method: 'POST',
    auth: false, // no token needed for login
    body: JSON.stringify(payload),
  });
}

/** GET /api/v1/auth/me -- requires a valid token already stored */
export async function fetchCurrentUser(): Promise<AuthUser> {
  return apiFetch<AuthUser>('/api/v1/auth/me', { auth: true });
}

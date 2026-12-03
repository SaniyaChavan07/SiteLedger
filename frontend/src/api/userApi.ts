import { apiFetch } from './apiClient';
import type { UserCreate, UserOut } from '../types/models';

export function listUsers(): Promise<UserOut[]> {
  return apiFetch<UserOut[]>('/api/v1/users');
}

export function createUser(payload: UserCreate): Promise<UserOut> {
  return apiFetch<UserOut>('/api/v1/users', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

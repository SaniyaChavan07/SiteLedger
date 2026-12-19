import { apiFetch } from './apiClient';
import type { UserCreate, UserOut } from '../types/models';
import type { Paginated, PaginationQuery } from '../types/pagination';

export function listUsers(): Promise<UserOut[]> {
  return apiFetch<Paginated<UserOut>>('/api/v1/users?page_size=100').then((page) => page.items);
}

export function listUsersPage(query: PaginationQuery & { search?: string; status?: boolean; site_id?: number }): Promise<Paginated<UserOut>> {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== '') params.set(key, String(value));
  }
  return apiFetch(`/api/v1/users?${params.toString()}`);
}

export function createUser(payload: UserCreate): Promise<UserOut> {
  return apiFetch<UserOut>('/api/v1/users', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function deactivateUser(userId: number): Promise<UserOut> {
  return apiFetch(`/api/v1/users/${userId}/deactivate`, { method: 'PATCH' });
}

export function reactivateUser(userId: number): Promise<UserOut> {
  return apiFetch(`/api/v1/users/${userId}/reactivate`, { method: 'PATCH' });
}


import { apiFetch } from './apiClient';
import type { CategoryCreate, CategoryOut } from '../types/models';

export function listCategories(): Promise<CategoryOut[]> {
  return apiFetch<CategoryOut[]>('/api/v1/expense-categories');
}

export function createCategory(payload: CategoryCreate): Promise<CategoryOut> {
  return apiFetch<CategoryOut>('/api/v1/expense-categories', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

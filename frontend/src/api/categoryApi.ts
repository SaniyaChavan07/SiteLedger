import { apiFetch } from './apiClient';
import type { CategoryCreate, CategoryOut } from '../types/models';
import type { Paginated, PaginationQuery } from '../types/pagination';

export function listCategories(): Promise<CategoryOut[]> {
  return apiFetch<Paginated<CategoryOut>>('/api/v1/expense-categories?page_size=100').then((page) => page.items);
}

export function listCategoriesPage(query: PaginationQuery & { search?: string; status?: boolean }): Promise<Paginated<CategoryOut>> {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== '') params.set(key, String(value));
  }
  return apiFetch(`/api/v1/expense-categories?${params.toString()}`);
}

export function createCategory(payload: CategoryCreate): Promise<CategoryOut> {
  return apiFetch<CategoryOut>('/api/v1/expense-categories', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function updateCategory(categoryId: number, payload: CategoryCreate): Promise<CategoryOut> {
  return apiFetch<CategoryOut>('/api/v1/expense-categories/' + categoryId, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

export function deleteCategory(categoryId: number): Promise<void> {
  return apiFetch<void>('/api/v1/expense-categories/' + categoryId, { method: 'DELETE' });
}

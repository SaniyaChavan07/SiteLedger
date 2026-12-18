import { apiFetch } from './apiClient';
import type { SupplierCreate, SupplierOut, SupplierUpdate } from '../types/models';
import type { Paginated, PaginationQuery } from '../types/pagination';

export function listSuppliers(): Promise<SupplierOut[]> {
  return apiFetch<Paginated<SupplierOut>>('/api/v1/suppliers?page_size=100').then((page) => page.items);
}

export function listSuppliersPage(query: PaginationQuery & { search?: string; status?: boolean }): Promise<Paginated<SupplierOut>> {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== '') params.set(key, String(value));
  }
  return apiFetch(`/api/v1/suppliers?${params.toString()}`);
}

export function createSupplier(payload: SupplierCreate): Promise<SupplierOut> {
  return apiFetch<SupplierOut>('/api/v1/suppliers', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function updateSupplier(supplierId: number, payload: SupplierUpdate): Promise<SupplierOut> {
  return apiFetch<SupplierOut>('/api/v1/suppliers/' + supplierId, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

export function deleteSupplier(supplierId: number): Promise<void> {
  return apiFetch<void>('/api/v1/suppliers/' + supplierId, { method: 'DELETE' });
}

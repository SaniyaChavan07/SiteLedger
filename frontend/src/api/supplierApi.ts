import { apiFetch } from './apiClient';
import type { SupplierCreate, SupplierOut, SupplierUpdate } from '../types/models';

export function listSuppliers(): Promise<SupplierOut[]> {
  return apiFetch<SupplierOut[]>('/api/v1/suppliers');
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

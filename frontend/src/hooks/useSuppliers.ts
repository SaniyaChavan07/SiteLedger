import { useCallback } from 'react';
import { listSuppliers } from '../api/supplierApi';
import type { SupplierOut } from '../types/models';
import { useFetch } from './useFetch';
import type { FetchState } from './useFetch';

export function useSuppliers(): FetchState<SupplierOut[]> {
  const fetcher = useCallback(() => listSuppliers(), []);
  return useFetch<SupplierOut[]>(fetcher);
}

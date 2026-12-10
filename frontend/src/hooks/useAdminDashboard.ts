import { useCallback } from 'react';
import { fetchAdminDashboard } from '../api/dashboardApi';
import type { AdminDashboardData } from '../types/models';
import { useFetch } from './useFetch';
import type { FetchState } from './useFetch';

export function useAdminDashboard(): FetchState<AdminDashboardData> {
  const fetcher = useCallback(() => fetchAdminDashboard(), []);
  return useFetch<AdminDashboardData>(fetcher);
}

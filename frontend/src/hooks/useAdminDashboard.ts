import { useCallback } from 'react';
import { fetchAdminDashboard, fetchAdminCharts } from '../api/dashboardApi';
import type { DashboardFilters } from '../api/dashboardApi';
import type { AdminChartData, AdminDashboardData } from '../types/dashboard';
import { useFetch } from './useFetch';
import type { FetchState } from './useFetch';

export function useAdminDashboard(filters: DashboardFilters): FetchState<AdminDashboardData> {
  const fetcher = useCallback(() => fetchAdminDashboard(filters), [filters]);
  return useFetch<AdminDashboardData>(fetcher, [filters]);
}

export function useAdminCharts(filters: DashboardFilters): FetchState<AdminChartData> {
  const fetcher = useCallback(() => fetchAdminCharts(filters), [filters]);
  return useFetch<AdminChartData>(fetcher, [filters]);
}

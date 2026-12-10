import { useCallback } from 'react';
import { fetchOperatorCharts, fetchOperatorDashboard } from '../api/dashboardApi';
import type { DashboardFilters } from '../api/dashboardApi';
import type { OperatorChartData, OperatorDashboardData } from '../types/dashboard';
import { useFetch } from './useFetch';
import type { FetchState } from './useFetch';

export function useOperatorDashboard(filters: DashboardFilters): FetchState<OperatorDashboardData> {
  const fetcher = useCallback(() => fetchOperatorDashboard(filters), [filters]);
  return useFetch<OperatorDashboardData>(fetcher, [filters]);
}

export function useOperatorCharts(filters: DashboardFilters): FetchState<OperatorChartData> {
  const fetcher = useCallback(() => fetchOperatorCharts(filters), [filters]);
  return useFetch<OperatorChartData>(fetcher, [filters]);
}

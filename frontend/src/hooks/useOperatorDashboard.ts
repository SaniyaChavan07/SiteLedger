import { useCallback } from 'react';
import { fetchOperatorDashboard } from '../api/dashboardApi';
import type { OperatorDashboardData } from '../types/models';
import { useFetch } from './useFetch';
import type { FetchState } from './useFetch';

export function useOperatorDashboard(): FetchState<OperatorDashboardData> {
  const fetcher = useCallback(() => fetchOperatorDashboard(), []);
  return useFetch<OperatorDashboardData>(fetcher);
}

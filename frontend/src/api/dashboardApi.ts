import { apiFetch } from './apiClient';
import { queryString } from './query';
import type {
  AdminChartData,
  AdminDashboardData,
  OperatorChartData,
  OperatorDashboardData,
} from '../types/dashboard';

export interface DashboardFilters {
  date_from?: string;
  date_to?: string;
  site_id?: number;
  category_id?: number;
  supplier_id?: number;
}

export function fetchAdminDashboard(filters: DashboardFilters = {}): Promise<AdminDashboardData> {
  return apiFetch(`/api/v1/dashboard/admin${queryString(filters)}`);
}

export function fetchAdminCharts(filters: DashboardFilters = {}): Promise<AdminChartData> {
  return apiFetch(`/api/v1/dashboard/admin/charts${queryString(filters)}`);
}

export function fetchOperatorDashboard(filters: DashboardFilters = {}): Promise<OperatorDashboardData> {
  return apiFetch(`/api/v1/dashboard/operator${queryString(filters)}`);
}

export function fetchOperatorCharts(filters: DashboardFilters = {}): Promise<OperatorChartData> {
  return apiFetch(`/api/v1/dashboard/operator/charts${queryString(filters)}`);
}

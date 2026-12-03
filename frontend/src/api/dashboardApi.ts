import { apiFetch } from './apiClient';
import type { AdminDashboardData, OperatorDashboardData } from '../types/models';

export function fetchAdminDashboard(): Promise<AdminDashboardData> {
  return apiFetch<AdminDashboardData>('/api/v1/dashboard/admin');
}

export function fetchOperatorDashboard(): Promise<OperatorDashboardData> {
  return apiFetch<OperatorDashboardData>('/api/v1/dashboard/operator');
}

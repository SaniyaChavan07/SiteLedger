import { apiFetch } from './apiClient';
import { queryString } from './query';
import type {
  AdminChartData,
  AdminDashboardData,
  AdminDashboardPageData,
  RecentExpenseData,
  RecentPaymentData,
  SiteCardData,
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

export function fetchAdminDashboardPage(filters: DashboardFilters = {}): Promise<AdminDashboardPageData> {
  return apiFetch(`/api/v1/dashboard/admin/consolidated${queryString(filters)}`, {
    cacheTtlMs: 30_000,
  });
}

export function fetchAdminCharts(filters: DashboardFilters = {}): Promise<AdminChartData> {
  return apiFetch(`/api/v1/dashboard/admin/charts${queryString(filters)}`);
}

export function fetchAdminSiteCards(): Promise<SiteCardData[]> {
  return apiFetch('/api/v1/dashboard/admin/site-cards');
}

export function fetchRecentExpenses(): Promise<RecentExpenseData[]> {
  return apiFetch('/api/v1/dashboard/admin/recent-expenses');
}

export function fetchRecentPayments(): Promise<RecentPaymentData[]> {
  return apiFetch('/api/v1/dashboard/admin/recent-payments');
}

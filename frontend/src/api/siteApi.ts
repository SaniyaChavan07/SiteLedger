import { apiFetch } from './apiClient';
import type { SiteCreate, SiteOut, SiteUpdate, SiteFinancialSummaryOut } from '../types/models';
import type { Paginated, PaginationQuery } from '../types/pagination';
import type { AdminExpenseOut } from '../types/expenses';
import type { SiteSummaryOut, TimelineEventOut } from '../types/models';

export function listSites(): Promise<SiteOut[]> {
  return apiFetch<Paginated<SiteOut>>('/api/v1/sites?page_size=100').then((page) => page.items);
}

export function listSitesPage(query: PaginationQuery & { search?: string; status?: boolean; site_type_id?: number }): Promise<Paginated<SiteOut>> {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== '') params.set(key, String(value));
  }
  return apiFetch(`/api/v1/sites?${params.toString()}`);
}

export function getSite(siteId: number): Promise<SiteOut> {
  return apiFetch<SiteOut>('/api/v1/sites/' + siteId);
}

export function createSite(payload: SiteCreate): Promise<SiteOut> {
  return apiFetch<SiteOut>('/api/v1/sites', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function updateSite(siteId: number, payload: SiteUpdate): Promise<SiteOut> {
  return apiFetch<SiteOut>('/api/v1/sites/' + siteId, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

export function deactivateSite(siteId: number): Promise<SiteOut> {
  return apiFetch<SiteOut>('/api/v1/sites/' + siteId + '/deactivate', { method: 'PATCH' });
}

export function activateSite(siteId: number): Promise<SiteOut> {
  return apiFetch<SiteOut>('/api/v1/sites/' + siteId + '/activate', { method: 'PATCH' });
}

export function deleteSite(siteId: number): Promise<void> {
  return apiFetch<void>('/api/v1/sites/' + siteId, { method: 'DELETE' });
}

export function listSiteExpenses<T = AdminExpenseOut>(siteId: number, query: PaginationQuery): Promise<Paginated<T>> {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== '') params.set(key, String(value));
  }
  return apiFetch(`/api/v1/sites/${siteId}/expenses?${params.toString()}`);
}

export function getSiteSummary(siteId: number): Promise<SiteSummaryOut> {
  return apiFetch(`/api/v1/sites/${siteId}/summary`);
}

export function getSiteFinancialSummary(siteId: number): Promise<SiteFinancialSummaryOut> {
  return apiFetch(`/api/v1/sites/${siteId}/financial-summary`);
}

export function listSiteActivity(siteId: number, query: PaginationQuery): Promise<Paginated<TimelineEventOut>> {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== '') params.set(key, String(value));
  }
  return apiFetch(`/api/v1/sites/${siteId}/activity?${params.toString()}`);
}

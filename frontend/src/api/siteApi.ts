import { apiFetch } from './apiClient';
import type { SiteCreate, SiteOut, SiteUpdate } from '../types/models';

export function listSites(): Promise<SiteOut[]> {
  return apiFetch<SiteOut[]>('/api/v1/sites');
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

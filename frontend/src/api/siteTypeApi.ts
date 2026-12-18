import { apiFetch } from './apiClient';

export interface SiteTypeItem {
  id: number;
  name: string;
  is_active: boolean;
}

export async function listSiteTypes(): Promise<SiteTypeItem[]> {
  return apiFetch<SiteTypeItem[]>('/api/v1/site-types');
}

export async function createSiteType(payload: { name: string }): Promise<SiteTypeItem> {
  return apiFetch<SiteTypeItem>('/api/v1/site-types', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

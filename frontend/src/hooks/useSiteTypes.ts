import { useCallback } from 'react';
import { listSiteTypes } from '../api/siteTypeApi';
import type { SiteTypeItem } from '../api/siteTypeApi';
import { useFetch } from './useFetch';

export function useSiteTypes() {
  const fetcher = useCallback(() => listSiteTypes(), []);
  return useFetch<SiteTypeItem[]>(fetcher);
}

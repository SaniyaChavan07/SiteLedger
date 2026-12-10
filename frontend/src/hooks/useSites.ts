import { useCallback } from 'react';
import { listSites } from '../api/siteApi';
import type { SiteOut } from '../types/models';
import { useFetch } from './useFetch';
import type { FetchState } from './useFetch';

export function useSites(): FetchState<SiteOut[]> {
  const fetcher = useCallback(() => listSites(), []);
  return useFetch<SiteOut[]>(fetcher);
}

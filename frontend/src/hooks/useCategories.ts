import { useCallback } from 'react';
import { listCategories } from '../api/categoryApi';
import type { CategoryOut } from '../types/models';
import { useFetch } from './useFetch';
import type { FetchState } from './useFetch';

export function useCategories(): FetchState<CategoryOut[]> {
  const fetcher = useCallback(() => listCategories(), []);
  return useFetch<CategoryOut[]>(fetcher);
}

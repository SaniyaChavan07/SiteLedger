import { useCallback } from 'react';
import { listUsers } from '../api/userApi';
import type { UserOut } from '../types/models';
import { useFetch } from './useFetch';
import type { FetchState } from './useFetch';

export function useUsers(): FetchState<UserOut[]> {
  const fetcher = useCallback(() => listUsers(), []);
  return useFetch<UserOut[]>(fetcher);
}

import { useCallback } from 'react';
import { listExpenses } from '../api/expenseApi';
import type { AdminExpenseOut } from '../types/expenses';
import { useFetch } from './useFetch';
import type { FetchState } from './useFetch';

/** Lists all expenses for administrator tools. */
export function useExpenses(): FetchState<AdminExpenseOut[]> {
  const fetcher = useCallback(() => listExpenses(), []);
  return useFetch<AdminExpenseOut[]>(fetcher);
}

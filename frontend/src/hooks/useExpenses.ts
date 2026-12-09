import { useCallback } from 'react';
import { listExpenses } from '../api/expenseApi';
import type { OperatorExpenseOut } from '../types/expenses';
import { useFetch } from './useFetch';
import type { FetchState } from './useFetch';

/** Lists the current user's expenses (operators) or all expenses (admin). */
export function useExpenses(): FetchState<OperatorExpenseOut[]> {
  const fetcher = useCallback(() => listExpenses(), []);
  return useFetch<OperatorExpenseOut[]>(fetcher);
}

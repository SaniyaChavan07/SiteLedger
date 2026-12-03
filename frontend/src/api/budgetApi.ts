import { apiFetch, ApiError } from './apiClient';
import type { BudgetCreate, BudgetOut, BudgetUpdate } from '../types/models';

export async function getBudget(siteId: number): Promise<BudgetOut | null> {
  try {
    return await apiFetch<BudgetOut>('/api/v1/sites/' + siteId + '/budget');
  } catch (err) {
    if (err instanceof ApiError && err.status === 404) return null;
    throw err;
  }
}

export function createBudget(siteId: number, payload: BudgetCreate): Promise<BudgetOut> {
  return apiFetch<BudgetOut>('/api/v1/sites/' + siteId + '/budget', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function updateBudget(siteId: number, payload: BudgetUpdate): Promise<BudgetOut> {
  return apiFetch<BudgetOut>('/api/v1/sites/' + siteId + '/budget', {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

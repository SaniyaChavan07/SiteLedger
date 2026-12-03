import { afterEach, describe, expect, it, vi } from 'vitest';
import { getBudget } from '../api/budgetApi';
import { ApiError } from '../api/apiClient';
import * as apiClient from '../api/apiClient';

afterEach(() => vi.restoreAllMocks());

describe('getBudget', () => {
  it('returns null on 404', async () => {
    vi.spyOn(apiClient, 'apiFetch').mockRejectedValue(new ApiError('No budget set for this site', 404));
    const result = await getBudget(1);
    expect(result).toBeNull();
  });

  it('propagates non-404 errors', async () => {
    vi.spyOn(apiClient, 'apiFetch').mockRejectedValue(new ApiError('Server error', 500));
    await expect(getBudget(1)).rejects.toMatchObject({ status: 500 });
  });

  it('returns BudgetOut on success', async () => {
    const mock = { id: 1, site_id: 1, approved_amount: '500000', notes: null, created_at: '2024-01-01T00:00:00Z', updated_at: '2024-01-01T00:00:00Z' };
    vi.spyOn(apiClient, 'apiFetch').mockResolvedValue(mock);
    const result = await getBudget(1);
    expect(result).toEqual(mock);
  });
});

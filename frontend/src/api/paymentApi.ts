/**
 * Payment API — Admin-only manual payment recording.
 *
 * Endpoints:
 *   POST /api/v1/expenses/{expense_id}/payments  → record a payment
 *   GET  /api/v1/expenses/{expense_id}/payments  → list all payments
 *
 * Backend enforces AdminUser on all routes; operators receive 403.
 * All Decimal fields arrive as strings from FastAPI.
 *
 * Field-name mapping note:
 *   Request:  amount, payment_method, payment_date?, reference_number?, notes?
 *   Response: amount, payment_mode (not payment_method), remarks (not notes)
 */

import { apiFetch } from './apiClient';
import type { PaymentCreate, PaymentOut } from '../types/expenses';
import type { Paginated, PaginationQuery } from '../types/pagination';

const BASE = '/api/v1/expenses';

/**
 * Record a manual payment against an APPROVED expense.
 * Returns the created PaymentOut record.
 * Throws ApiError if expense is not APPROVED, amount exceeds outstanding,
 * amount is 0/negative, or the caller is not Admin.
 */
export function recordPayment(
  expenseId: number,
  payload: PaymentCreate,
): Promise<PaymentOut> {
  return apiFetch<PaymentOut>(`${BASE}/${expenseId}/payments`, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

/**
 * List all payment records for an expense.
 * Returns payments ordered by payment_date then id (ascending).
 * Admin only — 403 for operators.
 */
export function listPayments(expenseId: number): Promise<PaymentOut[]> {
  return apiFetch<PaymentOut[]>(`${BASE}/${expenseId}/payments`);
}

export function listAllPayments(query: PaginationQuery & {
  expense_id?: number;
  site_id?: number;
  supplier_id?: number;
  payment_mode?: string;
  payment_date_from?: string;
  payment_date_to?: string;
}): Promise<Paginated<PaymentOut>> {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== '') params.set(key, String(value));
  }
  return apiFetch(`/api/v1/payments?${params.toString()}`);
}


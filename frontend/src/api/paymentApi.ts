/**
 * Payment API — Admin-only manual payment recording.
 *
 * Endpoints:
 *   POST /api/v1/expenses/{expense_id}/payments  → record a payment
 *   GET  /api/v1/expenses/{expense_id}/payments  → list all payments
 *   GET  /api/v1/expenses/{expense_id}/payments/{payment_id}/proofs  → list proof attachments
 *   POST /api/v1/expenses/{expense_id}/payments/{payment_id}/proof  → upload proof
 *
 * Backend enforces AdminUser on all routes; operators receive 403.
 * All Decimal fields arrive as strings from FastAPI.
 *
 * Field-name mapping note:
 *   Request:  amount, payment_method, payment_date?, reference_number?, notes?
 *   Response: amount, payment_mode (not payment_method), remarks (not notes)
 */

import { apiFetch, getToken } from './apiClient';
import type { AttachmentOut, PaymentCreate, PaymentOut } from '../types/expenses';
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

/**
 * Get all proof attachments for a payment.
 * Returns attachments linked to the payment.
 * Admin only — 403 for operators.
 */
export function listPaymentProofs(expenseId: number, paymentId: number): Promise<AttachmentOut[]> {
  return apiFetch<AttachmentOut[]>(`${BASE}/${expenseId}/payments/${paymentId}/proofs`);
}

/**
 * Upload a payment proof document (optional).
 * File types: jpeg, jpg, png, pdf (max 5 MB).
 * Returns the created attachment record.
 * Admin only — 403 for operators.
 */
export async function uploadPaymentProof(
  expenseId: number,
  paymentId: number,
  file: File
): Promise<{ attachment_id: number; original_filename: string }> {
  const API_BASE = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000';
  const token = getToken();

  const form = new FormData();
  form.append('file', file);

  const headers: Record<string, string> = {};
  if (token) headers['Authorization'] = 'Bearer ' + token;

  const response = await fetch(`${API_BASE}/api/v1/expenses/${expenseId}/payments/${paymentId}/proof`, {
    method: 'POST',
    headers,
    body: form,
  });

  if (!response.ok) {
    let detail = 'Upload failed';
    try {
      const body = (await response.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      // ignore
    }
    throw new Error(detail);
  }

  return response.json();
}

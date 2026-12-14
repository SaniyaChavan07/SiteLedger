/**
 * Admin expense API — CRUD, approval workflow, generated invoices,
 * attachment downloads, and approval history.
 *
 * All endpoints use the centralized apiFetch client which injects the
 * Bearer token automatically.
 */

import { apiFetch, getToken } from './apiClient';
import type {
  AdminExpenseOut,
  ExpenseCreate,
  ExpenseUpdate,
  ApprovalEventOut,
  InitialPaymentIn,
  PaymentCreate,
  PaymentOut,
} from '../types/expenses';
import type { Paginated, PaginationQuery } from '../types/pagination';

const BASE = '/api/v1/expenses';

// ── Administrator expense calls ──────────────────────────────────────────────

/** List expenses for administrator tools. */
export function listExpenses<T extends AdminExpenseOut = AdminExpenseOut>(): Promise<T[]> {
  return apiFetch<Paginated<T>>(`${BASE}?page_size=100`).then((page) => page.items);
}

export function listExpensesPage<T extends AdminExpenseOut = AdminExpenseOut>(
  query: PaginationQuery & Record<string, string | number | undefined>
): Promise<Paginated<T>> {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== '') params.set(key, String(value));
  }
  return apiFetch(`${BASE}?${params.toString()}`);
}

/** Get a single expense by ID. */
export function getExpense(id: number): Promise<AdminExpenseOut> {
  return apiFetch<AdminExpenseOut>(`${BASE}/${id}`);
}

/** Create a directly recorded expense. */
export function createExpense(payload: ExpenseCreate): Promise<AdminExpenseOut> {
  return apiFetch<AdminExpenseOut>(BASE, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

/** Update a DRAFT or RETURNED expense. */
export function updateExpense(id: number, payload: ExpenseUpdate): Promise<AdminExpenseOut> {
  return apiFetch<AdminExpenseOut>(`${BASE}/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

/** Submit a DRAFT or RETURNED expense for admin review. */
export function submitExpense(id: number): Promise<AdminExpenseOut> {
  return apiFetch<AdminExpenseOut>(`${BASE}/${id}/submit`, { method: 'POST' });
}

/** Returns the authenticated download URL (uses Bearer token via fetch, not a plain <a href>). */
export async function downloadAttachment(attachmentId: number): Promise<void> {
  const API_BASE = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000';
  const token = getToken();

  const headers: Record<string, string> = {};
  if (token) headers['Authorization'] = 'Bearer ' + token;

  const response = await fetch(`${API_BASE}/api/v1/attachments/${attachmentId}/download`, {
    headers,
  });

  if (!response.ok) {
    let detail = 'Download failed';
    try {
      const body = (await response.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      // ignore
    }
    throw new Error(detail);
  }

  // Stream into a Blob and trigger browser download — no public URL needed.
  const blob = await response.blob();
  const disposition = response.headers.get('content-disposition') ?? '';
  const filenameMatch = disposition.match(/filename="?([^";\n]+)"?/i);
  const filename = filenameMatch?.[1] ?? 'attachment';

  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// ── Admin-only calls ──────────────────────────────────────────────────────────

/** Pending approval queue — SUBMITTED expenses only. */
export function listPendingExpensesPage(page = 1, pageSize = 50): Promise<Paginated<AdminExpenseOut>> {
  return apiFetch(`${BASE}/pending?page=${page}&page_size=${pageSize}`);
}

export function listPendingExpenses(): Promise<AdminExpenseOut[]> {
  return listPendingExpensesPage(1, 50).then((page) => page.items);
}

/** Get a single expense with admin-level fields. */
export function getAdminExpense(id: number): Promise<AdminExpenseOut> {
  return apiFetch<AdminExpenseOut>(`${BASE}/${id}`);
}

/** Approve a SUBMITTED expense.  initial_payment is optional. */
export function approveExpense(id: number, initialPayment?: InitialPaymentIn | null): Promise<AdminExpenseOut> {
  return apiFetch<AdminExpenseOut>(`${BASE}/${id}/approve`, {
    method: 'POST',
    body: JSON.stringify({ initial_payment: initialPayment ?? null }),
  });
}

/** Return a SUBMITTED expense with a mandatory reason. */
export function returnExpense(id: number, reason: string): Promise<AdminExpenseOut> {
  return apiFetch<AdminExpenseOut>(`${BASE}/${id}/return`, {
    method: 'POST',
    body: JSON.stringify({ reason }),
  });
}

/** Reject a SUBMITTED expense with a mandatory reason. */
export function rejectExpense(id: number, reason: string): Promise<AdminExpenseOut> {
  return apiFetch<AdminExpenseOut>(`${BASE}/${id}/reject`, {
    method: 'POST',
    body: JSON.stringify({ reason }),
  });
}

/** Full approval event log for an expense (admin only). */
export function getApprovalHistory(id: number): Promise<ApprovalEventOut[]> {
  return apiFetch<ApprovalEventOut[]>(`${BASE}/${id}/approval-history`);
}

export function recordPayment(expenseId: number, payload: PaymentCreate): Promise<PaymentOut> {
  return apiFetch<PaymentOut>(`${BASE}/${expenseId}/payments`, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function listPayments(expenseId: number): Promise<PaymentOut[]> {
  return apiFetch<PaymentOut[]>(`${BASE}/${expenseId}/payments`);
}

export async function downloadExpenseInvoice(expenseId: number): Promise<void> {
  await downloadPdf(`${BASE}/${expenseId}/invoice/pdf`, `expense-invoice-${expenseId}.pdf`);
}

export async function downloadPaymentReceipt(expenseId: number, paymentId: number): Promise<void> {
  await downloadPdf(`${BASE}/${expenseId}/payments/${paymentId}/receipt/pdf`, `payment-receipt-${paymentId}.pdf`);
}

async function downloadPdf(path: string, filename: string): Promise<void> {
  const API_BASE = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000';
  const token = getToken();
  const response = await fetch(`${API_BASE}${path}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : undefined,
  });
  if (!response.ok) throw new Error('Failed to download PDF');
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

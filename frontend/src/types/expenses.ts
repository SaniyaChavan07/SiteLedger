/**
 * TypeScript interfaces that mirror the FastAPI expense schemas exactly.
 *
 * Rules:
 *  - Decimal fields arrive as strings from FastAPI.  Use formatINR() to display.
 *  - Never compute totals on the frontend; always use total_amount from the server.
 *  - OperatorExpenseOut has NO payment fields.
 *  - AdminExpenseOut adds total_paid, outstanding, payment_status.
 */

// ── Line items ────────────────────────────────────────────────────────────────

export interface ExpenseItemIn {
  item_name: string;
  unit: string;
  quantity: string;   // sent as string; backend receives Decimal
  unit_price: string; // sent as string; backend receives Decimal
  material_id?: number | null;
}

export interface ExpenseItemOut {
  id: number;
  item_name: string;
  unit: string;
  quantity: string;
  unit_price: string;
  line_total: string;
  material_id: number | null;
}

// ── Attachment ────────────────────────────────────────────────────────────────

export interface AttachmentOut {
  id: number;
  expense_id: number;
  original_filename: string;
  mime_type: string | null;
  file_size_bytes: number | null;
  uploaded_at: string;
}

// ── Create / Update payloads ──────────────────────────────────────────────────

export interface ExpenseCreate {
  site_id: number;
  supplier_id: number;
  category_id: number;
  contract_id?: number | null;
  supplier_invoice_number?: string | null;
  invoice_date?: string | null;   // ISO date string YYYY-MM-DD
  notes?: string | null;
  additional_charges?: string;    // Decimal as string, default "0.00"
  items: ExpenseItemIn[];
}

export interface ExpenseUpdate {
  supplier_id?: number | null;
  category_id?: number | null;
  contract_id?: number | null;
  supplier_invoice_number?: string | null;
  invoice_date?: string | null;
  notes?: string | null;
  additional_charges?: string | null;
  items?: ExpenseItemIn[] | null;
}

// ── Response schemas ──────────────────────────────────────────────────────────

interface ExpenseBase {
  id: number;
  expense_number: string;
  site_id: number;
  supplier_id: number;
  category_id: number;
  contract_id: number | null;
  created_by: number;
  supplier_invoice_number: string | null;
  invoice_date: string | null;
  notes: string | null;
  additional_charges: string;
  subtotal: string;
  total_amount: string;
  approval_status: string;
  created_at: string;
  updated_at: string;
  submitted_at: string | null;
  items: ExpenseItemOut[];
  attachments: AttachmentOut[];
}

/** Returned for SITE_OPERATOR — no payment data. */
export interface OperatorExpenseOut extends ExpenseBase {
  // intentionally no payment fields
}

/** Returned for ADMIN — includes payment summary. */
export interface AdminExpenseOut extends ExpenseBase {
  total_paid: string;
  outstanding: string;
  payment_status: string;
}

// ── Payments ──────────────────────────────────────────────────────────────────

/**
 * Mirrors backend PaymentOut schema exactly.
 * Note field names: "payment_mode" (not "payment_method"), "remarks" (not "notes").
 * amount is Decimal serialised as string.
 */
export interface PaymentOut {
  id: number;
  expense_id: number;
  recorded_by: number;
  amount: string;        // Decimal → string
  payment_date: string;  // ISO date YYYY-MM-DD
  payment_mode: string;  // "CASH" | "BANK_TRANSFER" | "CHEQUE" | "UPI" | "OTHER"
  reference_number: string | null;
  remarks: string | null;
  created_at: string;
}

/** Request body for POST /api/v1/expenses/{id}/payments */
export interface PaymentCreate {
  amount: string;         // Decimal string — backend receives Decimal
  payment_method: string; // validated to CASH | BANK_TRANSFER | CHEQUE | UPI | OTHER
  payment_date?: string | null;        // ISO date YYYY-MM-DD
  reference_number?: string | null;
  notes?: string | null;               // mapped → remarks in DB
}

/** Optional initial payment attached to an approval request */
export interface InitialPaymentIn {
  amount: string;
  payment_method: string;
  payment_date?: string | null;
  reference_number?: string | null;
  notes?: string | null;
}

// ── Approval events ───────────────────────────────────────────────────────────

export interface ApprovalEventOut {
  id: number;
  expense_id: number;
  admin_id: number;
  decision: string;
  reason: string | null;
  payment_mode: string | null;
  payment_amount: string | null;
  created_at: string;
}

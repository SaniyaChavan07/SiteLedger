export type ReportType =
  | 'site_expenses'
  | 'supplier_expenses'
  | 'category_expenses'
  | 'monthly_expenses'
  | 'approval_status'
  | 'site_operator_activity'
  | 'payment_history'
  | 'outstanding_payments'
  | 'custom';

export type V2ReportType =
  | 'expense_wise'
  | 'site_wise'
  | 'site_detail'
  | 'supplier_wise'
  | 'general_financial'
  | 'payment_history_v2';

export interface V2ReportResponse {
  summary: Record<string, unknown>;
  rows: Array<Record<string, unknown>>;
  grand_total?: Record<string, unknown>;
  totals?: Record<string, unknown>;
  // site_detail specific
  site_info?: Record<string, unknown>;
  financial_summary?: Record<string, unknown>;
  expenses?: Array<Record<string, unknown>>;
  payments?: Array<Record<string, unknown>>;
  expense_grand_total?: Record<string, unknown>;
  payment_grand_total?: Record<string, unknown>;
  generated_at: string;
  prepared_by: string;
}


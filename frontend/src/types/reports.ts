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

export interface ReportResponse {
  report_type: ReportType;
  generated_at: string;
  filters_applied: Record<string, string | number>;
  row_count: number;
  data: Array<Record<string, unknown>>;
}


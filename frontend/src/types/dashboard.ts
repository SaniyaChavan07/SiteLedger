export interface AdminDashboardData {
  total_sites: number;
  active_sites: number;
  inactive_sites?: number;
  total_operators?: number;
  active_operators?: number;
  total_expenses: number;
  pending_approval: number;
  approved_total: string;
  rejected_count?: number;
  total_paid: string;
  total_outstanding: string;
}

export interface OperatorDashboardData {
  assigned_sites: number;
  total_expenses?: number;
  draft_expenses: number;
  submitted_expenses: number;
  returned_expenses: number;
  approved_expenses: number;
}

export interface AdminChartData {
  expenses_by_category: Array<{ category_id: number; category_name: string; total_amount: string; count: number }>;
  monthly_expense_trends: Array<{ month: string; total_amount: string; count: number }>;
  site_wise_expenditure: Array<{ site_id: number; site_name: string; total_amount: string; count: number }>;
  payment_summary: { total_approved: string; total_paid: string; total_outstanding: string };
  supplier_wise_expenses: Array<{ supplier_id: number; supplier_name: string; total_amount: string; count: number }>;
  approval_distribution: Array<{ status: string; count: number; total_amount: string }>;
  monthly_payment_trends: Array<{ month: string; total_amount: string; count: number }>;
}

export interface OperatorChartData {
  expenses_by_status: Array<{ status: string; count: number }>;
  expense_activity_over_time: Array<{ month: string; count: number }>;
  expenses_by_site: Array<{ site_id: number; site_name: string; count: number }>;
  category_distribution: Array<{ category_id: number; category_name: string; count: number }>;
  submission_approval_trend: Array<{ month: string; submitted_count: number; approved_count: number }>;
}


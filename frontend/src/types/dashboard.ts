export interface AdminDashboardData {
  total_sites: number;
  active_sites: number;
  inactive_sites?: number;
  total_operators?: number;
  active_operators?: number;
  total_expenses: string;
  pending_approval: number;
  approved_total: string;
  rejected_count?: number;
  total_paid: string;
  total_outstanding: string;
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

export interface SiteCardData {
  site_id: number;
  site_name: string;
  site_code: string;
  address: string | null;
  client_name: string | null;
  start_date: string | null;
  expected_completion_date: string | null;
  is_active: boolean;
  budget: string;
  total_expenses: string;
  total_paid: string;
  outstanding: string;
  total_expense_records: number;
  budget_utilization: string;
  remaining_budget: string;
  is_over_budget: boolean;
  over_budget_amount: string;
}

export interface RecentExpenseData {
  expense_id: number;
  expense_number: string;
  site_id: number;
  site_name: string;
  supplier_id: number;
  supplier_name: string;
  total_amount: string;
  approval_status: string;
  created_at: string;
  total_paid: string;
  outstanding: string;
}

export interface RecentPaymentData {
  payment_id: number;
  payment_date: string;
  amount: string;
  payment_mode: string;
  reference_number: string | null;
  expense_id: number;
  expense_number: string;
  expense_total_amount: string;
  site_id: number;
  site_name: string;
  supplier_id: number;
  supplier_name: string;
}

export interface AdminDashboardPageData {
  overview: AdminDashboardData;
  site_cards: SiteCardData[];
  recent_expenses: RecentExpenseData[];
  recent_payments: RecentPaymentData[];
}


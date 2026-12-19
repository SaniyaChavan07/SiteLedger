/** TypeScript interfaces matching FastAPI backend schemas.
 *  Decimal fields are typed as string because JSON.parse converts them
 *  to strings when FastAPI serialises Decimal. Use formatINR() to display. */

export type { AdminDashboardData } from './dashboard';

export interface SiteOut {
  id: number;
  name: string;
  site_code: string;
  address: string | null;
  site_type_id: number;
  site_type_name?: string | null;
  budget: string;
  is_active: boolean;
  created_at: string;
  description: string | null;
  city: string | null;
  state: string | null;
  pin_code: string | null;
  client_name: string | null;
  start_date: string | null;
  expected_completion_date: string | null;
}

export interface SiteCreate {
  name: string;
  site_code: string;
  address?: string;
  site_type_id: number;
  description?: string;
  city?: string;
  state?: string;
  pin_code?: string;
  client_name?: string;
  start_date?: string;
  expected_completion_date?: string;
  budget?: string;
}

export interface SiteUpdate {
  name?: string;
  address?: string;
  site_type_id?: number;
  description?: string;
  city?: string;
  state?: string;
  pin_code?: string;
  client_name?: string;
  start_date?: string;
  expected_completion_date?: string;
  budget?: string;
}

export interface UserOut {
  id: number;
  full_name: string;
  email: string;
  role: string;
  is_active: boolean;
  created_at: string;
}

export interface UserCreate {
  full_name: string;
  email: string;
  password: string;
  role: string;
}

export interface SupplierSummaryItem {
  supplier_id: number;
  supplier_name: string;
  expense_count: number;
  total_amount: string;
  paid_total: string;
  outstanding_total: string;
}

export interface SiteSummaryOut {
  site_id: number;
  site_name: string;
  site_code: string;
  total_expense_count: number;
  total_expense_amount: string;
  approved_count: number;
  approved_total: string;
  pending_count: number;
  rejected_count: number;
  returned_count: number;
  draft_count: number;
  supplier_summary: SupplierSummaryItem[];
  approval_history_counts: {
    total_expense_count: number;
    approved_count: number;
    approved_total: string;
    pending_count: number;
    rejected_count: number;
    returned_count: number;
    draft_count: number;
  };
}

export interface TimelineEventOut {
  event_time: string;
  event_type: string;
  actor_description: string;
  entity_type: string;
  entity_id: number;
  description: string;
  source: string;
}

export interface SupplierOut {
  id: number;
  name: string;
  contact_name: string | null;
  phone: string | null;
  email: string | null;
  address: string | null;
  gstin: string | null;
  is_active: boolean;
  created_at: string;
}

export interface SupplierCreate {
  name: string;
  contact_name?: string;
  phone?: string;
  email?: string;
  address?: string;
  gstin?: string;
}

export interface SupplierUpdate {
  name?: string;
  contact_name?: string;
  phone?: string;
  email?: string;
  address?: string;
  gstin?: string;
  is_active?: boolean;
}

export interface CategoryOut {
  id: number;
  name: string;
  description: string | null;
  site_type_id: number | null;
  is_active: boolean;
  created_at: string;
}

export interface CategoryCreate {
  name: string;
  description?: string;
  site_type_id?: number;
}

export interface BudgetOut {
  id: number;
  site_id: number;
  approved_amount: string;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface BudgetCreate {
  approved_amount: string;
  notes?: string;
}

export interface BudgetUpdate {
  approved_amount?: string;
  notes?: string;
}

export interface SiteFinancialSummaryOut {
  site_id: number;
  site_name: string;
  site_code: string;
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

// IDs must match seed_reference_data.py insertion order
export const SITE_TYPES: { id: number; name: string }[] = [
  { id: 1, name: 'Building Construction' },
  { id: 2, name: 'Road & Infrastructure' },
  { id: 3, name: 'Event Site' },
  { id: 4, name: 'Renovation & Interior' },
  { id: 5, name: 'Other' },
];

export function formatINR(value: string | number): string {
  const parsed = Number(value);
  if (isNaN(parsed)) return '₹0';
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(parsed);
}

export function formatDate(iso: string): string {
  try {
    return new Date(iso).toLocaleDateString('en-IN', {
      day: '2-digit',
      month: 'short',
      year: 'numeric',
    });
  } catch {
    return iso;
  }
}

export function siteTypeName(id: number): string {
  const found = SITE_TYPES.find((t) => t.id === id);
  return found ? found.name : 'Type ' + id;
}

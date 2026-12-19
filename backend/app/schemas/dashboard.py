"""
Dashboard-specific output schemas.

All monetary values use Decimal — never float.
Operator schemas contain ZERO monetary / payment fields by design.
"""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel


# ── Data-point schemas ────────────────────────────────────────────────────────

class CategoryDataPoint(BaseModel):
    category_id: int
    category_name: str
    total_amount: Decimal
    count: int


class MonthlyDataPoint(BaseModel):
    month: str          # "YYYY-MM"
    total_amount: Decimal
    count: int


class SiteDataPoint(BaseModel):
    site_id: int
    site_name: str
    total_amount: Decimal
    count: int


class SupplierDataPoint(BaseModel):
    supplier_id: int
    supplier_name: str
    total_amount: Decimal
    count: int


class StatusDataPoint(BaseModel):
    status: str
    count: int
    total_amount: Decimal


# ── Aggregate summary ─────────────────────────────────────────────────────────

class PaymentSummary(BaseModel):
    total_approved: Decimal
    total_paid: Decimal
    total_outstanding: Decimal


# ── Top-level charts response ─────────────────────────────────────────────────

class AdminChartsOut(BaseModel):
    expenses_by_category: list[CategoryDataPoint]
    monthly_expense_trends: list[MonthlyDataPoint]
    site_wise_expenditure: list[SiteDataPoint]
    payment_summary: PaymentSummary
    supplier_wise_expenses: list[SupplierDataPoint]
    approval_distribution: list[StatusDataPoint]
    monthly_payment_trends: list[MonthlyDataPoint]


class SiteCardOut(BaseModel):
    site_id: int
    site_name: str
    site_code: str
    address: str | None
    client_name: str | None
    start_date: date | None
    expected_completion_date: date | None
    is_active: bool
    budget: Decimal
    total_expenses: Decimal
    total_paid: Decimal
    outstanding: Decimal
    total_expense_records: int
    budget_utilization: Decimal
    remaining_budget: Decimal
    is_over_budget: bool
    over_budget_amount: Decimal


class RecentExpenseOut(BaseModel):
    expense_id: int
    expense_number: str
    site_id: int
    site_name: str
    supplier_id: int
    supplier_name: str
    total_amount: Decimal
    approval_status: str
    created_at: datetime
    total_paid: Decimal
    outstanding: Decimal


class RecentPaymentOut(BaseModel):
    payment_id: int
    payment_date: date
    amount: Decimal
    payment_mode: str
    reference_number: str | None
    expense_id: int
    expense_number: str
    expense_total_amount: Decimal
    site_id: int
    site_name: str
    supplier_id: int
    supplier_name: str


# ── Operator chart data-points (counts only — NO money fields) ────────────────

class OperatorStatusPoint(BaseModel):
    """Expense count broken down by approval status."""
    status: str
    count: int


class OperatorActivityPoint(BaseModel):
    """Monthly expense submission count."""
    month: str   # "YYYY-MM"
    count: int


class OperatorSitePoint(BaseModel):
    """Expense count per assigned site."""
    site_id: int
    site_name: str
    count: int


class OperatorCategoryPoint(BaseModel):
    """Expense count per category."""
    category_id: int
    category_name: str
    count: int


class OperatorTrendPoint(BaseModel):
    """Monthly submitted vs approved counts."""
    month: str   # "YYYY-MM"
    submitted_count: int
    approved_count: int


class OperatorChartsOut(BaseModel):
    """
    Chart data for the authenticated operator.

    CRITICAL: contains ZERO amount / total_amount / paid /
    outstanding / payment fields.  Counts only.
    """
    expenses_by_status: list[OperatorStatusPoint]
    expense_activity_over_time: list[OperatorActivityPoint]   # last 12 months by created_at
    expenses_by_site: list[OperatorSitePoint]                 # only operator's assigned sites
    category_distribution: list[OperatorCategoryPoint]
    submission_approval_trend: list[OperatorTrendPoint]       # last 12 months

"""
Dashboard-specific output schemas.

All monetary values use Decimal — never float.
"""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel

from app.schemas.expenses import AdminDashboardOut


# ── Chart data-point schemas ──────────────────────────────────────────────────

class CategoryDataPoint(BaseModel):
    category_id: int
    category_name: str
    total_amount: Decimal
    count: int


class MonthlyDataPoint(BaseModel):
    month: str  # "YYYY-MM"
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


class PaymentSummary(BaseModel):
    total_approved: Decimal
    total_paid: Decimal
    total_outstanding: Decimal


# ── Top-level chart response ──────────────────────────────────────────────────

class AdminChartsOut(BaseModel):
    expenses_by_category: list[CategoryDataPoint]
    monthly_expense_trends: list[MonthlyDataPoint]
    site_wise_expenditure: list[SiteDataPoint]
    payment_summary: PaymentSummary
    supplier_wise_expenses: list[SupplierDataPoint]
    approval_distribution: list[StatusDataPoint]
    monthly_payment_trends: list[MonthlyDataPoint]


# ── Dashboard page composite schemas ─────────────────────────────────────────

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


class AdminDashboardPageOut(BaseModel):
    """Consolidated payload for the administrator dashboard page."""
    overview: AdminDashboardOut
    site_cards: list[SiteCardOut]
    recent_expenses: list[RecentExpenseOut]
    recent_payments: list[RecentPaymentOut]

"""
Analytics service: KPI aggregations and chart data for the admin dashboard.

Design rules:
- All arithmetic uses Decimal — never float.
- Site counts are global (unfiltered).
- Expense aggregates (approved_total, rejected_count, total_expenses,
  pending_approval, charts) respect optional filters:
  date_from, date_to, site_id, category_id, supplier_id.
- Payment monthly trends respect date_from / date_to only.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import func, extract
from sqlalchemy.orm import Session

from app.models import (
    ApprovalStatus,
    Budget,
    Expense,
    ExpenseCategory,
    Payment,
    Site,
    Supplier,
)
from app.schemas.dashboard import (
    AdminChartsOut,
    CategoryDataPoint,
    MonthlyDataPoint,
    PaymentSummary,
    SiteDataPoint,
    StatusDataPoint,
    SupplierDataPoint,
)


# ── Filter dataclass ──────────────────────────────────────────────────────────

@dataclass
class DashboardFilters:
    date_from: date | None = None
    date_to: date | None = None
    site_id: int | None = None
    category_id: int | None = None
    supplier_id: int | None = None


# ── Internal helpers ──────────────────────────────────────────────────────────

def _apply_expense_filters(query, filters: DashboardFilters):
    """Apply all optional filters to an Expense query."""
    if filters.date_from is not None:
        query = query.filter(Expense.created_at >= filters.date_from)
    if filters.date_to is not None:
        query = query.filter(Expense.created_at <= filters.date_to)
    if filters.site_id is not None:
        query = query.filter(Expense.site_id == filters.site_id)
    if filters.category_id is not None:
        query = query.filter(Expense.category_id == filters.category_id)
    if filters.supplier_id is not None:
        query = query.filter(Expense.supplier_id == filters.supplier_id)
    return query


def _safe_decimal(value) -> Decimal:
    """Convert a DB scalar (Decimal, float, None) to Decimal safely."""
    if value is None:
        return Decimal("0.00")
    return Decimal(str(value))


def _month_label(year, month) -> str:
    """Format a year/month pair as 'YYYY-MM'."""
    return f"{int(year):04d}-{int(month):02d}"


# ── KPI function ──────────────────────────────────────────────────────────────

def admin_kpi(db: Session, filters: DashboardFilters) -> dict:
    """
    Return a dict whose keys match every field of AdminDashboardOut.

    Global counts (sites) are always unfiltered.
    Expense aggregates respect filters.
    """
    total_sites: int = db.query(func.count(Site.id)).scalar() or 0
    active_sites: int = (
        db.query(func.count(Site.id)).filter(Site.is_active.is_(True)).scalar() or 0
    )
    inactive_sites: int = total_sites - active_sites

    total_expenses = _safe_decimal(
        _apply_expense_filters(
            db.query(func.coalesce(func.sum(Expense.total_amount), Decimal("0.00"))),
            filters,
        ).scalar()
    )

    pending_approval: int = (
        _apply_expense_filters(
            db.query(func.count(Expense.id)).filter(
                Expense.approval_status == ApprovalStatus.SUBMITTED
            ),
            filters,
        ).scalar() or 0
    )

    approved_total = _safe_decimal(
        _apply_expense_filters(
            db.query(func.coalesce(func.sum(Expense.total_amount), Decimal("0.00"))).filter(
                Expense.approval_status == ApprovalStatus.APPROVED
            ),
            filters,
        ).scalar()
    )

    rejected_count: int = (
        _apply_expense_filters(
            db.query(func.count(Expense.id)).filter(
                Expense.approval_status == ApprovalStatus.REJECTED
            ),
            filters,
        ).scalar() or 0
    )

    # Payment total is global — not filtered by expense filters — to keep
    # total_paid accurate against all approved expenses ever paid.
    total_paid = _safe_decimal(
        db.query(func.coalesce(func.sum(Payment.amount), Decimal("0.00"))).scalar()
    )
    total_outstanding = max(total_expenses - total_paid, Decimal("0.00"))

    return {
        "total_sites": total_sites,
        "active_sites": active_sites,
        "inactive_sites": inactive_sites,
        "total_expenses": total_expenses,
        "total_paid": total_paid,
        "total_outstanding": total_outstanding,
        "pending_approval": pending_approval,
        "approved_total": approved_total,
        "rejected_count": rejected_count,
    }


# ── Charts function ───────────────────────────────────────────────────────────

def admin_charts(db: Session, filters: DashboardFilters) -> AdminChartsOut:
    """
    Return chart data for the admin dashboard.

    All expense-based series respect DashboardFilters.
    Payment monthly trends respect date_from / date_to only.
    """

    # 1. Expenses by category
    cat_rows = (
        _apply_expense_filters(
            db.query(
                ExpenseCategory.id.label("category_id"),
                ExpenseCategory.name.label("category_name"),
                func.coalesce(func.sum(Expense.total_amount), Decimal("0.00")).label("total_amount"),
                func.count(Expense.id).label("count"),
            ).join(Expense, Expense.category_id == ExpenseCategory.id),
            filters,
        )
        .group_by(ExpenseCategory.id, ExpenseCategory.name)
        .all()
    )
    expenses_by_category = [
        CategoryDataPoint(
            category_id=r.category_id,
            category_name=r.category_name,
            total_amount=_safe_decimal(r.total_amount),
            count=r.count,
        )
        for r in cat_rows
    ]

    # 2. Monthly expense trends (last 12 months)
    monthly_rows = (
        _apply_expense_filters(
            db.query(
                extract("year", Expense.created_at).label("year"),
                extract("month", Expense.created_at).label("month"),
                func.coalesce(func.sum(Expense.total_amount), Decimal("0.00")).label("total_amount"),
                func.count(Expense.id).label("count"),
            ),
            filters,
        )
        .group_by("year", "month")
        .order_by("year", "month")
        .all()
    )
    monthly_expense_trends = [
        MonthlyDataPoint(
            month=_month_label(r.year, r.month),
            total_amount=_safe_decimal(r.total_amount),
            count=r.count,
        )
        for r in monthly_rows
    ][-12:]

    # 3. Site-wise expenditure (top 20)
    site_rows = (
        _apply_expense_filters(
            db.query(
                Site.id.label("site_id"),
                Site.name.label("site_name"),
                func.coalesce(func.sum(Expense.total_amount), Decimal("0.00")).label("total_amount"),
                func.count(Expense.id).label("count"),
            ).join(Expense, Expense.site_id == Site.id),
            filters,
        )
        .group_by(Site.id, Site.name)
        .order_by(func.sum(Expense.total_amount).desc())
        .limit(20)
        .all()
    )
    site_wise_expenditure = [
        SiteDataPoint(
            site_id=r.site_id,
            site_name=r.site_name,
            total_amount=_safe_decimal(r.total_amount),
            count=r.count,
        )
        for r in site_rows
    ]

    # 4. Payment summary
    total_approved = _safe_decimal(
        _apply_expense_filters(
            db.query(func.coalesce(func.sum(Expense.total_amount), Decimal("0.00"))).filter(
                Expense.approval_status == ApprovalStatus.APPROVED
            ),
            filters,
        ).scalar()
    )
    total_paid = _safe_decimal(
        db.query(func.coalesce(func.sum(Payment.amount), Decimal("0.00"))).scalar()
    )
    payment_summary = PaymentSummary(
        total_approved=total_approved,
        total_paid=total_paid,
        total_outstanding=max(total_approved - total_paid, Decimal("0.00")),
    )

    # 5. Supplier-wise expenses (top 20)
    supplier_rows = (
        _apply_expense_filters(
            db.query(
                Supplier.id.label("supplier_id"),
                Supplier.name.label("supplier_name"),
                func.coalesce(func.sum(Expense.total_amount), Decimal("0.00")).label("total_amount"),
                func.count(Expense.id).label("count"),
            ).join(Expense, Expense.supplier_id == Supplier.id),
            filters,
        )
        .group_by(Supplier.id, Supplier.name)
        .order_by(func.sum(Expense.total_amount).desc())
        .limit(20)
        .all()
    )
    supplier_wise_expenses = [
        SupplierDataPoint(
            supplier_id=r.supplier_id,
            supplier_name=r.supplier_name,
            total_amount=_safe_decimal(r.total_amount),
            count=r.count,
        )
        for r in supplier_rows
    ]

    # 6. Approval distribution
    dist_rows = (
        _apply_expense_filters(
            db.query(
                Expense.approval_status.label("status"),
                func.count(Expense.id).label("count"),
                func.coalesce(func.sum(Expense.total_amount), Decimal("0.00")).label("total_amount"),
            ),
            filters,
        )
        .group_by(Expense.approval_status)
        .all()
    )
    approval_distribution = [
        StatusDataPoint(
            status=r.status.value if hasattr(r.status, "value") else str(r.status),
            count=r.count,
            total_amount=_safe_decimal(r.total_amount),
        )
        for r in dist_rows
    ]

    # 7. Monthly payment trends (last 12 months)
    pay_q = db.query(
        extract("year", Payment.payment_date).label("year"),
        extract("month", Payment.payment_date).label("month"),
        func.coalesce(func.sum(Payment.amount), Decimal("0.00")).label("total_amount"),
        func.count(Payment.id).label("count"),
    )
    if filters.date_from is not None:
        pay_q = pay_q.filter(Payment.payment_date >= filters.date_from)
    if filters.date_to is not None:
        pay_q = pay_q.filter(Payment.payment_date <= filters.date_to)
    monthly_payment_trends = [
        MonthlyDataPoint(
            month=_month_label(r.year, r.month),
            total_amount=_safe_decimal(r.total_amount),
            count=r.count,
        )
        for r in pay_q.group_by("year", "month").order_by("year", "month").all()
    ][-12:]

    return AdminChartsOut(
        expenses_by_category=expenses_by_category,
        monthly_expense_trends=monthly_expense_trends,
        site_wise_expenditure=site_wise_expenditure,
        payment_summary=payment_summary,
        supplier_wise_expenses=supplier_wise_expenses,
        approval_distribution=approval_distribution,
        monthly_payment_trends=monthly_payment_trends,
    )


# ── Site financial cards ──────────────────────────────────────────────────────

def site_financial_cards(db: Session) -> list[dict]:
    """
    Return per-site financial data for every site in a single query.

    Uses two subquery aggregations (expense totals, payment totals) joined
    to the sites table — no per-row Python loops hit the database.
    """
    zero = Decimal("0.00")

    expense_agg = (
        db.query(
            Expense.site_id.label("site_id"),
            func.count(Expense.id).label("total_expense_records"),
            func.coalesce(func.sum(Expense.total_amount), zero).label("total_expenses"),
        )
        .group_by(Expense.site_id)
        .subquery()
    )

    payment_agg = (
        db.query(
            Expense.site_id.label("site_id"),
            func.coalesce(func.sum(Payment.amount), zero).label("total_paid"),
        )
        .join(Expense, Expense.id == Payment.expense_id)
        .group_by(Expense.site_id)
        .subquery()
    )

    rows = (
        db.query(
            Site.id.label("site_id"),
            Site.name.label("site_name"),
            Site.site_code.label("site_code"),
            Site.address.label("address"),
            Site.client_name.label("client_name"),
            Site.start_date.label("start_date"),
            Site.expected_completion_date.label("expected_completion_date"),
            Site.is_active.label("is_active"),
            func.coalesce(Budget.approved_amount, Site.budget).label("budget"),
            func.coalesce(expense_agg.c.total_expense_records, 0).label("total_expense_records"),
            func.coalesce(expense_agg.c.total_expenses, zero).label("total_expenses"),
            func.coalesce(payment_agg.c.total_paid, zero).label("total_paid"),
        )
        .outerjoin(expense_agg, expense_agg.c.site_id == Site.id)
        .outerjoin(payment_agg, payment_agg.c.site_id == Site.id)
        .outerjoin(Budget, Budget.site_id == Site.id)
        .order_by(Site.id)
        .all()
    )

    result = []
    for row in rows:
        budget = _safe_decimal(row.budget)
        total_expenses = _safe_decimal(row.total_expenses)
        total_paid = _safe_decimal(row.total_paid)
        outstanding = max(total_expenses - total_paid, zero)
        budget_utilization = (
            (total_expenses / budget * Decimal("100")).quantize(Decimal("0.01"))
            if budget > zero
            else zero
        )
        result.append({
            "site_id": row.site_id,
            "site_name": row.site_name,
            "site_code": row.site_code,
            "address": row.address,
            "client_name": row.client_name,
            "start_date": row.start_date,
            "expected_completion_date": row.expected_completion_date,
            "is_active": row.is_active,
            "budget": budget,
            "total_expenses": total_expenses,
            "total_paid": total_paid,
            "outstanding": outstanding,
            "total_expense_records": int(row.total_expense_records or 0),
            "budget_utilization": budget_utilization,
            "remaining_budget": budget - total_expenses,
            "is_over_budget": total_expenses > budget,
            "over_budget_amount": max(total_expenses - budget, zero),
        })
    return result


# ── Recent expenses ───────────────────────────────────────────────────────────

def recent_expenses(db: Session, limit: int = 10) -> list[dict]:
    """Return the last N expenses with site, supplier, and payment summary."""
    zero = Decimal("0.00")

    paid_subq = (
        db.query(func.coalesce(func.sum(Payment.amount), zero))
        .filter(Payment.expense_id == Expense.id)
        .correlate(Expense)
        .scalar_subquery()
    )

    rows = (
        db.query(
            Expense.id.label("expense_id"),
            Expense.expense_number.label("expense_number"),
            Expense.site_id.label("site_id"),
            Site.name.label("site_name"),
            Expense.supplier_id.label("supplier_id"),
            Supplier.name.label("supplier_name"),
            Expense.total_amount.label("total_amount"),
            Expense.approval_status.label("approval_status"),
            Expense.created_at.label("created_at"),
            paid_subq.label("total_paid"),
        )
        .join(Site, Site.id == Expense.site_id)
        .join(Supplier, Supplier.id == Expense.supplier_id)
        .order_by(Expense.created_at.desc())
        .limit(limit)
        .all()
    )

    result = []
    for row in rows:
        total_amount = _safe_decimal(row.total_amount)
        total_paid = _safe_decimal(row.total_paid)
        result.append({
            "expense_id": row.expense_id,
            "expense_number": row.expense_number,
            "site_id": row.site_id,
            "site_name": row.site_name,
            "supplier_id": row.supplier_id,
            "supplier_name": row.supplier_name,
            "total_amount": total_amount,
            "approval_status": (
                row.approval_status.value
                if hasattr(row.approval_status, "value")
                else str(row.approval_status)
            ),
            "created_at": row.created_at,
            "total_paid": total_paid,
            "outstanding": max(total_amount - total_paid, zero),
        })
    return result


# ── Recent payments ───────────────────────────────────────────────────────────

def recent_payments(db: Session, limit: int = 10) -> list[dict]:
    """Return the last N payments with related expense, site, and supplier info."""
    rows = (
        db.query(
            Payment.id.label("payment_id"),
            Payment.payment_date.label("payment_date"),
            Payment.amount.label("amount"),
            Payment.payment_mode.label("payment_mode"),
            Payment.reference_number.label("reference_number"),
            Expense.id.label("expense_id"),
            Expense.expense_number.label("expense_number"),
            Expense.total_amount.label("expense_total_amount"),
            Site.id.label("site_id"),
            Site.name.label("site_name"),
            Supplier.id.label("supplier_id"),
            Supplier.name.label("supplier_name"),
        )
        .join(Expense, Expense.id == Payment.expense_id)
        .join(Site, Site.id == Expense.site_id)
        .join(Supplier, Supplier.id == Expense.supplier_id)
        .order_by(Payment.payment_date.desc(), Payment.id.desc())
        .limit(limit)
        .all()
    )

    return [
        {
            "payment_id": row.payment_id,
            "payment_date": row.payment_date,
            "amount": _safe_decimal(row.amount),
            "payment_mode": (
                row.payment_mode.value
                if hasattr(row.payment_mode, "value")
                else str(row.payment_mode)
            ),
            "reference_number": row.reference_number,
            "expense_id": row.expense_id,
            "expense_number": row.expense_number,
            "expense_total_amount": _safe_decimal(row.expense_total_amount),
            "site_id": row.site_id,
            "site_name": row.site_name,
            "supplier_id": row.supplier_id,
            "supplier_name": row.supplier_name,
        }
        for row in rows
    ]

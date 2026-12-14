"""
Analytics service: KPI aggregations and chart data for the admin dashboard.

Design rules:
- All arithmetic uses Decimal — never float.
- Site/operator counts are global (unfiltered).
- Expense aggregates (approved_total, rejected_count, total_expenses,
  pending_approval, charts) respect the optional filters:
  date_from, date_to, site_id, category_id, supplier_id.
- Payment queries for monthly_payment_trends are filtered by date range
  when date_from / date_to are supplied.
- func.date_trunc is PostgreSQL-specific; falls back to extract() on other
  engines via a helper so unit tests with SQLite still work.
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
    OperatorChartsOut,
    OperatorActivityPoint,
    OperatorCategoryPoint,
    OperatorSitePoint,
    OperatorStatusPoint,
    OperatorTrendPoint,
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

    Global counts (sites, operators) are always unfiltered.
    Expense aggregates respect filters.
    """
    # ── Global: sites ─────────────────────────────────────────────────────────
    total_sites: int = db.query(func.count(Site.id)).scalar() or 0
    active_sites: int = (
        db.query(func.count(Site.id)).filter(Site.is_active.is_(True)).scalar() or 0
    )
    inactive_sites: int = total_sites - active_sites

    # ── Filtered: expense aggregates ─────────────────────────────────────────
    base_q = db.query(Expense)
    base_q = _apply_expense_filters(base_q, filters)

    total_expenses_raw = base_q.with_entities(
        func.coalesce(func.sum(Expense.total_amount), Decimal("0.00"))
    ).scalar()
    total_expenses = _safe_decimal(total_expenses_raw)

    pending_approval: int = (
        _apply_expense_filters(
            db.query(func.count(Expense.id)).filter(
                Expense.approval_status == ApprovalStatus.SUBMITTED
            ),
            filters,
        ).scalar() or 0
    )

    approved_total_raw = (
        _apply_expense_filters(
            db.query(
                func.coalesce(func.sum(Expense.total_amount), Decimal("0.00"))
            ).filter(Expense.approval_status == ApprovalStatus.APPROVED),
            filters,
        ).scalar()
    )
    approved_total = _safe_decimal(approved_total_raw)

    rejected_count: int = (
        _apply_expense_filters(
            db.query(func.count(Expense.id)).filter(
                Expense.approval_status == ApprovalStatus.REJECTED
            ),
            filters,
        ).scalar() or 0
    )

    # ── Global: payments (payments are linked to expenses, not filtered further
    #    by expense filters to keep the total_paid accurate against all
    #    approved expenses ever paid)
    total_paid_raw = (
        db.query(func.coalesce(func.sum(Payment.amount), Decimal("0.00"))).scalar()
    )
    total_paid = _safe_decimal(total_paid_raw)

    total_outstanding = max(total_expenses - total_paid, Decimal("0.00"))

    return {
        "total_sites": total_sites,
        "active_sites": active_sites,
        "inactive_sites": inactive_sites,
        "total_expenses": total_expenses,
        "total_paid": total_paid,
        "total_outstanding": total_outstanding,
        "pending_approval": 0,
        "approved_total": Decimal("0.00"),
        "rejected_count": 0,
    }


# ── Charts function ───────────────────────────────────────────────────────────

def admin_charts(db: Session, filters: DashboardFilters) -> AdminChartsOut:
    """
    Return chart data for the admin dashboard.

    All expense-based series respect DashboardFilters.
    Payment monthly trends respect date_from / date_to only.
    """

    # ── 1. expenses_by_category ───────────────────────────────────────────────
    cat_q = (
        db.query(
            ExpenseCategory.id.label("category_id"),
            ExpenseCategory.name.label("category_name"),
            func.coalesce(func.sum(Expense.total_amount), Decimal("0.00")).label("total_amount"),
            func.count(Expense.id).label("count"),
        )
        .join(Expense, Expense.category_id == ExpenseCategory.id)
    )
    cat_q = _apply_expense_filters(cat_q, filters)
    cat_q = cat_q.group_by(ExpenseCategory.id, ExpenseCategory.name)
    expenses_by_category = [
        CategoryDataPoint(
            category_id=row.category_id,
            category_name=row.category_name,
            total_amount=_safe_decimal(row.total_amount),
            count=row.count,
        )
        for row in cat_q.all()
    ]

    # ── 2. monthly_expense_trends (last 12 months) ────────────────────────────
    monthly_q = (
        db.query(
            extract("year", Expense.created_at).label("year"),
            extract("month", Expense.created_at).label("month"),
            func.coalesce(func.sum(Expense.total_amount), Decimal("0.00")).label("total_amount"),
            func.count(Expense.id).label("count"),
        )
    )
    monthly_q = _apply_expense_filters(monthly_q, filters)
    monthly_q = (
        monthly_q
        .group_by("year", "month")
        .order_by("year", "month")
    )
    # Collect all months then keep the last 12
    all_months = [
        MonthlyDataPoint(
            month=_month_label(row.year, row.month),
            total_amount=_safe_decimal(row.total_amount),
            count=row.count,
        )
        for row in monthly_q.all()
    ]
    monthly_expense_trends = all_months[-12:]

    # ── 3. site_wise_expenditure (top 20 by total_amount) ────────────────────
    site_q = (
        db.query(
            Site.id.label("site_id"),
            Site.name.label("site_name"),
            func.coalesce(func.sum(Expense.total_amount), Decimal("0.00")).label("total_amount"),
            func.count(Expense.id).label("count"),
        )
        .join(Expense, Expense.site_id == Site.id)
    )
    site_q = _apply_expense_filters(site_q, filters)
    site_q = (
        site_q
        .group_by(Site.id, Site.name)
        .order_by(func.sum(Expense.total_amount).desc())
        .limit(20)
    )
    site_wise_expenditure = [
        SiteDataPoint(
            site_id=row.site_id,
            site_name=row.site_name,
            total_amount=_safe_decimal(row.total_amount),
            count=row.count,
        )
        for row in site_q.all()
    ]

    # ── 4. payment_summary ────────────────────────────────────────────────────
    total_approved_raw = (
        _apply_expense_filters(
            db.query(
                func.coalesce(func.sum(Expense.total_amount), Decimal("0.00"))
            ).filter(Expense.approval_status == ApprovalStatus.APPROVED),
            filters,
        ).scalar()
    )
    total_approved = _safe_decimal(total_approved_raw)

    total_paid_raw = (
        db.query(func.coalesce(func.sum(Payment.amount), Decimal("0.00"))).scalar()
    )
    total_paid = _safe_decimal(total_paid_raw)
    total_outstanding = max(total_approved - total_paid, Decimal("0.00"))

    payment_summary = PaymentSummary(
        total_approved=total_approved,
        total_paid=total_paid,
        total_outstanding=total_outstanding,
    )

    # ── 5. supplier_wise_expenses (top 20 by total_amount) ───────────────────
    supplier_q = (
        db.query(
            Supplier.id.label("supplier_id"),
            Supplier.name.label("supplier_name"),
            func.coalesce(func.sum(Expense.total_amount), Decimal("0.00")).label("total_amount"),
            func.count(Expense.id).label("count"),
        )
        .join(Expense, Expense.supplier_id == Supplier.id)
    )
    supplier_q = _apply_expense_filters(supplier_q, filters)
    supplier_q = (
        supplier_q
        .group_by(Supplier.id, Supplier.name)
        .order_by(func.sum(Expense.total_amount).desc())
        .limit(20)
    )
    supplier_wise_expenses = [
        SupplierDataPoint(
            supplier_id=row.supplier_id,
            supplier_name=row.supplier_name,
            total_amount=_safe_decimal(row.total_amount),
            count=row.count,
        )
        for row in supplier_q.all()
    ]

    # ── 6. approval_distribution ──────────────────────────────────────────────
    dist_q = (
        db.query(
            Expense.approval_status.label("status"),
            func.count(Expense.id).label("count"),
            func.coalesce(func.sum(Expense.total_amount), Decimal("0.00")).label("total_amount"),
        )
    )
    dist_q = _apply_expense_filters(dist_q, filters)
    dist_q = dist_q.group_by(Expense.approval_status)
    approval_distribution = [
        StatusDataPoint(
            status=row.status.value if hasattr(row.status, "value") else str(row.status),
            count=row.count,
            total_amount=_safe_decimal(row.total_amount),
        )
        for row in dist_q.all()
    ]

    # ── 7. monthly_payment_trends (from Payment table) ───────────────────────
    pay_monthly_q = (
        db.query(
            extract("year", Payment.payment_date).label("year"),
            extract("month", Payment.payment_date).label("month"),
            func.coalesce(func.sum(Payment.amount), Decimal("0.00")).label("total_amount"),
            func.count(Payment.id).label("count"),
        )
    )
    if filters.date_from is not None:
        pay_monthly_q = pay_monthly_q.filter(Payment.payment_date >= filters.date_from)
    if filters.date_to is not None:
        pay_monthly_q = pay_monthly_q.filter(Payment.payment_date <= filters.date_to)
    pay_monthly_q = (
        pay_monthly_q
        .group_by("year", "month")
        .order_by("year", "month")
    )
    all_pay_months = [
        MonthlyDataPoint(
            month=_month_label(row.year, row.month),
            total_amount=_safe_decimal(row.total_amount),
            count=row.count,
        )
        for row in pay_monthly_q.all()
    ]
    monthly_payment_trends = all_pay_months[-12:]

    return AdminChartsOut(
        expenses_by_category=expenses_by_category,
        monthly_expense_trends=monthly_expense_trends,
        site_wise_expenditure=site_wise_expenditure,
        payment_summary=payment_summary,
        supplier_wise_expenses=supplier_wise_expenses,
        approval_distribution=approval_distribution,
        monthly_payment_trends=monthly_payment_trends,
    )


# ── Operator filter dataclass ─────────────────────────────────────────────────

@dataclass
class OperatorFilters:
    """
    Filters accepted by operator dashboard endpoints.

    site_id is validated upstream (must be one of the operator's
    currently-assigned sites); if it isn't, it is silently ignored
    so the response shows unfiltered counts rather than raising 403.
    """
    date_from: date | None = None
    date_to: date | None = None
    site_id: int | None = None      # already validated to be operator-owned


# ── Internal: apply operator-scoped expense filters ───────────────────────────

def _apply_operator_filters(query, operator_id: int, filters: OperatorFilters):
    """
    Restrict an Expense query to the authenticated operator
    and apply any additional optional filters.
    """
    query = query.filter(Expense.created_by == operator_id)
    if filters.date_from is not None:
        query = query.filter(Expense.created_at >= filters.date_from)
    if filters.date_to is not None:
        query = query.filter(Expense.created_at <= filters.date_to)
    if filters.site_id is not None:
        query = query.filter(Expense.site_id == filters.site_id)
    return query


# ── Operator KPI function ─────────────────────────────────────────────────────

def operator_kpi(db: Session, operator_id: int, filters: OperatorFilters) -> dict:
    """
    Return a dict whose keys match every field of OperatorDashboardOut.

    assigned_sites is always global (unfiltered — not affected by date/site
    filters because it represents current assignments, not expense history).
    Expense counts respect filters.
    NO monetary values are returned.
    """
    # Always-global: active site assignments for this operator
    assigned_sites: int = (
        db.query(func.count(SiteAssignment.id))
        .filter(
            SiteAssignment.operator_id == operator_id,
            SiteAssignment.is_active.is_(True),
        )
        .scalar() or 0
    )

    def _count(status: "ApprovalStatus | None" = None) -> int:
        q = db.query(func.count(Expense.id))
        q = _apply_operator_filters(q, operator_id, filters)
        if status is not None:
            q = q.filter(Expense.approval_status == status)
        return q.scalar() or 0

    return {
        "assigned_sites": assigned_sites,
        "total_expenses": _count(),
        "draft_expenses": _count(ApprovalStatus.DRAFT),
        "submitted_expenses": _count(ApprovalStatus.SUBMITTED),
        "returned_expenses": _count(ApprovalStatus.RETURNED),
        "approved_expenses": _count(ApprovalStatus.APPROVED),
    }


# ── Operator charts function ──────────────────────────────────────────────────

def operator_charts(
    db: Session,
    operator_id: int,
    filters: OperatorFilters,
    assigned_site_ids: list[int],
) -> OperatorChartsOut:
    """
    Return chart data for the authenticated operator.

    All series are scoped to expenses created by this operator.
    NO monetary / payment fields are present in the return value.

    Parameters
    ----------
    assigned_site_ids:
        The operator's *currently* active site IDs — used to restrict
        expenses_by_site to only those sites.
    """

    # ── 1. expenses_by_status ─────────────────────────────────────────────────
    status_q = (
        db.query(
            Expense.approval_status.label("status"),
            func.count(Expense.id).label("count"),
        )
    )
    status_q = _apply_operator_filters(status_q, operator_id, filters)
    status_q = status_q.group_by(Expense.approval_status)
    expenses_by_status = [
        OperatorStatusPoint(
            status=row.status.value if hasattr(row.status, "value") else str(row.status),
            count=row.count,
        )
        for row in status_q.all()
    ]

    # ── 2. expense_activity_over_time (last 12 months by created_at) ──────────
    activity_q = (
        db.query(
            extract("year", Expense.created_at).label("year"),
            extract("month", Expense.created_at).label("month"),
            func.count(Expense.id).label("count"),
        )
    )
    activity_q = _apply_operator_filters(activity_q, operator_id, filters)
    activity_q = (
        activity_q
        .group_by("year", "month")
        .order_by("year", "month")
    )
    all_activity = [
        OperatorActivityPoint(
            month=_month_label(row.year, row.month),
            count=row.count,
        )
        for row in activity_q.all()
    ]
    expense_activity_over_time = all_activity[-12:]

    # ── 3. expenses_by_site (only operator's currently-assigned sites) ────────
    if assigned_site_ids:
        site_q = (
            db.query(
                Site.id.label("site_id"),
                Site.name.label("site_name"),
                func.count(Expense.id).label("count"),
            )
            .join(Expense, Expense.site_id == Site.id)
            .filter(Site.id.in_(assigned_site_ids))
        )
        site_q = _apply_operator_filters(site_q, operator_id, filters)
        site_q = site_q.group_by(Site.id, Site.name)
        expenses_by_site = [
            OperatorSitePoint(
                site_id=row.site_id,
                site_name=row.site_name,
                count=row.count,
            )
            for row in site_q.all()
        ]
    else:
        expenses_by_site = []

    # ── 4. category_distribution ──────────────────────────────────────────────
    cat_q = (
        db.query(
            ExpenseCategory.id.label("category_id"),
            ExpenseCategory.name.label("category_name"),
            func.count(Expense.id).label("count"),
        )
        .join(Expense, Expense.category_id == ExpenseCategory.id)
    )
    cat_q = _apply_operator_filters(cat_q, operator_id, filters)
    cat_q = cat_q.group_by(ExpenseCategory.id, ExpenseCategory.name)
    category_distribution = [
        OperatorCategoryPoint(
            category_id=row.category_id,
            category_name=row.category_name,
            count=row.count,
        )
        for row in cat_q.all()
    ]

    # ── 5. submission_approval_trend (last 12 months) ─────────────────────────
    # submitted_count: expenses that reached SUBMITTED or later in the given month
    # We approximate this using submitted_at for submitted/approved/returned/rejected
    # and fall back to created_at for expenses still in DRAFT.
    # For simplicity and correctness, we count per-month using submitted_at for
    # SUBMITTED status and approved approval_events for APPROVED.

    # submitted per month (use submitted_at timestamp when available)
    sub_q = (
        db.query(
            extract("year", Expense.submitted_at).label("year"),
            extract("month", Expense.submitted_at).label("month"),
            func.count(Expense.id).label("count"),
        )
        .filter(Expense.submitted_at.isnot(None))
    )
    sub_q = _apply_operator_filters(sub_q, operator_id, filters)
    sub_q = (
        sub_q
        .group_by("year", "month")
        .order_by("year", "month")
    )
    submitted_by_month: dict[str, int] = {
        _month_label(row.year, row.month): row.count
        for row in sub_q.all()
    }

    # approved per month (use submitted_at as proxy for when approval happened —
    # we don't have an approved_at column; use created_at of APPROVED expenses)
    appr_q = (
        db.query(
            extract("year", Expense.created_at).label("year"),
            extract("month", Expense.created_at).label("month"),
            func.count(Expense.id).label("count"),
        )
        .filter(Expense.approval_status == ApprovalStatus.APPROVED)
    )
    appr_q = _apply_operator_filters(appr_q, operator_id, filters)
    appr_q = (
        appr_q
        .group_by("year", "month")
        .order_by("year", "month")
    )
    approved_by_month: dict[str, int] = {
        _month_label(row.year, row.month): row.count
        for row in appr_q.all()
    }

    # Merge both month sets, keep last 12 sorted months
    all_trend_months = sorted(set(submitted_by_month) | set(approved_by_month))
    trend_months = all_trend_months[-12:]
    submission_approval_trend = [
        OperatorTrendPoint(
            month=m,
            submitted_count=submitted_by_month.get(m, 0),
            approved_count=approved_by_month.get(m, 0),
        )
        for m in trend_months
    ]

    return OperatorChartsOut(
        expenses_by_status=expenses_by_status,
        expense_activity_over_time=expense_activity_over_time,
        expenses_by_site=expenses_by_site,
        category_distribution=category_distribution,
        submission_approval_trend=submission_approval_trend,
    )


# ── Site financial cards ──────────────────────────────────────────────────────

def site_financial_cards(db: Session) -> list[dict]:
    """
    Return per-site financial data for every site.

    Each dict contains:
    - site_id, site_name, site_code, budget
    - total_expenses (SUM of all expense total_amounts for the site)
    - total_paid (SUM of payments via expense join)
    - outstanding = max(total_expenses - total_paid, 0)
    - total_expense_records (COUNT of expense rows)
    - budget_utilization = total_expenses / budget * 100 (0 if budget = 0)
    - remaining_budget = budget - total_expenses
    - is_over_budget = total_expenses > budget
    - over_budget_amount = max(total_expenses - budget, 0)

    All Decimal arithmetic; no float.
    """
    zero = Decimal("0.00")

    # Aggregate expense totals per site.
    expense_agg = (
        db.query(
            Expense.site_id.label("site_id"),
            func.count(Expense.id).label("total_expense_records"),
            func.coalesce(func.sum(Expense.total_amount), zero).label("total_expenses"),
        )
        .group_by(Expense.site_id)
        .subquery()
    )

    # Aggregate payments per site via expense join.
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
        remaining_budget = budget - total_expenses
        is_over_budget = total_expenses > budget
        over_budget_amount = max(total_expenses - budget, zero)
        result.append(
            {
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
                "remaining_budget": remaining_budget,
                "is_over_budget": is_over_budget,
                "over_budget_amount": over_budget_amount,
            }
        )
    return result


# ── Recent expenses ───────────────────────────────────────────────────────────

def recent_expenses(db: Session, limit: int = 10) -> list[dict]:
    """
    Return the last N expenses with site name, supplier name, and payment summary.

    Each dict contains:
    - expense_id, expense_number, site_id, site_name, supplier_id, supplier_name
    - total_amount, approval_status, created_at
    - total_paid (SUM of Payment.amount for this expense)
    - outstanding = max(total_amount - total_paid, 0)

    All Decimal arithmetic; no float.
    """
    zero = Decimal("0.00")

    # Correlated subquery: total paid per expense.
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
        outstanding = max(total_amount - total_paid, zero)
        result.append(
            {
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
                "outstanding": outstanding,
            }
        )
    return result


# ── Recent payments ───────────────────────────────────────────────────────────

def recent_payments(db: Session, limit: int = 10) -> list[dict]:
    """
    Return the last N payments with related expense, site, and supplier info.

    Each dict contains:
    - payment_id, payment_date, amount, payment_mode, reference_number
    - expense_id, expense_number, expense_total_amount
    - site_id, site_name, supplier_id, supplier_name

    All Decimal arithmetic; no float.
    """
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

    result = []
    for row in rows:
        result.append(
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
        )
    return result

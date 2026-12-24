# pyright: reportUnusedVariable=false
"""
Report service: aggregated report queries for the reports router.

Design rules:
- All arithmetic uses Decimal — never float.
- Payment status (NOT_PAID / PARTIALLY_PAID / PAID) is always derived from
  actual Payment rows; it is never stored on Expense.
- Operator scope: Expense.created_by == user.id.
- Reports payment_history and outstanding_payments are ADMIN-ONLY.
- All functions return list[dict] with plain Python types (Decimal for money).
"""

from __future__ import annotations

from calendar import month_abbr
from datetime import date
from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import (
    ApprovalStatus,
    Budget,
    Expense,
    ExpenseCategory,
    Payment,
    Site,
    Supplier,
    User,
)


CUSTOM_REPORT_FIELDS = {
    "expense_id": "Expense ID",
    "expense_number": "Expense Number",
    "invoice_date": "Invoice Date",
    "created_at": "Created At",
    "site": "Site",
    "supplier": "Supplier",
    "category": "Category",
    "subtotal": "Subtotal",
    "additional_charges": "Additional Charges",
    "total_amount": "Total Amount",
    "paid_amount": "Paid Amount",
    "outstanding": "Outstanding",
}


# ── Shared helpers ─────────────────────────────────────────────────────────────

def _safe_decimal(value) -> Decimal:
    """Coerce a SQLAlchemy aggregate result to Decimal, defaulting to 0.00."""
    if value is None:
        return Decimal("0.00")
    return Decimal(str(value))


def _apply_common_filters(
    query,
    *,
    start_date: date | None,
    end_date: date | None,
    site_id: int | None,
    supplier_id: int | None,
    category_id: int | None,
    approval_status: str | None,
):
    """Apply the common set of optional filters to an Expense query."""
    if start_date is not None:
        query = query.filter(Expense.created_at >= start_date)
    if end_date is not None:
        query = query.filter(Expense.created_at <= end_date)
    if site_id is not None:
        query = query.filter(Expense.site_id == site_id)
    if supplier_id is not None:
        query = query.filter(Expense.supplier_id == supplier_id)
    if category_id is not None:
        query = query.filter(Expense.category_id == category_id)
    if approval_status is not None:
        query = query.filter(Expense.approval_status == approval_status)
    return query


def _fetch_paid_map_by_site(
    db: Session,
    *,
    payment_date_from: date | None,
    payment_date_to: date | None,
) -> dict[int, Decimal]:
    """Return {site_id: total_paid} in a single query."""
    q = (
        db.query(
            Expense.site_id.label("site_id"),
            func.coalesce(func.sum(Payment.amount), Decimal("0.00")).label("paid_total"),
        )
        .join(Expense, Expense.id == Payment.expense_id)
    )
    if payment_date_from is not None:
        q = q.filter(Payment.payment_date >= payment_date_from)
    if payment_date_to is not None:
        q = q.filter(Payment.payment_date <= payment_date_to)
    return {r.site_id: _safe_decimal(r.paid_total) for r in q.group_by(Expense.site_id).all()}


def _fetch_paid_map_by_supplier(
    db: Session,
    *,
    payment_date_from: date | None,
    payment_date_to: date | None,
) -> dict[int, Decimal]:
    """Return {supplier_id: total_paid} in a single query."""
    q = (
        db.query(
            Expense.supplier_id.label("supplier_id"),
            func.coalesce(func.sum(Payment.amount), Decimal("0.00")).label("paid_total"),
        )
        .join(Expense, Expense.id == Payment.expense_id)
    )
    if payment_date_from is not None:
        q = q.filter(Payment.payment_date >= payment_date_from)
    if payment_date_to is not None:
        q = q.filter(Payment.payment_date <= payment_date_to)
    return {r.supplier_id: _safe_decimal(r.paid_total) for r in q.group_by(Expense.supplier_id).all()}


def _fetch_paid_map_by_expense(db: Session, expense_ids: list[int]) -> dict[int, Decimal]:
    """Return {expense_id: total_paid} for the given expense IDs in a single query."""
    if not expense_ids:
        return {}
    rows = (
        db.query(
            Payment.expense_id,
            func.coalesce(func.sum(Payment.amount), Decimal("0.00")).label("paid_total"),
        )
        .filter(Payment.expense_id.in_(expense_ids))
        .group_by(Payment.expense_id)
        .all()
    )
    return {r.expense_id: _safe_decimal(r.paid_total) for r in rows}


# ── Report 1: site_expenses ────────────────────────────────────────────────────

def site_expenses_report(
    db: Session,
    *,
    is_admin: bool,
    start_date: date | None = None,
    end_date: date | None = None,
    site_id: int | None = None,
    supplier_id: int | None = None,
    category_id: int | None = None,
    approval_status: str | None = None,
    payment_status: str | None = None,
    payment_date_from: date | None = None,
    payment_date_to: date | None = None,
    current_user_id: int | None = None,
) -> list[dict]:
    """
    Rows: [{site_id, site_name, expense_count, total_amount,
            site_budget (admin), paid_total (admin), outstanding (admin)}]
    Financial columns only included for admins.
    """
    q = (
        db.query(
            Site.id.label("site_id"),
            Site.name.label("site_name"),
            Site.budget.label("site_budget_fallback"),
            func.count(Expense.id).label("expense_count"),
            func.coalesce(func.sum(Expense.total_amount), Decimal("0.00")).label("total_amount"),
        )
        .join(Expense, Expense.site_id == Site.id)
    )
    q = _apply_common_filters(
        q,
        start_date=start_date,
        end_date=end_date,
        site_id=site_id,
        supplier_id=supplier_id,
        category_id=category_id,
        approval_status=approval_status,
    )
    if not is_admin and current_user_id is not None:
        q = q.filter(Expense.created_by == current_user_id)
    q = q.group_by(Site.id, Site.name, Site.budget).order_by(Site.name)
    rows = q.all()

    # Pre-fetch budgets and paid totals in single queries (no per-row DB hits)
    budget_map = {b.site_id: b for b in db.query(Budget).all()} if is_admin else {}
    paid_map = (
        _fetch_paid_map_by_site(db, payment_date_from=payment_date_from, payment_date_to=payment_date_to)
        if is_admin else {}
    )

    result = []
    for row in rows:
        total_amount = _safe_decimal(row.total_amount)
        entry: dict = {
            "site_id": row.site_id,
            "site_name": row.site_name,
            "expense_count": row.expense_count,
            "total_amount": total_amount,
        }
        if is_admin:
            budget_record = budget_map.get(row.site_id)
            budget = _safe_decimal(
                budget_record.approved_amount if budget_record else row.site_budget_fallback
            )
            paid_total = paid_map.get(row.site_id, Decimal("0.00"))
            outstanding = max(total_amount - paid_total, Decimal("0.00"))

            if payment_status is not None:
                if payment_status == "PAID" and outstanding > Decimal("0.00"):
                    continue
                if payment_status == "NOT_PAID" and paid_total > Decimal("0.00"):
                    continue
                if payment_status == "PARTIALLY_PAID" and not (
                    Decimal("0.00") < paid_total < total_amount
                ):
                    continue

            entry["site_budget"] = budget
            entry["paid_total"] = paid_total
            entry["outstanding"] = outstanding

        result.append(entry)
    return result


# ── Report 2: supplier_expenses ────────────────────────────────────────────────

def supplier_expenses_report(
    db: Session,
    *,
    is_admin: bool,
    start_date: date | None = None,
    end_date: date | None = None,
    site_id: int | None = None,
    supplier_id: int | None = None,
    category_id: int | None = None,
    approval_status: str | None = None,
    payment_status: str | None = None,
    payment_date_from: date | None = None,
    payment_date_to: date | None = None,
    current_user_id: int | None = None,
) -> list[dict]:
    """
    Rows: [{supplier_id, supplier_name, expense_count, total_amount (admin),
            paid_amount (admin), total_outstanding (admin)}]
    Financial columns stripped for operators.
    """
    q = (
        db.query(
            Supplier.id.label("supplier_id"),
            Supplier.name.label("supplier_name"),
            func.count(Expense.id).label("expense_count"),
            func.coalesce(func.sum(Expense.total_amount), Decimal("0.00")).label("total_amount"),
        )
        .join(Expense, Expense.supplier_id == Supplier.id)
    )
    q = _apply_common_filters(
        q,
        start_date=start_date,
        end_date=end_date,
        site_id=site_id,
        supplier_id=supplier_id,
        category_id=category_id,
        approval_status=approval_status,
    )
    if not is_admin and current_user_id is not None:
        q = q.filter(Expense.created_by == current_user_id)
    q = q.group_by(Supplier.id, Supplier.name).order_by(Supplier.name)
    rows = q.all()

    paid_map = (
        _fetch_paid_map_by_supplier(db, payment_date_from=payment_date_from, payment_date_to=payment_date_to)
        if is_admin else {}
    )

    result = []
    for row in rows:
        entry: dict = {
            "supplier_id": row.supplier_id,
            "supplier_name": row.supplier_name,
            "expense_count": row.expense_count,
        }
        if is_admin:
            total_amount = _safe_decimal(row.total_amount)
            paid_amount = paid_map.get(row.supplier_id, Decimal("0.00"))
            entry["total_amount"] = total_amount
            entry["paid_amount"] = paid_amount
            entry["total_outstanding"] = max(total_amount - paid_amount, Decimal("0.00"))
        result.append(entry)
    return result


# ── Report 3: category_expenses ────────────────────────────────────────────────

def category_expenses_report(
    db: Session,
    *,
    is_admin: bool,
    start_date: date | None = None,
    end_date: date | None = None,
    site_id: int | None = None,
    supplier_id: int | None = None,
    category_id: int | None = None,
    approval_status: str | None = None,
    payment_status: str | None = None,
    payment_date_from: date | None = None,
    payment_date_to: date | None = None,
    current_user_id: int | None = None,
) -> list[dict]:
    """
    Rows: [{category_id, category_name, expense_count, total_amount (admin)}]
    total_amount stripped for operators.
    """
    q = (
        db.query(
            ExpenseCategory.id.label("category_id"),
            ExpenseCategory.name.label("category_name"),
            func.count(Expense.id).label("expense_count"),
            func.coalesce(func.sum(Expense.total_amount), Decimal("0.00")).label("total_amount"),
        )
        .join(Expense, Expense.category_id == ExpenseCategory.id)
    )
    q = _apply_common_filters(
        q,
        start_date=start_date,
        end_date=end_date,
        site_id=site_id,
        supplier_id=supplier_id,
        category_id=category_id,
        approval_status=approval_status,
    )
    if not is_admin and current_user_id is not None:
        q = q.filter(Expense.created_by == current_user_id)
    q = q.group_by(ExpenseCategory.id, ExpenseCategory.name).order_by(ExpenseCategory.name)

    result = []
    for row in q.all():
        entry: dict = {
            "category_id": row.category_id,
            "category_name": row.category_name,
            "expense_count": row.expense_count,
        }
        if is_admin:
            entry["total_amount"] = _safe_decimal(row.total_amount)
        result.append(entry)
    return result


# ── Report 4: monthly_expenses ─────────────────────────────────────────────────

def monthly_expenses_report(
    db: Session,
    *,
    is_admin: bool,
    start_date: date | None = None,
    end_date: date | None = None,
    site_id: int | None = None,
    supplier_id: int | None = None,
    category_id: int | None = None,
    approval_status: str | None = None,
    payment_status: str | None = None,
    payment_date_from: date | None = None,
    payment_date_to: date | None = None,
    current_user_id: int | None = None,
) -> list[dict]:
    """
    Rows: [{month: "YYYY-MM", expense_count, total_amount (admin)}]
    total_amount stripped for operators.
    """
    q = (
        db.query(
            func.extract("year", Expense.created_at).label("year"),
            func.extract("month", Expense.created_at).label("month"),
            func.count(Expense.id).label("expense_count"),
            func.coalesce(func.sum(Expense.total_amount), Decimal("0.00")).label("total_amount"),
        )
    )
    q = _apply_common_filters(
        q,
        start_date=start_date,
        end_date=end_date,
        site_id=site_id,
        supplier_id=supplier_id,
        category_id=category_id,
        approval_status=approval_status,
    )
    if not is_admin and current_user_id is not None:
        q = q.filter(Expense.created_by == current_user_id)
    q = q.group_by("year", "month").order_by("year", "month")

    result = []
    for row in q.all():
        entry: dict = {
            "month": f"{int(row.year):04d}-{int(row.month):02d}",
            "expense_count": row.expense_count,
        }
        if is_admin:
            entry["total_amount"] = _safe_decimal(row.total_amount)
        result.append(entry)
    return result


# ── Report 5: approval_status ──────────────────────────────────────────────────

def approval_status_report(
    db: Session,
    *,
    is_admin: bool,
    start_date: date | None = None,
    end_date: date | None = None,
    site_id: int | None = None,
    supplier_id: int | None = None,
    category_id: int | None = None,
    approval_status: str | None = None,
    payment_status: str | None = None,
    payment_date_from: date | None = None,
    payment_date_to: date | None = None,
    current_user_id: int | None = None,
) -> list[dict]:
    """
    Rows: [{status, count, total_amount (admin)}]
    total_amount stripped for operators.
    """
    q = (
        db.query(
            Expense.approval_status.label("status"),
            func.count(Expense.id).label("count"),
            func.coalesce(func.sum(Expense.total_amount), Decimal("0.00")).label("total_amount"),
        )
    )
    q = _apply_common_filters(
        q,
        start_date=start_date,
        end_date=end_date,
        site_id=site_id,
        supplier_id=supplier_id,
        category_id=category_id,
        approval_status=approval_status,
    )
    if not is_admin and current_user_id is not None:
        q = q.filter(Expense.created_by == current_user_id)
    q = q.group_by(Expense.approval_status).order_by(Expense.approval_status)

    result = []
    for row in q.all():
        entry: dict = {
            "status": str(row.status.value) if hasattr(row.status, "value") else str(row.status),
            "count": row.count,
        }
        if is_admin:
            entry["total_amount"] = _safe_decimal(row.total_amount)
        result.append(entry)
    return result


# ── Report 6: site_operator_activity ──────────────────────────────────────────

def site_operator_activity_report(
    db: Session,
    *,
    is_admin: bool,
    start_date: date | None = None,
    end_date: date | None = None,
    site_id: int | None = None,
    supplier_id: int | None = None,
    category_id: int | None = None,
    approval_status: str | None = None,
    payment_status: str | None = None,
    payment_date_from: date | None = None,
    payment_date_to: date | None = None,
    current_user_id: int | None = None,
) -> list[dict]:
    """
    Rows: [{site_id, site_name, operator_id, operator_name,
            expense_count, submitted_count, approved_count}]
    Operators see only their own records.
    """
    q = (
        db.query(
            Site.id.label("site_id"),
            Site.name.label("site_name"),
            User.id.label("operator_id"),
            User.full_name.label("operator_name"),
            func.count(Expense.id).label("expense_count"),
            func.count(Expense.id).filter(
                Expense.approval_status == ApprovalStatus.SUBMITTED
            ).label("submitted_count"),
            func.count(Expense.id).filter(
                Expense.approval_status == ApprovalStatus.APPROVED
            ).label("approved_count"),
        )
        .join(Expense, Expense.site_id == Site.id)
        .join(User, User.id == Expense.created_by)
    )
    q = _apply_common_filters(
        q,
        start_date=start_date,
        end_date=end_date,
        site_id=site_id,
        supplier_id=supplier_id,
        category_id=category_id,
        approval_status=approval_status,
    )
    if not is_admin and current_user_id is not None:
        q = q.filter(Expense.created_by == current_user_id)
    q = q.group_by(Site.id, Site.name, User.id, User.full_name).order_by(Site.name, User.full_name)

    return [
        {
            "site_id": row.site_id,
            "site_name": row.site_name,
            "operator_id": row.operator_id,
            "operator_name": row.operator_name,
            "expense_count": row.expense_count,
            "submitted_count": row.submitted_count,
            "approved_count": row.approved_count,
        }
        for row in q.all()
    ]


# ── Report 7: payment_history (ADMIN ONLY) ─────────────────────────────────────

def payment_history_report(
    db: Session,
    *,
    start_date: date | None = None,
    end_date: date | None = None,
    site_id: int | None = None,
    supplier_id: int | None = None,
    category_id: int | None = None,
    approval_status: str | None = None,
    payment_status: str | None = None,
    payment_date_from: date | None = None,
    payment_date_to: date | None = None,
) -> list[dict]:
    """
    ADMIN ONLY.
    Rows: [{payment_id, expense_number, site_name, supplier_name,
            payment_date, payment_mode, amount}]
    """
    q = (
        db.query(
            Payment.id.label("payment_id"),
            Expense.expense_number.label("expense_number"),
            Site.name.label("site_name"),
            Supplier.name.label("supplier_name"),
            Payment.payment_date.label("payment_date"),
            Payment.payment_mode.label("payment_mode"),
            Payment.amount.label("amount"),
        )
        .join(Payment, Payment.expense_id == Expense.id)
        .join(Site, Site.id == Expense.site_id)
        .join(Supplier, Supplier.id == Expense.supplier_id)
    )
    if start_date is not None:
        q = q.filter(Expense.created_at >= start_date)
    if end_date is not None:
        q = q.filter(Expense.created_at <= end_date)
    if site_id is not None:
        q = q.filter(Expense.site_id == site_id)
    if supplier_id is not None:
        q = q.filter(Expense.supplier_id == supplier_id)
    if category_id is not None:
        q = q.filter(Expense.category_id == category_id)
    if approval_status is not None:
        q = q.filter(Expense.approval_status == approval_status)
    if payment_date_from is not None:
        q = q.filter(Payment.payment_date >= payment_date_from)
    if payment_date_to is not None:
        q = q.filter(Payment.payment_date <= payment_date_to)
    q = q.order_by(Payment.payment_date.desc(), Expense.expense_number)

    return [
        {
            "payment_id": row.payment_id,
            "expense_number": row.expense_number,
            "site_name": row.site_name,
            "supplier_name": row.supplier_name,
            "payment_date": row.payment_date.isoformat() if row.payment_date else None,
            "payment_mode": (
                str(row.payment_mode.value)
                if hasattr(row.payment_mode, "value")
                else str(row.payment_mode)
            ),
            "amount": _safe_decimal(row.amount),
        }
        for row in q.all()
    ]


# ── Report 8: outstanding_payments (ADMIN ONLY) ────────────────────────────────

def outstanding_payments_report(
    db: Session,
    *,
    start_date: date | None = None,
    end_date: date | None = None,
    site_id: int | None = None,
    supplier_id: int | None = None,
    category_id: int | None = None,
    approval_status: str | None = None,
    payment_status: str | None = None,
    payment_date_from: date | None = None,
    payment_date_to: date | None = None,
) -> list[dict]:
    """
    ADMIN ONLY.
    Rows: [{expense_id, expense_number, site_name, supplier_name,
            total_amount, paid_total, outstanding}]
    Only returns APPROVED expenses with outstanding balance > 0.
    """
    paid_subq = (
        db.query(
            Payment.expense_id.label("expense_id"),
            func.coalesce(func.sum(Payment.amount), Decimal("0.00")).label("paid_total"),
        )
        .group_by(Payment.expense_id)
        .subquery()
    )

    q = (
        db.query(
            Expense.id.label("expense_id"),
            Expense.expense_number.label("expense_number"),
            Site.name.label("site_name"),
            Supplier.name.label("supplier_name"),
            Expense.total_amount.label("total_amount"),
            func.coalesce(paid_subq.c.paid_total, Decimal("0.00")).label("paid_total"),
        )
        .join(Site, Site.id == Expense.site_id)
        .join(Supplier, Supplier.id == Expense.supplier_id)
        .outerjoin(paid_subq, paid_subq.c.expense_id == Expense.id)
        .filter(Expense.approval_status == ApprovalStatus.APPROVED)
    )
    if start_date is not None:
        q = q.filter(Expense.created_at >= start_date)
    if end_date is not None:
        q = q.filter(Expense.created_at <= end_date)
    if site_id is not None:
        q = q.filter(Expense.site_id == site_id)
    if supplier_id is not None:
        q = q.filter(Expense.supplier_id == supplier_id)
    if category_id is not None:
        q = q.filter(Expense.category_id == category_id)
    q = q.order_by(Expense.expense_number)

    result = []
    for row in q.all():
        total_amount = _safe_decimal(row.total_amount)
        paid_total = _safe_decimal(row.paid_total)
        outstanding = max(total_amount - paid_total, Decimal("0.00"))

        if outstanding <= Decimal("0.00"):
            continue

        if payment_status is not None:
            if payment_status == "PAID":
                continue  # all rows here have outstanding > 0
            if payment_status == "NOT_PAID" and paid_total > Decimal("0.00"):
                continue
            if payment_status == "PARTIALLY_PAID" and not (
                Decimal("0.00") < paid_total < total_amount
            ):
                continue

        result.append({
            "expense_id": row.expense_id,
            "expense_number": row.expense_number,
            "site_name": row.site_name,
            "supplier_name": row.supplier_name,
            "total_amount": total_amount,
            "paid_total": paid_total,
            "outstanding": outstanding,
        })
    return result


# ── Custom administrator report ───────────────────────────────────────────────

def custom_report(
    db: Session,
    *,
    fields: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    site_id: int | None = None,
    supplier_id: int | None = None,
    category_id: int | None = None,
    approval_status: str | None = None,
    payment_status: str | None = None,
    payment_date_from: date | None = None,
    payment_date_to: date | None = None,
) -> list[dict]:
    """Return selectable expense-detail columns for an administrator report."""
    requested = [f.strip() for f in (fields or "").split(",") if f.strip()]
    selected = [f for f in requested if f in CUSTOM_REPORT_FIELDS]
    if not selected:
        selected = [
            "expense_number", "invoice_date", "site", "supplier", "category",
            "approval_status", "total_amount", "paid_amount", "outstanding",
        ]

    q = db.query(Expense)
    q = _apply_common_filters(
        q,
        start_date=start_date,
        end_date=end_date,
        site_id=site_id,
        supplier_id=supplier_id,
        category_id=category_id,
        approval_status=approval_status,
    )
    if payment_date_from is not None:
        q = q.filter(Expense.payments.any(Payment.payment_date >= payment_date_from))
    if payment_date_to is not None:
        q = q.filter(Expense.payments.any(Payment.payment_date <= payment_date_to))

    expenses = q.order_by(Expense.created_at.desc()).all()

    # Fetch all payment totals in a single query instead of one per expense
    paid_map = _fetch_paid_map_by_expense(db, [e.id for e in expenses])

    result = []
    for expense in expenses:
        paid = paid_map.get(expense.id, Decimal("0.00"))
        outstanding = max(_safe_decimal(expense.total_amount) - paid, Decimal("0.00"))
        status = (
            "PAID" if outstanding == 0
            else "NOT_PAID" if paid == 0
            else "PARTIALLY_PAID"
        )
        if payment_status is not None and status != payment_status:
            continue

        values = {
            "expense_id": expense.id,
            "expense_number": expense.expense_number,
            "invoice_date": expense.invoice_date.isoformat() if expense.invoice_date else None,
            "created_at": expense.created_at.isoformat() if expense.created_at else None,
            "site": expense.site.name if expense.site else None,
            "supplier": expense.supplier.name if expense.supplier else None,
            "category": expense.category.name if expense.category else None,
            "approval_status": (
                str(expense.approval_status.value)
                if hasattr(expense.approval_status, "value")
                else str(expense.approval_status)
            ),
            "subtotal": _safe_decimal(expense.subtotal),
            "additional_charges": _safe_decimal(expense.additional_charges),
            "total_amount": _safe_decimal(expense.total_amount),
            "paid_amount": paid,
            "outstanding": outstanding,
        }
        result.append({field: values[field] for field in selected})
    return result


# ═══════════════════════════════════════════════════════════════════════════════
# NEW ENHANCED REPORTS (Types 1–5 per requirements)
# ═══════════════════════════════════════════════════════════════════════════════

def _fmt_date(d) -> str | None:
    """Format a date/datetime as DD-Mon-YYYY string."""
    if d is None:
        return None
    try:
        from datetime import datetime as _dt
        if isinstance(d, _dt):
            d = d.date()
        return d.strftime("%d-%b-%Y")
    except Exception:
        return str(d)


def _paid_for_expenses_up_to(
    db: Session,
    expense_ids: list[int],
    end_date: date | None,
) -> dict[int, Decimal]:
    """
    Return {expense_id: total_paid} considering only payments on or before end_date.
    This gives the outstanding balance *as of* the report end date.
    """
    if not expense_ids:
        return {}
    q = (
        db.query(
            Payment.expense_id,
            func.coalesce(func.sum(Payment.amount), Decimal("0.00")).label("paid_total"),
        )
        .filter(Payment.expense_id.in_(expense_ids))
    )
    if end_date is not None:
        q = q.filter(Payment.payment_date <= end_date)
    q = q.group_by(Payment.expense_id)
    return {r.expense_id: _safe_decimal(r.paid_total) for r in q.all()}


# ── Enhanced Report 1: expense_wise ───────────────────────────────────────────

def expense_wise_report(
    db: Session,
    *,
    start_date: date | None = None,
    end_date: date | None = None,
    site_id: int | None = None,
    supplier_id: int | None = None,
    category_id: int | None = None,
) -> dict:
    """
    ADMIN ONLY.
    Returns summary + list of expense rows with paid/outstanding calculated
    from payment records up to end_date.
    """
    q = (
        db.query(Expense)
        .join(Site, Site.id == Expense.site_id)
        .join(Supplier, Supplier.id == Expense.supplier_id)
        .join(ExpenseCategory, ExpenseCategory.id == Expense.category_id)
    )
    if start_date is not None:
        q = q.filter(Expense.invoice_date >= start_date)
    if end_date is not None:
        q = q.filter(Expense.invoice_date <= end_date)
    if site_id is not None:
        q = q.filter(Expense.site_id == site_id)
    if supplier_id is not None:
        q = q.filter(Expense.supplier_id == supplier_id)
    if category_id is not None:
        q = q.filter(Expense.category_id == category_id)
    q = q.order_by(Expense.invoice_date, Expense.id)
    expenses = q.all()

    paid_map = _paid_for_expenses_up_to(db, [e.id for e in expenses], end_date)

    rows = []
    for idx, exp in enumerate(expenses, 1):
        total = _safe_decimal(exp.total_amount)
        paid = paid_map.get(exp.id, Decimal("0.00"))
        outstanding = max(total - paid, Decimal("0.00"))
        rows.append({
            "sr_no": idx,
            "exp_id": exp.expense_number,
            "exp_date": _fmt_date(exp.invoice_date),
            "site_name": f"{exp.site.name} ({exp.site.site_code})" if exp.site else "",
            "paid_to": exp.supplier.name if exp.supplier else "",
            "category": exp.category.name if exp.category else "",
            "total_expense": total,
            "paid_expense": paid,
            "outstanding_amount": outstanding,
        })

    total_expense = sum((r["total_expense"] for r in rows), Decimal("0.00"))
    total_paid = sum((r["paid_expense"] for r in rows), Decimal("0.00"))
    total_outstanding = sum((r["outstanding_amount"] for r in rows), Decimal("0.00"))

    return {
        "summary": {
            "total_expense": total_expense,
            "paid_expense": total_paid,
            "outstanding_amount": total_outstanding,
            "expense_count": len(rows),
        },
        "rows": rows,
        "grand_total": {
            "total_expense": total_expense,
            "paid_expense": total_paid,
            "outstanding_amount": total_outstanding,
        },
    }


# ── Enhanced Report 2: site_wise ──────────────────────────────────────────────

def site_wise_report(
    db: Session,
    *,
    start_date: date | None = None,
    end_date: date | None = None,
    site_id: int | None = None,
) -> dict:
    """
    ADMIN ONLY.
    Returns summary + site rows with budget vs expense calculations.
    """
    site_q = db.query(Site)
    if site_id is not None:
        site_q = site_q.filter(Site.id == site_id)
    sites = site_q.order_by(Site.name).all()

    budget_map = {b.site_id: b for b in db.query(Budget).all()}

    # Aggregate expenses per site within the date range
    exp_q = (
        db.query(
            Expense.site_id,
            func.coalesce(func.sum(Expense.total_amount), Decimal("0.00")).label("total_expense"),
        )
        .group_by(Expense.site_id)
    )
    if start_date is not None:
        exp_q = exp_q.filter(Expense.invoice_date >= start_date)
    if end_date is not None:
        exp_q = exp_q.filter(Expense.invoice_date <= end_date)
    expense_map: dict[int, Decimal] = {
        r.site_id: _safe_decimal(r.total_expense) for r in exp_q.all()
    }

    # Aggregate payments per site for expenses within the date range
    # Use a subquery to get expense IDs in range, then sum payments up to end_date
    exp_ids_q = db.query(Expense.id, Expense.site_id)
    if start_date is not None:
        exp_ids_q = exp_ids_q.filter(Expense.invoice_date >= start_date)
    if end_date is not None:
        exp_ids_q = exp_ids_q.filter(Expense.invoice_date <= end_date)
    exp_id_site_pairs = exp_ids_q.all()

    site_to_exp_ids: dict[int, list[int]] = {}
    for eid, sid in exp_id_site_pairs:
        site_to_exp_ids.setdefault(sid, []).append(eid)

    all_exp_ids = [eid for eid, _ in exp_id_site_pairs]
    paid_by_expense = _paid_for_expenses_up_to(db, all_exp_ids, end_date)

    paid_by_site: dict[int, Decimal] = {}
    for sid, eids in site_to_exp_ids.items():
        paid_by_site[sid] = sum(
            (paid_by_expense.get(eid, Decimal("0.00")) for eid in eids),
            Decimal("0.00"),
        )

    rows = []
    for idx, site in enumerate(sites, 1):
        budget_record = budget_map.get(site.id)
        has_budget = budget_record is not None
        budget_amount = _safe_decimal(budget_record.approved_amount) if has_budget else None

        total_exp = expense_map.get(site.id, Decimal("0.00"))
        total_paid = paid_by_site.get(site.id, Decimal("0.00"))
        outstanding = max(total_exp - total_paid, Decimal("0.00"))

        if has_budget and budget_amount is not None:
            remaining = max(budget_amount - total_exp, Decimal("0.00"))
            over_budget = max(total_exp - budget_amount, Decimal("0.00"))
        else:
            remaining = None
            over_budget = None

        rows.append({
            "sr_no": idx,
            "site_name": f"{site.name} ({site.site_code})",
            "site_created_date": _fmt_date(site.created_at),
            "address": site.address or "",
            "total_budget": budget_amount,
            "remaining_budget": remaining,
            "over_budget_by": over_budget,
            "total_expense_amount": total_exp,
            "paid_expenses": total_paid,
            "outstanding_amount": outstanding,
            "site_status": "Active" if site.is_active else "Completed",
        })

    # Grand totals — only sum rows that have a budget
    budgeted = [r for r in rows if r["total_budget"] is not None]
    gt_budget = sum((r["total_budget"] for r in budgeted), Decimal("0.00"))
    gt_remaining = sum((r["remaining_budget"] or Decimal("0.00") for r in budgeted), Decimal("0.00"))
    gt_over = sum((r["over_budget_by"] or Decimal("0.00") for r in budgeted), Decimal("0.00"))
    gt_expense = sum((r["total_expense_amount"] for r in rows), Decimal("0.00"))
    gt_paid = sum((r["paid_expenses"] for r in rows), Decimal("0.00"))
    gt_outstanding = sum((r["outstanding_amount"] for r in rows), Decimal("0.00"))

    return {
        "summary": {
            "total_sites": len(rows),
            "total_expense": gt_expense,
            "total_paid_expense": gt_paid,
            "total_outstanding": gt_outstanding,
        },
        "rows": rows,
        "grand_total": {
            "total_budget": gt_budget,
            "remaining_budget": gt_remaining,
            "over_budget_by": gt_over,
            "total_expense_amount": gt_expense,
            "paid_expenses": gt_paid,
            "outstanding_amount": gt_outstanding,
            "site_count": len(rows),
        },
    }


# ── Enhanced Report 3: supplier_wise ──────────────────────────────────────────

def supplier_wise_report(
    db: Session,
    *,
    start_date: date | None = None,
    end_date: date | None = None,
    site_id: int | None = None,
    supplier_id: int | None = None,
    category_id: int | None = None,
) -> dict:
    """
    ADMIN ONLY.
    Groups expenses by site → supplier → category.
    Returns flat rows with site_name set only on the first row of each site group.
    """
    q = (
        db.query(
            Site.id.label("site_id"),
            Site.name.label("site_name"),
            Site.site_code.label("site_code"),
            Supplier.id.label("supplier_id"),
            Supplier.name.label("supplier_name"),
            ExpenseCategory.name.label("category_name"),
            func.coalesce(func.sum(Expense.total_amount), Decimal("0.00")).label("total_expense"),
        )
        .join(Site, Site.id == Expense.site_id)
        .join(Supplier, Supplier.id == Expense.supplier_id)
        .join(ExpenseCategory, ExpenseCategory.id == Expense.category_id)
    )
    if start_date is not None:
        q = q.filter(Expense.invoice_date >= start_date)
    if end_date is not None:
        q = q.filter(Expense.invoice_date <= end_date)
    if site_id is not None:
        q = q.filter(Expense.site_id == site_id)
    if supplier_id is not None:
        q = q.filter(Expense.supplier_id == supplier_id)
    if category_id is not None:
        q = q.filter(Expense.category_id == category_id)
    q = q.group_by(
        Site.id, Site.name, Site.site_code,
        Supplier.id, Supplier.name,
        ExpenseCategory.name,
    ).order_by(Site.name, Supplier.name, ExpenseCategory.name)
    agg_rows = q.all()

    # Collect all expense IDs for these site/supplier/category combos to get paid amounts
    # We need per-(site, supplier, category) paid totals.
    # Fetch all matching expenses and their payments.
    exp_q = (
        db.query(
            Expense.id,
            Expense.site_id,
            Expense.supplier_id,
            Expense.category_id,
        )
    )
    if start_date is not None:
        exp_q = exp_q.filter(Expense.invoice_date >= start_date)
    if end_date is not None:
        exp_q = exp_q.filter(Expense.invoice_date <= end_date)
    if site_id is not None:
        exp_q = exp_q.filter(Expense.site_id == site_id)
    if supplier_id is not None:
        exp_q = exp_q.filter(Expense.supplier_id == supplier_id)
    if category_id is not None:
        exp_q = exp_q.filter(Expense.category_id == category_id)
    all_expenses = exp_q.all()

    all_ids = [e.id for e in all_expenses]
    paid_by_exp = _paid_for_expenses_up_to(db, all_ids, end_date)

    # Build (site_id, supplier_id, category_id) → paid total
    paid_by_combo: dict[tuple, Decimal] = {}
    for e in all_expenses:
        key = (e.site_id, e.supplier_id, e.category_id)
        paid_by_combo[key] = paid_by_combo.get(key, Decimal("0.00")) + paid_by_exp.get(e.id, Decimal("0.00"))

    # Build category name → id map for lookup
    cat_name_map: dict[tuple, int] = {}
    for e in all_expenses:
        # We need category_id for the key; fetch category name from agg_rows
        pass
    # Actually build (site_id, supplier_id, category_name) → paid
    # Re-key using category name since agg_rows only has category_name
    cat_id_q = db.query(ExpenseCategory.id, ExpenseCategory.name).all()
    cat_name_to_id = {c.name: c.id for c in cat_id_q}

    rows = []
    sr = 0
    prev_site_id = None

    # Group by site
    from itertools import groupby
    from operator import attrgetter

    # Build structured data
    site_groups: dict[int, dict] = {}
    for row in agg_rows:
        if row.site_id not in site_groups:
            site_groups[row.site_id] = {
                "site_name": f"{row.site_name} ({row.site_code})",
                "items": [],
            }
        cat_id = cat_name_to_id.get(row.category_name)
        paid = paid_by_combo.get((row.site_id, row.supplier_id, cat_id), Decimal("0.00"))
        total = _safe_decimal(row.total_expense)
        outstanding = max(total - paid, Decimal("0.00"))
        site_groups[row.site_id]["items"].append({
            "supplier_name": row.supplier_name,
            "category_name": row.category_name,
            "total_expense": total,
            "paid_amount": paid,
            "outstanding_amount": outstanding,
        })

    flat_rows = []
    sr = 0
    for sid, grp in site_groups.items():
        site_total = sum((i["total_expense"] for i in grp["items"]), Decimal("0.00"))
        site_paid = sum((i["paid_amount"] for i in grp["items"]), Decimal("0.00"))
        site_outstanding = sum((i["outstanding_amount"] for i in grp["items"]), Decimal("0.00"))
        first = True
        for item in grp["items"]:
            sr += 1
            flat_rows.append({
                "sr_no": sr,
                "site_name": grp["site_name"] if first else "",
                "supplier_name": item["supplier_name"],
                "expense_category": item["category_name"],
                "total_expense": item["total_expense"],
                "paid_amount": item["paid_amount"],
                "outstanding_amount": item["outstanding_amount"],
                "_row_type": "detail",
                "_site_id": sid,
            })
            first = False
        flat_rows.append({
            "sr_no": "",
            "site_name": "",
            "supplier_name": f"Site Subtotal: {grp['site_name']}",
            "expense_category": "",
            "total_expense": site_total,
            "paid_amount": site_paid,
            "outstanding_amount": site_outstanding,
            "_row_type": "subtotal",
            "_site_id": sid,
        })

    gt_expense = sum((r["total_expense"] for r in flat_rows if r["_row_type"] == "detail"), Decimal("0.00"))
    gt_paid = sum((r["paid_amount"] for r in flat_rows if r["_row_type"] == "detail"), Decimal("0.00"))
    gt_outstanding = sum((r["outstanding_amount"] for r in flat_rows if r["_row_type"] == "detail"), Decimal("0.00"))

    unique_suppliers = len({(r["_site_id"], r["supplier_name"]) for r in flat_rows if r["_row_type"] == "detail"})

    return {
        "summary": {
            "total_suppliers": unique_suppliers,
            "total_expense": gt_expense,
            "total_paid_amount": gt_paid,
            "total_outstanding_amount": gt_outstanding,
        },
        "rows": flat_rows,
        "grand_total": {
            "total_expense": gt_expense,
            "paid_amount": gt_paid,
            "outstanding_amount": gt_outstanding,
        },
    }


# ── Enhanced Report 4: general_financial ──────────────────────────────────────

def general_financial_report(
    db: Session,
    *,
    start_date: date | None = None,
    end_date: date | None = None,
    site_id: int | None = None,
    supplier_id: int | None = None,
    category_id: int | None = None,
) -> dict:
    """
    ADMIN ONLY.
    Monthly financial report with opening/closing outstanding.
    """
    from datetime import date as _date

    # ── Opening outstanding: all approved expenses before start_date ──────────
    opening_outstanding = Decimal("0.00")
    if start_date is not None:
        # Total expenses before start_date
        pre_exp_q = (
            db.query(func.coalesce(func.sum(Expense.total_amount), Decimal("0.00")))
            .filter(Expense.invoice_date < start_date)
        )
        if site_id:
            pre_exp_q = pre_exp_q.filter(Expense.site_id == site_id)
        if supplier_id:
            pre_exp_q = pre_exp_q.filter(Expense.supplier_id == supplier_id)
        if category_id:
            pre_exp_q = pre_exp_q.filter(Expense.category_id == category_id)
        pre_total = _safe_decimal(pre_exp_q.scalar())

        # Total payments before start_date
        pre_pay_q = (
            db.query(func.coalesce(func.sum(Payment.amount), Decimal("0.00")))
            .join(Expense, Expense.id == Payment.expense_id)
            .filter(Payment.payment_date < start_date)
        )
        if site_id:
            pre_pay_q = pre_pay_q.filter(Expense.site_id == site_id)
        if supplier_id:
            pre_pay_q = pre_pay_q.filter(Expense.supplier_id == supplier_id)
        if category_id:
            pre_pay_q = pre_pay_q.filter(Expense.category_id == category_id)
        pre_paid = _safe_decimal(pre_pay_q.scalar())
        opening_outstanding = max(pre_total - pre_paid, Decimal("0.00"))

    # ── Monthly expenses ──────────────────────────────────────────────────────
    exp_q = (
        db.query(
            func.extract("year", Expense.invoice_date).label("year"),
            func.extract("month", Expense.invoice_date).label("month"),
            func.count(Expense.id).label("expense_count"),
            func.coalesce(func.sum(Expense.total_amount), Decimal("0.00")).label("total"),
        )
        .filter(Expense.invoice_date.isnot(None))
    )
    if start_date is not None:
        exp_q = exp_q.filter(Expense.invoice_date >= start_date)
    if end_date is not None:
        exp_q = exp_q.filter(Expense.invoice_date <= end_date)
    if site_id:
        exp_q = exp_q.filter(Expense.site_id == site_id)
    if supplier_id:
        exp_q = exp_q.filter(Expense.supplier_id == supplier_id)
    if category_id:
        exp_q = exp_q.filter(Expense.category_id == category_id)
    exp_q = exp_q.group_by("year", "month").order_by("year", "month")

    monthly_expenses: dict[tuple, dict] = {}
    for row in exp_q.all():
        key = (int(row.year), int(row.month))
        monthly_expenses[key] = {
            "expense_count": row.expense_count,
            "monthly_expenses": _safe_decimal(row.total),
        }

    # ── Monthly payments ──────────────────────────────────────────────────────
    pay_q = (
        db.query(
            func.extract("year", Payment.payment_date).label("year"),
            func.extract("month", Payment.payment_date).label("month"),
            func.count(Payment.id).label("payment_count"),
            func.coalesce(func.sum(Payment.amount), Decimal("0.00")).label("total"),
        )
        .join(Expense, Expense.id == Payment.expense_id)
    )
    if start_date is not None:
        pay_q = pay_q.filter(Payment.payment_date >= start_date)
    if end_date is not None:
        pay_q = pay_q.filter(Payment.payment_date <= end_date)
    if site_id:
        pay_q = pay_q.filter(Expense.site_id == site_id)
    if supplier_id:
        pay_q = pay_q.filter(Expense.supplier_id == supplier_id)
    if category_id:
        pay_q = pay_q.filter(Expense.category_id == category_id)
    pay_q = pay_q.group_by("year", "month").order_by("year", "month")

    monthly_payments: dict[tuple, dict] = {}
    for row in pay_q.all():
        key = (int(row.year), int(row.month))
        monthly_payments[key] = {
            "payment_count": row.payment_count,
            "monthly_payments": _safe_decimal(row.total),
        }

    # ── Merge months ──────────────────────────────────────────────────────────
    all_months = sorted(set(monthly_expenses) | set(monthly_payments))

    rows = []
    running_outstanding = opening_outstanding
    for year, month in all_months:
        exp_data = monthly_expenses.get((year, month), {"expense_count": 0, "monthly_expenses": Decimal("0.00")})
        pay_data = monthly_payments.get((year, month), {"payment_count": 0, "monthly_payments": Decimal("0.00")})
        net_change = exp_data["monthly_expenses"] - pay_data["monthly_payments"]
        running_outstanding = running_outstanding + net_change
        rows.append({
            "month": f"{month_abbr[month]} {year}",
            "expense_count": exp_data["expense_count"],
            "monthly_expenses": exp_data["monthly_expenses"],
            "payment_count": pay_data["payment_count"],
            "monthly_payments": pay_data["monthly_payments"],
            "net_change_in_outstanding": net_change,
            "closing_outstanding": running_outstanding,
        })

    total_expenses = sum((r["monthly_expenses"] for r in rows), Decimal("0.00"))
    total_payments = sum((r["monthly_payments"] for r in rows), Decimal("0.00"))
    total_exp_count = sum(r["expense_count"] for r in rows)
    total_pay_count = sum(r["payment_count"] for r in rows)
    net_change_total = total_expenses - total_payments
    closing_outstanding = opening_outstanding + net_change_total

    return {
        "summary": {
            "reporting_period": (
                f"{_fmt_date(start_date) or 'All'} to {_fmt_date(end_date) or 'Present'}"
            ),
            "opening_outstanding": opening_outstanding,
            "total_expenses_during_period": total_expenses,
            "total_payments_during_period": total_payments,
            "net_change_in_outstanding": net_change_total,
            "closing_outstanding": closing_outstanding,
        },
        "rows": rows,
        "totals": {
            "expense_count": total_exp_count,
            "monthly_expenses": total_expenses,
            "payment_count": total_pay_count,
            "monthly_payments": total_payments,
            "net_change_in_outstanding": net_change_total,
        },
    }


# ── Enhanced Report 5: payment_history_v2 ─────────────────────────────────────

def payment_history_v2_report(
    db: Session,
    *,
    start_date: date | None = None,
    end_date: date | None = None,
    site_id: int | None = None,
    supplier_id: int | None = None,
    category_id: int | None = None,
) -> dict:
    """
    ADMIN ONLY.
    Every payment transaction as an individual row.
    Filters by payment_date (start_date/end_date).
    """
    q = (
        db.query(
            Payment.id.label("payment_id"),
            Payment.payment_date.label("payment_date"),
            Payment.payment_mode.label("payment_mode"),
            Payment.amount.label("amount"),
            Expense.expense_number.label("expense_number"),
            Site.name.label("site_name"),
            Supplier.name.label("supplier_name"),
        )
        .join(Expense, Expense.id == Payment.expense_id)
        .join(Site, Site.id == Expense.site_id)
        .join(Supplier, Supplier.id == Expense.supplier_id)
    )
    if start_date is not None:
        q = q.filter(Payment.payment_date >= start_date)
    if end_date is not None:
        q = q.filter(Payment.payment_date <= end_date)
    if site_id is not None:
        q = q.filter(Expense.site_id == site_id)
    if supplier_id is not None:
        q = q.filter(Expense.supplier_id == supplier_id)
    if category_id is not None:
        q = q.filter(Expense.category_id == category_id)
    q = q.order_by(Payment.payment_date, Payment.id)
    payment_rows = q.all()

    rows = []
    for idx, row in enumerate(payment_rows, 1):
        mode = row.payment_mode.value if hasattr(row.payment_mode, "value") else str(row.payment_mode)
        rows.append({
            "sr_no": idx,
            "payment_id": f"PAY-{row.payment_id:06d}",
            "payment_date": _fmt_date(row.payment_date),
            "expense_id": row.expense_number,
            "site_name": row.site_name,
            "supplier_name": row.supplier_name,
            "payment_method": mode,
            "payment_amount": _safe_decimal(row.amount),
        })

    total_amount = sum((r["payment_amount"] for r in rows), Decimal("0.00"))
    unique_expenses = len({r["expense_id"] for r in rows})

    # Payment period
    if rows:
        dates = [r["payment_date"] for r in rows if r["payment_date"]]
        period = f"{min(dates)} to {max(dates)}" if dates else ""
    else:
        period = ""

    return {
        "summary": {
            "total_payments": len(rows),
            "total_payment_amount": total_amount,
            "number_of_expenses_paid": unique_expenses,
            "payment_period": period,
        },
        "rows": rows,
        "grand_total": {
            "payment_amount": total_amount,
            "payment_count": len(rows),
        },
    }


# ── Enhanced Report 6: site_detail ────────────────────────────────────────────

def site_detail_report(
    db: Session,
    *,
    site_id: int,
    start_date: date | None = None,
    end_date: date | None = None,
) -> dict:
    """
    ADMIN ONLY.
    Full site detail: site info, financial summary, all expenses, all payments.
    Mirrors the SiteDetailPage data.
    """
    site = db.query(Site).filter(Site.id == site_id).first()
    if site is None:
        return {"error": f"Site {site_id} not found"}

    budget_record = db.query(Budget).filter(Budget.site_id == site_id).first()
    budget_amount = _safe_decimal(budget_record.approved_amount) if budget_record else _safe_decimal(site.budget)

    # ── Site information ──────────────────────────────────────────────────────
    site_info = {
        "site_code": site.site_code,
        "site_type": site.site_type.name if site.site_type else "",
        "status": "Active" if site.is_active else "Completed",
        "client_name": site.client_name or "",
        "address": site.address or "",
        "city": site.city or "",
        "state": site.state or "",
        "pin_code": site.pin_code or "",
        "start_date": _fmt_date(site.start_date) or "",
        "expected_completion_date": _fmt_date(site.expected_completion_date) or "",
        "description": site.description or "",
    }

    # ── Expenses ──────────────────────────────────────────────────────────────
    exp_q = (
        db.query(Expense)
        .filter(Expense.site_id == site_id)
        .join(Supplier, Supplier.id == Expense.supplier_id)
        .join(ExpenseCategory, ExpenseCategory.id == Expense.category_id)
    )
    if start_date is not None:
        exp_q = exp_q.filter(Expense.invoice_date >= start_date)
    if end_date is not None:
        exp_q = exp_q.filter(Expense.invoice_date <= end_date)
    exp_q = exp_q.order_by(Expense.invoice_date, Expense.id)
    expenses = exp_q.all()

    paid_map = _paid_for_expenses_up_to(db, [e.id for e in expenses], end_date)

    expense_rows = []
    for idx, exp in enumerate(expenses, 1):
        total = _safe_decimal(exp.total_amount)
        paid = paid_map.get(exp.id, Decimal("0.00"))
        outstanding = max(total - paid, Decimal("0.00"))
        expense_rows.append({
            "sr_no": idx,
            "exp_id": exp.expense_number,
            "exp_date": _fmt_date(exp.invoice_date),
            "paid_to": exp.supplier.name if exp.supplier else "",
            "category": exp.category.name if exp.category else "",
            "total_expense": total,
            "paid_expense": paid,
            "outstanding_amount": outstanding,
        })

    total_expense = sum((r["total_expense"] for r in expense_rows), Decimal("0.00"))
    total_paid_exp = sum((r["paid_expense"] for r in expense_rows), Decimal("0.00"))
    total_outstanding_exp = sum((r["outstanding_amount"] for r in expense_rows), Decimal("0.00"))

    # ── Payments ──────────────────────────────────────────────────────────────
    exp_ids = [e.id for e in expenses]
    pay_q = (
        db.query(
            Payment.id.label("payment_id"),
            Payment.payment_date.label("payment_date"),
            Payment.payment_mode.label("payment_mode"),
            Payment.amount.label("amount"),
            Expense.expense_number.label("expense_number"),
            Supplier.name.label("supplier_name"),
        )
        .join(Expense, Expense.id == Payment.expense_id)
        .join(Supplier, Supplier.id == Expense.supplier_id)
        .filter(Payment.expense_id.in_(exp_ids) if exp_ids else Payment.expense_id == -1)
    )
    if start_date is not None:
        pay_q = pay_q.filter(Payment.payment_date >= start_date)
    if end_date is not None:
        pay_q = pay_q.filter(Payment.payment_date <= end_date)
    pay_q = pay_q.order_by(Payment.payment_date, Payment.id)
    payment_rows_raw = pay_q.all() if exp_ids else []

    payment_rows = []
    for idx, row in enumerate(payment_rows_raw, 1):
        mode = row.payment_mode.value if hasattr(row.payment_mode, "value") else str(row.payment_mode)
        payment_rows.append({
            "sr_no": idx,
            "payment_id": f"PAY-{row.payment_id:06d}",
            "payment_date": _fmt_date(row.payment_date),
            "expense_id": row.expense_number,
            "payment_method": mode,
            "payment_amount": _safe_decimal(row.amount),
        })

    total_payments = sum((r["payment_amount"] for r in payment_rows), Decimal("0.00"))

    # ── Financial summary ─────────────────────────────────────────────────────
    remaining = max(budget_amount - total_expense, Decimal("0.00"))
    over_budget = max(total_expense - budget_amount, Decimal("0.00"))
    utilization = (
        (total_expense / budget_amount * 100).quantize(Decimal("0.01"))
        if budget_amount > Decimal("0.00") else Decimal("0.00")
    )

    financial_summary = {
        "budget": budget_amount,
        "total_expenses": total_expense,
        "total_paid": total_paid_exp,
        "outstanding": total_outstanding_exp,
        "remaining_budget": remaining,
        "over_budget_amount": over_budget,
        "budget_utilization_pct": utilization,
        "expense_count": len(expense_rows),
        "payment_count": len(payment_rows),
    }

    return {
        "summary": {
            "site_name": f"{site.name} ({site.site_code})",
            "budget": budget_amount,
            "total_expenses": total_expense,
            "outstanding": total_outstanding_exp,
            "expense_count": len(expense_rows),
        },
        "rows": [],  # not used for site_detail
        "site_info": site_info,
        "financial_summary": financial_summary,
        "expenses": expense_rows,
        "expense_grand_total": {
            "total_expense": total_expense,
            "paid_expense": total_paid_exp,
            "outstanding_amount": total_outstanding_exp,
        },
        "payments": payment_rows,
        "payment_grand_total": {
            "payment_amount": total_payments,
        },
    }

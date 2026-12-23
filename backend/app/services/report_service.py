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

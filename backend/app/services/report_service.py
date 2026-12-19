# pyright: reportUnusedVariable=false
"""
Report service: aggregated report queries for the reports router.

Design rules:
- All arithmetic uses Decimal — never float.
- Payment status (NOT_PAID / PARTIALLY_PAID / PAID) is always derived from
  actual Payment rows; it is never stored on Expense.
- Operator scope: Expense.created_by == user.id.
- Reports 7 (payment_history) and 8 (outstanding_payments) are ADMIN-ONLY;
  callers must enforce this before calling these functions.
- All functions return list[dict] with plain Python types (Decimal for money).
- Filters are plain parameters (no dataclass) to avoid import complexity.
- func.sum / func.count use PostgreSQL-compatible SQLAlchemy expressions.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import (
    ApprovalStatus,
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


def _apply_common_filters(query, *, start_date, end_date, site_id, supplier_id, category_id, approval_status):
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


def _apply_payment_date_filters(query, *, payment_date_from, payment_date_to):
    """Apply admin-only payment date range filters to a Payment query."""
    if payment_date_from is not None:
        query = query.filter(Payment.payment_date >= payment_date_from)
    if payment_date_to is not None:
        query = query.filter(Payment.payment_date <= payment_date_to)
    return query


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
    Rows: [{site_id, site_name, site_budget, expense_count, total_amount,
            paid_total (admin), outstanding (admin)}]
    Financial columns only included for admins.
    """
    from app.models import Budget

    q = (
        db.query(
            Site.id.label("site_id"),
            Site.name.label("site_name"),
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

    q = q.group_by(Site.id, Site.name).order_by(Site.name)

    rows = q.all()

    result = []
    for row in rows:
        # Fetch site budget
        budget_record = db.query(Budget).filter(Budget.site_id == row.site_id).first()
        site_obj = db.get(Site, row.site_id)
        budget = _safe_decimal(
            budget_record.approved_amount if budget_record else (site_obj.budget if site_obj else Decimal("0.00"))
        )

        entry: dict = {
            "site_id": row.site_id,
            "site_name": row.site_name,
            "expense_count": row.expense_count,
            "total_amount": _safe_decimal(row.total_amount),
        }
        if is_admin:
            entry["site_budget"] = budget

            paid_raw = (
                db.query(func.coalesce(func.sum(Payment.amount), Decimal("0.00")))
                .join(Expense, Expense.id == Payment.expense_id)
                .filter(Expense.site_id == row.site_id)
            )
            if payment_date_from is not None:
                paid_raw = paid_raw.filter(Payment.payment_date >= payment_date_from)
            if payment_date_to is not None:
                paid_raw = paid_raw.filter(Payment.payment_date <= payment_date_to)
            paid_total = _safe_decimal(paid_raw.scalar())
            outstanding = max(_safe_decimal(row.total_amount) - paid_total, Decimal("0.00"))

            if payment_status is not None:
                if payment_status == "PAID" and outstanding > Decimal("0.00"):
                    continue
                if payment_status == "NOT_PAID" and paid_total > Decimal("0.00"):
                    continue
                if payment_status == "PARTIALLY_PAID" and not (
                    Decimal("0.00") < paid_total < _safe_decimal(row.total_amount)
                ):
                    continue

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
    Rows: [{supplier_id, supplier_name, expense_count, total_amount,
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
    result = []
    for row in rows:
        entry: dict = {
            "supplier_id": row.supplier_id,
            "supplier_name": row.supplier_name,
            "expense_count": row.expense_count,
        }
        if is_admin:
            total_amount = _safe_decimal(row.total_amount)
            entry["total_amount"] = total_amount

            # Sum all payments for this supplier's expenses
            paid_raw = (
                db.query(func.coalesce(func.sum(Payment.amount), Decimal("0.00")))
                .join(Expense, Expense.id == Payment.expense_id)
                .filter(Expense.supplier_id == row.supplier_id)
            )
            if payment_date_from is not None:
                paid_raw = paid_raw.filter(Payment.payment_date >= payment_date_from)
            if payment_date_to is not None:
                paid_raw = paid_raw.filter(Payment.payment_date <= payment_date_to)
            paid_amount = _safe_decimal(paid_raw.scalar())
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
    Rows: [{category_id, category_name, expense_count, total_amount}]
    total_amount stripped for operators.
    """
    _ = (payment_status, payment_date_from, payment_date_to)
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

    rows = q.all()
    result = []
    for row in rows:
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
    Rows: [{month: "YYYY-MM", expense_count, total_amount}]
    total_amount stripped for operators.
    """
    _ = (payment_status, payment_date_from, payment_date_to)
    year_col = func.extract("year", Expense.created_at).label("year")
    month_col = func.extract("month", Expense.created_at).label("month")

    q = (
        db.query(
            year_col,
            month_col,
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

    rows = q.all()
    result = []
    for row in rows:
        year = int(row.year)
        month = int(row.month)
        entry: dict = {
            "month": f"{year:04d}-{month:02d}",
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
    Rows: [{status, count, total_amount}]
    total_amount stripped for operators.
    """
    _ = (payment_status, payment_date_from, payment_date_to)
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

    rows = q.all()
    result = []
    for row in rows:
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
    _ = (payment_status, payment_date_from, payment_date_to)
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

    rows = q.all()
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
        for row in rows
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
    _ = payment_status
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

    q = _apply_payment_date_filters(q, payment_date_from=payment_date_from, payment_date_to=payment_date_to)
    q = q.order_by(Payment.payment_date.desc(), Expense.expense_number)

    rows = q.all()
    return [
        {
            "payment_id": row.payment_id,
            "expense_number": row.expense_number,
            "site_name": row.site_name,
            "supplier_name": row.supplier_name,
            "payment_date": row.payment_date.isoformat() if row.payment_date else None,
            "payment_mode": str(row.payment_mode.value) if hasattr(row.payment_mode, "value") else str(row.payment_mode),
            "amount": _safe_decimal(row.amount),
        }
        for row in rows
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
    Only returns APPROVED expenses that have an outstanding balance > 0.
    """
    _ = (approval_status, payment_status, payment_date_from, payment_date_to)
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

    # Common expense-level filters (approval_status override ignored — always APPROVED here)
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

    rows = q.all()
    result = []
    for row in rows:
        total_amount = _safe_decimal(row.total_amount)
        paid_total = _safe_decimal(row.paid_total)
        outstanding = max(total_amount - paid_total, Decimal("0.00"))

        # Only include expenses with an outstanding balance
        if outstanding <= Decimal("0.00"):
            continue

        # Apply payment_status filter if provided
        if payment_status is not None:
            if payment_status == "PAID":
                continue  # all rows here have outstanding > 0, so never PAID
            if payment_status == "NOT_PAID" and paid_total > Decimal("0.00"):
                continue
            if payment_status == "PARTIALLY_PAID" and not (
                Decimal("0.00") < paid_total < total_amount
            ):
                continue

        result.append(
            {
                "expense_id": row.expense_id,
                "expense_number": row.expense_number,
                "site_name": row.site_name,
                "supplier_name": row.supplier_name,
                "total_amount": total_amount,
                "paid_total": paid_total,
                "outstanding": outstanding,
            }
        )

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
    requested = [field.strip() for field in (fields or "").split(",") if field.strip()]
    selected = [field for field in requested if field in CUSTOM_REPORT_FIELDS]
    if not selected:
        selected = [
            "expense_number",
            "invoice_date",
            "site",
            "supplier",
            "category",
            "approval_status",
            "total_amount",
            "paid_amount",
            "outstanding",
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

    result = []
    for expense in q.order_by(Expense.created_at.desc()).all():
        paid = _safe_decimal(
            db.query(func.coalesce(func.sum(Payment.amount), Decimal("0.00")))
            .filter(Payment.expense_id == expense.id)
            .scalar()
        )
        outstanding = max(_safe_decimal(expense.total_amount) - paid, Decimal("0.00"))
        status = "PAID" if outstanding == 0 else ("NOT_PAID" if paid == 0 else "PARTIALLY_PAID")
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
            "approval_status": str(expense.approval_status.value) if hasattr(expense.approval_status, "value") else str(expense.approval_status),
            "subtotal": _safe_decimal(expense.subtotal),
            "additional_charges": _safe_decimal(expense.additional_charges),
            "total_amount": _safe_decimal(expense.total_amount),
            "paid_amount": paid,
            "outstanding": outstanding,
        }
        result.append({field: values[field] for field in selected})
    return result

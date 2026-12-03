"""
Reusable financial calculation helpers.

All arithmetic uses Decimal — never float.
Payment status is always derived from actual Payment rows; it is never
stored on the Expense to avoid conflicts with the source of truth.
"""

from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session


def get_total_paid(db: Session, expense_id: int) -> Decimal:
    """Sum of all Payment.amount rows for the given expense."""
    from app.models import Payment

    result = db.execute(
        select(func.coalesce(func.sum(Payment.amount), Decimal("0.00"))).where(
            Payment.expense_id == expense_id
        )
    ).scalar()
    return Decimal(str(result))


def get_outstanding(db: Session, expense_id: int, total_amount: Decimal) -> Decimal:
    """Outstanding balance = total_amount - total_paid. Never negative."""
    paid = get_total_paid(db, expense_id)
    outstanding = total_amount - paid
    return max(outstanding, Decimal("0.00"))


def derive_payment_status(total_paid: Decimal, total_amount: Decimal) -> str:
    """
    Derive payment status string from actual payment totals.

    NOT_PAID      → total_paid == 0
    PARTIALLY_PAID → 0 < total_paid < total_amount
    PAID          → total_paid >= total_amount (exact match expected)
    """
    if total_paid <= Decimal("0.00"):
        return "NOT_PAID"
    if total_paid < total_amount:
        return "PARTIALLY_PAID"
    return "PAID"

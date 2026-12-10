"""
Manual payment recording for approved expenses.

Concurrency protection:
- SELECT FOR UPDATE locks the expense row for the duration of the
  transaction so two simultaneous payment requests cannot both read
  the same outstanding balance and both succeed.

Rules:
- Only APPROVED expenses can receive payments.
- Amount must be > 0 and <= outstanding balance.
- Payment status is derived from Payment rows, never stored.
- Operators cannot access this router at all.
"""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies import AdminUser
from app.models import Expense, Payment, PaymentMode, ApprovalStatus
from app.schemas.expenses import PaymentCreate, PaymentOut
from app.services.financial import get_outstanding
from app.services import audit_service

router = APIRouter(prefix="/api/v1/expenses", tags=["Payments"])


@router.post("/{expense_id}/payments", response_model=PaymentOut, status_code=status.HTTP_201_CREATED)
def record_payment(
    expense_id: int,
    payload: PaymentCreate,
    admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    """
    Record a partial or full payment against an APPROVED expense.

    Uses SELECT FOR UPDATE to lock the expense row, preventing concurrent
    requests from both reading the same outstanding balance and both
    succeeding (which would cause overpayment).
    """
    # Lock the expense row for the duration of this transaction
    expense = db.execute(
        select(Expense).where(Expense.id == expense_id).with_for_update()
    ).scalar_one_or_none()

    if expense is None:
        raise HTTPException(status_code=404, detail="Expense not found")

    if expense.approval_status != ApprovalStatus.APPROVED:
        raise HTTPException(
            status_code=400,
            detail="Payments can only be recorded against APPROVED expenses",
        )

    # Calculate outstanding while holding the lock
    outstanding = get_outstanding(db, expense_id, expense.total_amount)

    if payload.amount > outstanding:
        raise HTTPException(
            status_code=400,
            detail=f"Payment amount {payload.amount} exceeds outstanding balance {outstanding}",
        )

    payment_date = payload.payment_date or date.today()

    payment = Payment(
        expense_id=expense_id,
        recorded_by=admin.id,
        amount=payload.amount,
        payment_date=payment_date,
        payment_mode=PaymentMode(payload.payment_method),
        reference_number=payload.reference_number,
        remarks=payload.notes,
    )
    db.add(payment)
    db.flush()  # get payment.id before audit
    audit_service.log(
        db,
        actor_user_id=admin.id,
        action=audit_service.PAYMENT_RECORDED,
        entity_type="payment",
        entity_id=payment.id,
        description=f"Payment recorded against expense {expense.expense_number}",
        metadata={"expense_id": expense_id, "payment_id": payment.id},
    )
    db.commit()
    db.refresh(payment)
    return payment


@router.get("/{expense_id}/payments", response_model=list[PaymentOut])
def list_payments(
    expense_id: int,
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    """
    Return all payment records for an expense.
    Admin only — operators must never receive payment history.
    """
    _ = _admin
    expense = db.get(Expense, expense_id)
    if expense is None:
        raise HTTPException(status_code=404, detail="Expense not found")

    return (
        db.query(Payment)
        .filter(Payment.expense_id == expense_id)
        .order_by(Payment.payment_date, Payment.id)
        .all()
    )


@router.get("/{expense_id}/payments/{payment_id}/proofs", response_model=list[dict])
def get_payment_proofs(
    expense_id: int,
    payment_id: int,
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    """
    Return all proof attachments for a payment.
    Admin only — operators receive 403.
    """
    _ = _admin
    expense = db.get(Expense, expense_id)
    if expense is None:
        raise HTTPException(status_code=404, detail="Expense not found")

    payment = db.get(Payment, payment_id)
    if payment is None or payment.expense_id != expense_id:
        raise HTTPException(status_code=404, detail="Payment not found")

    # Get all attachments linked to this payment (proofs)
    from app.models import Attachment
    attachments = (
        db.query(Attachment)
        .filter(
            Attachment.expense_id == expense_id,
            Attachment.payment_id == payment_id
        )
        .order_by(Attachment.id)
        .all()
    )

    return [
        {
            "id": att.id,
            "expense_id": att.expense_id,
            "original_filename": att.original_filename,
            "mime_type": att.mime_type,
            "file_size_bytes": att.file_size_bytes,
            "uploaded_at": att.uploaded_at.isoformat() if att.uploaded_at else None,
        }
        for att in attachments
    ]

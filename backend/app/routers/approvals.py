"""
Expense submission and admin approval workflow.

Workflow:
  DRAFT / RETURNED  →  submit  →  SUBMITTED
  SUBMITTED         →  approve →  APPROVED   (optional initial payment)
  SUBMITTED         →  return  →  RETURNED   (reason required)
  SUBMITTED         →  reject  →  REJECTED   (reason required)

All approval decisions and approval-event insertions happen in a single
database transaction.  Optional initial payment is also created in the
same transaction.
"""

from datetime import date, datetime, time, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies import AdminUser
from app.models import (
    Expense,
    ExpenseApprovalEvent,
    Payment,
    ApprovalStatus,
    ApprovalDecision,
    PaymentMode,
)
from app.schemas.expenses import (
    AdminExpenseOut,
    ApprovalEventOut,
    ApproveRequest,
    RejectRequest,
    ReturnRequest,
)
from app.schemas.pagination import PaginatedResponse
from app.services.financial import derive_payment_status, get_outstanding, get_total_paid
from app.services import audit_service
from app.services.pagination import (
    PageParams,
    SortSpec,
    get_page_params,
    paginate,
)

router = APIRouter(prefix="/api/v1/expenses", tags=["Approvals"])

_PENDING_SORT_ALLOWLIST: dict = {
    "submitted_at": Expense.submitted_at,
    "id": Expense.id,
}


def _get_sort_spec(
    sort: str | None = Query(None, description="Sort field alias"),
    order: str = Query("asc", pattern="^(asc|desc)$", description="Sort direction"),
) -> SortSpec:
    return SortSpec(sort=sort, order=order)


def _get_expense_or_404(db: Session, expense_id: int) -> Expense:
    expense = db.get(Expense, expense_id)
    if expense is None:
        raise HTTPException(status_code=404, detail="Expense not found")
    return expense


def _serialize_for_admin(expense: Expense, db: Session) -> AdminExpenseOut:
    total_paid = get_total_paid(db, expense.id)
    outstanding = get_outstanding(db, expense.id, expense.total_amount)
    payment_status = derive_payment_status(total_paid, expense.total_amount)
    data = AdminExpenseOut.model_validate(expense)
    data.total_paid = total_paid
    data.outstanding = outstanding
    data.payment_status = payment_status
    return data


# ── A. Expense submission ─────────────────────────────────────────────────────

@router.post("/{expense_id}/submit", response_model=AdminExpenseOut)
def submit_expense(
    expense_id: int,
    admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    """Submit a draft expense for administrator approval."""
    expense = _get_expense_or_404(db, expense_id)

    # Only DRAFT or RETURNED can be submitted
    previous_status = expense.approval_status
    if previous_status not in (ApprovalStatus.DRAFT, ApprovalStatus.RETURNED):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot submit an expense with status {expense.approval_status.value}",
        )

    # Must have at least one line item
    if not expense.items:
        raise HTTPException(status_code=400, detail="Expense must have at least one line item")

    expense.approval_status = ApprovalStatus.SUBMITTED
    expense.submitted_at = datetime.now(timezone.utc)
    audit_service.log(
        db,
        actor_user_id=admin.id,
        action=audit_service.EXPENSE_SUBMITTED,
        entity_type="expense",
        entity_id=expense.id,
        description=f"Expense {expense.expense_number} submitted",
        metadata={"expense_id": expense.id, "expense_number": expense.expense_number},
    )
    db.commit()
    db.refresh(expense)
    return _serialize_for_admin(expense, db)


# ── B. Admin pending approval queue ──────────────────────────────────────────

@router.get("/pending", response_model=PaginatedResponse[AdminExpenseOut])
def list_pending_expenses(
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
    page_params: Annotated[PageParams, Depends(get_page_params)],
    sort: Annotated[SortSpec, Depends(_get_sort_spec)],
    site_id: int | None = Query(None, description="Filter by site_id"),
    supplier_id: int | None = Query(None, description="Filter by supplier_id"),
    submitted_at_from: date | None = Query(None, description="submitted_at >= date (UTC)"),
    submitted_at_to: date | None = Query(None, description="submitted_at <= date (UTC)"),
    approval_status: str | None = Query(
        None, description="Filter by approval_status (defaults to SUBMITTED if omitted)"
    ),
):
    """
    Admin-only paginated approval queue.
    By default shows SUBMITTED expenses; use approval_status to view other statuses.
    Filters: site_id, supplier_id, submitted_at date range, approval_status.
    Sort allowlist: submitted_at, id.
    """
    _ = _admin

    # Default to SUBMITTED; allow override for other statuses
    if approval_status is not None:
        try:
            status_filter = ApprovalStatus(approval_status.upper())
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid approval_status '{approval_status}'",
            )
    else:
        status_filter = ApprovalStatus.SUBMITTED

    stmt = select(Expense).where(Expense.approval_status == status_filter)

    conditions = []
    if site_id is not None:
        conditions.append(Expense.site_id == site_id)
    if supplier_id is not None:
        conditions.append(Expense.supplier_id == supplier_id)
    if submitted_at_from is not None:
        conditions.append(
            Expense.submitted_at
            >= datetime.combine(submitted_at_from, time.min, tzinfo=timezone.utc)
        )
    if submitted_at_to is not None:
        conditions.append(
            Expense.submitted_at
            <= datetime.combine(submitted_at_to, time.max, tzinfo=timezone.utc)
        )
    if conditions:
        stmt = stmt.where(and_(*conditions))

    result = paginate(
        stmt,
        page=page_params.page,
        page_size=page_params.page_size,
        sort=sort,
        allowlist=_PENDING_SORT_ALLOWLIST,
        session=db,
    )
    items = [_serialize_for_admin(e, db) for e in result["items"]]
    return PaginatedResponse[AdminExpenseOut](
        items=items,
        total=result["total"],
        page=result["page"],
        page_size=result["page_size"],
        total_pages=result["total_pages"],
    )


# ── C. Approval decisions ─────────────────────────────────────────────────────

@router.post("/{expense_id}/approve", response_model=AdminExpenseOut)
def approve_expense(
    expense_id: int,
    payload: ApproveRequest,
    admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    """
    Approve a SUBMITTED expense.
    Optionally record an initial payment in the same transaction.
    """
    expense = _get_expense_or_404(db, expense_id)

    if expense.approval_status != ApprovalStatus.SUBMITTED:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot approve an expense with status {expense.approval_status.value}",
        )

    payment_record: Payment | None = None

    # Optional initial payment
    if payload.initial_payment is not None:
        ip = payload.initial_payment
        if ip.amount > expense.total_amount:
            raise HTTPException(
                status_code=400,
                detail="Initial payment cannot exceed the expense total",
            )
        payment_date = ip.payment_date or date.today()
        payment_record = Payment(
            expense_id=expense.id,
            recorded_by=admin.id,
            amount=ip.amount,
            payment_date=payment_date,
            payment_mode=PaymentMode(ip.payment_method),
            reference_number=ip.reference_number,
            remarks=ip.notes,
        )
        db.add(payment_record)
        db.flush()  # get payment_record.id

    # Approval event — records payment_mode/amount if initial payment was made
    event = ExpenseApprovalEvent(
        expense_id=expense.id,
        admin_id=admin.id,
        decision=ApprovalDecision.APPROVED,
        reason=None,
        payment_mode=PaymentMode(payload.initial_payment.payment_method) if payload.initial_payment else None,
        payment_amount=payload.initial_payment.amount if payload.initial_payment else None,
    )
    db.add(event)

    expense.approval_status = ApprovalStatus.APPROVED
    audit_service.log(
        db,
        actor_user_id=admin.id,
        action=audit_service.EXPENSE_APPROVED,
        entity_type="expense",
        entity_id=expense.id,
        description=f"Expense {expense.expense_number} approved",
        metadata={"expense_id": expense.id, "expense_number": expense.expense_number},
    )
    db.commit()
    db.refresh(expense)
    return _serialize_for_admin(expense, db)


@router.post("/{expense_id}/return", response_model=AdminExpenseOut)
def return_expense(
    expense_id: int,
    payload: ReturnRequest,
    admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    """Return a SUBMITTED expense to the operator for correction."""
    expense = _get_expense_or_404(db, expense_id)

    if expense.approval_status != ApprovalStatus.SUBMITTED:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot return an expense with status {expense.approval_status.value}",
        )

    db.add(ExpenseApprovalEvent(
        expense_id=expense.id,
        admin_id=admin.id,
        decision=ApprovalDecision.RETURNED,
        reason=payload.reason,
    ))
    expense.approval_status = ApprovalStatus.RETURNED
    audit_service.log(
        db,
        actor_user_id=admin.id,
        action=audit_service.EXPENSE_RETURNED,
        entity_type="expense",
        entity_id=expense.id,
        description=f"Expense {expense.expense_number} returned for correction",
        metadata={"expense_id": expense.id, "expense_number": expense.expense_number},
    )
    db.commit()
    db.refresh(expense)
    return _serialize_for_admin(expense, db)


@router.post("/{expense_id}/reject", response_model=AdminExpenseOut)
def reject_expense(
    expense_id: int,
    payload: RejectRequest,
    admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    """Permanently reject a SUBMITTED expense."""
    expense = _get_expense_or_404(db, expense_id)

    if expense.approval_status != ApprovalStatus.SUBMITTED:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot reject an expense with status {expense.approval_status.value}",
        )

    db.add(ExpenseApprovalEvent(
        expense_id=expense.id,
        admin_id=admin.id,
        decision=ApprovalDecision.REJECTED,
        reason=payload.reason,
    ))
    expense.approval_status = ApprovalStatus.REJECTED
    audit_service.log(
        db,
        actor_user_id=admin.id,
        action=audit_service.EXPENSE_REJECTED,
        entity_type="expense",
        entity_id=expense.id,
        description=f"Expense {expense.expense_number} rejected",
        metadata={"expense_id": expense.id, "expense_number": expense.expense_number},
    )
    db.commit()
    db.refresh(expense)
    return _serialize_for_admin(expense, db)


# ── D. Approval history ───────────────────────────────────────────────────────

@router.get("/{expense_id}/approval-history", response_model=list[ApprovalEventOut])
def get_approval_history(
    expense_id: int,
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    """Return the full approval event log for an expense. Admin only."""
    _ = _admin
    expense = _get_expense_or_404(db, expense_id)
    return expense.approval_events



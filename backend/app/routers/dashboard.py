"""
Role-specific dashboard summaries.

Admin dashboard: financial overview across all sites.
Operator dashboard: personal activity summary — NO financial data.
"""

from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies import AdminUser, OperatorUser
from app.models import (
    Expense,
    Payment,
    Site,
    SiteAssignment,
    ApprovalStatus,
)
from app.schemas.expenses import AdminDashboardOut, OperatorDashboardOut

router = APIRouter(prefix="/api/v1/dashboard", tags=["Dashboard"])


@router.get("/admin", response_model=AdminDashboardOut)
def admin_dashboard(
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    _ = _admin
    total_sites = db.query(func.count(Site.id)).scalar() or 0
    active_sites = db.query(func.count(Site.id)).filter(Site.is_active.is_(True)).scalar() or 0
    total_expenses = db.query(func.count(Expense.id)).scalar() or 0
    pending_approval = (
        db.query(func.count(Expense.id))
        .filter(Expense.approval_status == ApprovalStatus.SUBMITTED)
        .scalar() or 0
    )

    approved_total_raw = (
        db.query(func.coalesce(func.sum(Expense.total_amount), Decimal("0.00")))
        .filter(Expense.approval_status == ApprovalStatus.APPROVED)
        .scalar()
    )
    approved_total = Decimal(str(approved_total_raw))

    total_paid_raw = (
        db.query(func.coalesce(func.sum(Payment.amount), Decimal("0.00"))).scalar()
    )
    total_paid = Decimal(str(total_paid_raw))

    total_outstanding = max(approved_total - total_paid, Decimal("0.00"))

    return AdminDashboardOut(
        total_sites=total_sites,
        active_sites=active_sites,
        total_expenses=total_expenses,
        pending_approval=pending_approval,
        approved_total=approved_total,
        total_paid=total_paid,
        total_outstanding=total_outstanding,
    )


@router.get("/operator", response_model=OperatorDashboardOut)
def operator_dashboard(
    operator: OperatorUser,
    db: Annotated[Session, Depends(get_db)],
):
    """
    Personal activity summary for the authenticated operator.
    No financial data, payment amounts or payment history is included.
    """
    assigned_sites = (
        db.query(func.count(SiteAssignment.id))
        .filter(
            SiteAssignment.operator_id == operator.id,
            SiteAssignment.is_active.is_(True),
        )
        .scalar() or 0
    )

    def _count_status(status: ApprovalStatus) -> int:
        return (
            db.query(func.count(Expense.id))
            .filter(
                Expense.created_by == operator.id,
                Expense.approval_status == status,
            )
            .scalar() or 0
        )

    return OperatorDashboardOut(
        assigned_sites=assigned_sites,
        draft_expenses=_count_status(ApprovalStatus.DRAFT),
        submitted_expenses=_count_status(ApprovalStatus.SUBMITTED),
        returned_expenses=_count_status(ApprovalStatus.RETURNED),
        approved_expenses=_count_status(ApprovalStatus.APPROVED),
    )

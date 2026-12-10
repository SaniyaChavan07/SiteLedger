"""
Reports router.

Endpoint:
  GET /api/v1/reports/{report_type}

All filter parameters are optional Query params.
Returns a ReportResponse envelope:
  {
    report_type: str,
    generated_at: datetime (UTC),
    filters_applied: dict,
    row_count: int,
    data: list[dict]
  }

Authorization:
- Any authenticated user may call report types 1–6.
- Operators are scoped to their own records (Expense.created_by == user.id).
- payment_history and outstanding_payments are ADMIN-ONLY → 403 for operators.
- Admin-only filter params (payment_status, payment_date_from, payment_date_to)
  are silently ignored when sent by operators (they cannot reach the reports
  that use them, and other reports do not use them).

HTTP status codes:
- 200  valid report with data (or empty list when no rows match)
- 400  unknown report_type value
- 403  operator attempting an admin-only report type
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies import CurrentUser
from app.models import UserRole
from app.services import report_service

router = APIRouter(prefix="/api/v1/reports", tags=["Reports"])

# All valid report type identifiers
_VALID_REPORT_TYPES: frozenset[str] = frozenset(
    {
        "site_expenses",
        "supplier_expenses",
        "category_expenses",
        "monthly_expenses",
        "approval_status",
        "site_operator_activity",
        "payment_history",
        "outstanding_payments",
    }
)

# Admin-only report types — operators receive 403
_ADMIN_ONLY_TYPES: frozenset[str] = frozenset({"payment_history", "outstanding_payments"})


def _build_filters_applied(
    *,
    start_date: date | None,
    end_date: date | None,
    site_id: int | None,
    supplier_id: int | None,
    category_id: int | None,
    approval_status: str | None,
    payment_status: str | None,
    payment_date_from: date | None,
    payment_date_to: date | None,
    is_admin: bool,
) -> dict[str, Any]:
    """Build the filters_applied dict for the response envelope."""
    filters: dict[str, Any] = {}
    if start_date is not None:
        filters["start_date"] = start_date.isoformat()
    if end_date is not None:
        filters["end_date"] = end_date.isoformat()
    if site_id is not None:
        filters["site_id"] = site_id
    if supplier_id is not None:
        filters["supplier_id"] = supplier_id
    if category_id is not None:
        filters["category_id"] = category_id
    if approval_status is not None:
        filters["approval_status"] = approval_status
    if is_admin:
        if payment_status is not None:
            filters["payment_status"] = payment_status
        if payment_date_from is not None:
            filters["payment_date_from"] = payment_date_from.isoformat()
        if payment_date_to is not None:
            filters["payment_date_to"] = payment_date_to.isoformat()
    return filters


@router.get("/{report_type}")
def get_report(
    report_type: str,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    # ── Common filters ────────────────────────────────────────────────────────
    start_date: Annotated[date | None, Query(description="Filter expenses created on or after this date")] = None,
    end_date: Annotated[date | None, Query(description="Filter expenses created on or before this date")] = None,
    site_id: Annotated[int | None, Query(description="Filter by site ID")] = None,
    supplier_id: Annotated[int | None, Query(description="Filter by supplier ID")] = None,
    category_id: Annotated[int | None, Query(description="Filter by expense category ID")] = None,
    approval_status: Annotated[
        str | None,
        Query(description="Filter by approval status (DRAFT, SUBMITTED, RETURNED, APPROVED, REJECTED)"),
    ] = None,
    # ── Admin-only filters ────────────────────────────────────────────────────
    payment_status: Annotated[
        str | None,
        Query(description="Admin only. Filter by payment status (NOT_PAID, PARTIALLY_PAID, PAID)"),
    ] = None,
    payment_date_from: Annotated[
        date | None,
        Query(description="Admin only. Filter payments on or after this date"),
    ] = None,
    payment_date_to: Annotated[
        date | None,
        Query(description="Admin only. Filter payments on or before this date"),
    ] = None,
) -> dict:
    # ── Validate report_type ──────────────────────────────────────────────────
    if report_type not in _VALID_REPORT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Unknown report type '{report_type}'. "
                f"Valid types: {sorted(_VALID_REPORT_TYPES)}"
            ),
        )

    is_admin = current_user.role == UserRole.ADMIN

    # ── Enforce admin-only access ─────────────────────────────────────────────
    if report_type in _ADMIN_ONLY_TYPES and not is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Report type '{report_type}' is restricted to administrators.",
        )

    # Shared kwargs for all report functions
    common_kwargs: dict[str, Any] = dict(
        start_date=start_date,
        end_date=end_date,
        site_id=site_id,
        supplier_id=supplier_id,
        category_id=category_id,
        approval_status=approval_status,
        payment_status=payment_status if is_admin else None,
        payment_date_from=payment_date_from if is_admin else None,
        payment_date_to=payment_date_to if is_admin else None,
    )

    # ── Dispatch ──────────────────────────────────────────────────────────────
    if report_type == "site_expenses":
        data = report_service.site_expenses_report(
            db,
            is_admin=is_admin,
            current_user_id=current_user.id,
            **common_kwargs,
        )

    elif report_type == "supplier_expenses":
        data = report_service.supplier_expenses_report(
            db,
            is_admin=is_admin,
            current_user_id=current_user.id,
            **common_kwargs,
        )

    elif report_type == "category_expenses":
        data = report_service.category_expenses_report(
            db,
            is_admin=is_admin,
            current_user_id=current_user.id,
            **common_kwargs,
        )

    elif report_type == "monthly_expenses":
        data = report_service.monthly_expenses_report(
            db,
            is_admin=is_admin,
            current_user_id=current_user.id,
            **common_kwargs,
        )

    elif report_type == "approval_status":
        data = report_service.approval_status_report(
            db,
            is_admin=is_admin,
            current_user_id=current_user.id,
            **common_kwargs,
        )

    elif report_type == "site_operator_activity":
        data = report_service.site_operator_activity_report(
            db,
            is_admin=is_admin,
            current_user_id=current_user.id,
            **common_kwargs,
        )

    elif report_type == "payment_history":
        # Admin only — already enforced above
        data = report_service.payment_history_report(db, **common_kwargs)

    else:  # outstanding_payments — admin only, already enforced above
        data = report_service.outstanding_payments_report(db, **common_kwargs)

    # ── Build response envelope ────────────────────────────────────────────────
    filters_applied = _build_filters_applied(
        start_date=start_date,
        end_date=end_date,
        site_id=site_id,
        supplier_id=supplier_id,
        category_id=category_id,
        approval_status=approval_status,
        payment_status=payment_status,
        payment_date_from=payment_date_from,
        payment_date_to=payment_date_to,
        is_admin=is_admin,
    )

    return {
        "report_type": report_type,
        "generated_at": datetime.now(tz=timezone.utc).isoformat(),
        "filters_applied": filters_applied,
        "row_count": len(data),
        "data": data,
    }

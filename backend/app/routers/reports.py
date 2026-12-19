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

import io
import re
from datetime import date, datetime, timezone
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies import CurrentUser
from app.models import UserRole
from app.services import export_service, report_service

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
        "custom",
    }
)

# Admin-only report types — operators receive 403
_ADMIN_ONLY_TYPES: frozenset[str] = frozenset({"payment_history", "outstanding_payments", "custom"})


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


def _report_data(
    *,
    report_type: str,
    current_user: Any,
    db: Session,
    start_date: date | None,
    end_date: date | None,
    site_id: int | None,
    supplier_id: int | None,
    category_id: int | None,
    approval_status: str | None,
    payment_status: str | None,
    payment_date_from: date | None,
    payment_date_to: date | None,
    fields: str | None = None,
) -> tuple[list[dict], bool]:
    if report_type not in _VALID_REPORT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown report type '{report_type}'. Valid types: {sorted(_VALID_REPORT_TYPES)}",
        )

    is_admin = current_user.role == UserRole.ADMIN
    if report_type in _ADMIN_ONLY_TYPES and not is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Report type '{report_type}' is restricted to administrators.",
        )

    common_kwargs: dict[str, Any] = {
        "start_date": start_date,
        "end_date": end_date,
        "site_id": site_id,
        "supplier_id": supplier_id,
        "category_id": category_id,
        "approval_status": approval_status,
        "payment_status": payment_status if is_admin else None,
        "payment_date_from": payment_date_from if is_admin else None,
        "payment_date_to": payment_date_to if is_admin else None,
    }
    scoped_reports = {
        "site_expenses": report_service.site_expenses_report,
        "supplier_expenses": report_service.supplier_expenses_report,
        "category_expenses": report_service.category_expenses_report,
        "monthly_expenses": report_service.monthly_expenses_report,
        "approval_status": report_service.approval_status_report,
        "site_operator_activity": report_service.site_operator_activity_report,
    }
    if report_type in scoped_reports:
        data = scoped_reports[report_type](
            db,
            is_admin=is_admin,
            current_user_id=current_user.id,
            **common_kwargs,
        )
    elif report_type == "custom":
        data = report_service.custom_report(
            db,
            fields=fields,
            start_date=start_date,
            end_date=end_date,
            site_id=site_id,
            supplier_id=supplier_id,
            category_id=category_id,
            approval_status=approval_status,
            payment_status=payment_status,
            payment_date_from=payment_date_from,
            payment_date_to=payment_date_to,
        )
    elif report_type == "payment_history":
        data = report_service.payment_history_report(db, **common_kwargs)
    else:
        data = report_service.outstanding_payments_report(db, **common_kwargs)
    return data, is_admin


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
    fields: Annotated[str | None, Query(description="Custom report columns, comma separated")] = None,
) -> dict:
    data, is_admin = _report_data(
        report_type=report_type,
        current_user=current_user,
        db=db,
        start_date=start_date,
        end_date=end_date,
        site_id=site_id,
        supplier_id=supplier_id,
        category_id=category_id,
        approval_status=approval_status,
        payment_status=payment_status,
        payment_date_from=payment_date_from,
        payment_date_to=payment_date_to,
        fields=fields,
    )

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


@router.get("/{report_type}/export")
def export_report(
    report_type: str,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    format: Annotated[str, Query(pattern="^(csv|xlsx|pdf)$")] = "csv",
    start_date: date | None = None,
    end_date: date | None = None,
    site_id: int | None = None,
    supplier_id: int | None = None,
    category_id: int | None = None,
    approval_status: str | None = None,
    payment_status: str | None = None,
    payment_date_from: date | None = None,
    payment_date_to: date | None = None,
    fields: str | None = None,
) -> StreamingResponse:
    data, is_admin = _report_data(
        report_type=report_type,
        current_user=current_user,
        db=db,
        start_date=start_date,
        end_date=end_date,
        site_id=site_id,
        supplier_id=supplier_id,
        category_id=category_id,
        approval_status=approval_status,
        payment_status=payment_status,
        payment_date_from=payment_date_from,
        payment_date_to=payment_date_to,
        fields=fields,
    )
    filters = _build_filters_applied(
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
    title = report_type.replace("_", " ").title()
    content = export_service.render_export(format, data, title, filters)
    safe_name = re.sub(r"[^a-z0-9-]+", "-", report_type.lower()).strip("-")
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    media_types = {
        "csv": "text/csv; charset=utf-8",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "pdf": "application/pdf",
    }
    return StreamingResponse(
        io.BytesIO(content),
        media_type=media_types[format],
        headers={"Content-Disposition": f'attachment; filename="{safe_name}-{timestamp}.{format}"'},
    )

"""
Reports router  –  /api/v1/reports/…

v2 enhanced routes (Admin-only, declared FIRST so FastAPI matches them
before the legacy /{report_type} wildcard):
  GET  /api/v1/reports/v2/{report_type}
  GET  /api/v1/reports/v2/{report_type}/export

Legacy routes (any authenticated user, operators scoped to own records):
  GET  /api/v1/reports/{report_type}
  GET  /api/v1/reports/{report_type}/export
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

# ── v2 report dispatch maps ───────────────────────────────────────────────────

_V2_REPORT_FUNCS: dict[str, Any] = {
    "expense_wise":      report_service.expense_wise_report,
    "site_wise":         report_service.site_wise_report,
    "site_detail":       report_service.site_detail_report,
    "supplier_wise":     report_service.supplier_wise_report,
    "general_financial": report_service.general_financial_report,
    "payment_history_v2": report_service.payment_history_v2_report,
}

_V2_REPORT_TITLES: dict[str, str] = {
    "expense_wise":      "EXPENSE-WISE REPORT",
    "site_wise":         "SITE-WISE REPORT",
    "site_detail":       "SITE DETAIL REPORT",
    "supplier_wise":     "SUPPLIER-WISE REPORT",
    "general_financial": "GENERAL FINANCIAL REPORT",
    "payment_history_v2": "PAYMENT HISTORY REPORT",
}

# site_wise and site_detail do not accept supplier_id / category_id
_V2_NO_SUPPLIER_CAT = {"site_wise", "site_detail"}


def _v2_kwargs(
    report_type: str,
    start_date: date | None,
    end_date: date | None,
    site_id: int | None,
    supplier_id: int | None,
    category_id: int | None,
) -> dict[str, Any]:
    if report_type == "site_detail":
        # site_detail requires site_id and only accepts date range
        kw: dict[str, Any] = {"start_date": start_date, "end_date": end_date}
        if site_id is not None:
            kw["site_id"] = site_id
        return kw
    kw = {"start_date": start_date, "end_date": end_date, "site_id": site_id}
    if report_type not in _V2_NO_SUPPLIER_CAT:
        kw["supplier_id"] = supplier_id
        kw["category_id"] = category_id
    return kw


# ── v2 GET endpoints (MUST be before /{report_type} wildcard) ─────────────────

@router.get("/v2/expense_wise")
def get_expense_wise_report(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    start_date: date | None = None,
    end_date: date | None = None,
    site_id: int | None = None,
    supplier_id: int | None = None,
    category_id: int | None = None,
) -> dict:
    return {
        **report_service.expense_wise_report(
            db, start_date=start_date, end_date=end_date,
            site_id=site_id, supplier_id=supplier_id, category_id=category_id,
        ),
        "generated_at": datetime.now(tz=timezone.utc).isoformat(),
        "prepared_by": current_user.full_name,
    }


@router.get("/v2/site_detail")
def get_site_detail_report(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    site_id: int,
    start_date: date | None = None,
    end_date: date | None = None,
) -> dict:
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin only")
    return {
        **report_service.site_detail_report(
            db, site_id=site_id, start_date=start_date, end_date=end_date,
        ),
        "generated_at": datetime.now(tz=timezone.utc).isoformat(),
        "prepared_by": current_user.full_name,
    }


@router.get("/v2/site_wise")
def get_site_wise_report(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    start_date: date | None = None,
    end_date: date | None = None,
    site_id: int | None = None,
) -> dict:
    return {
        **report_service.site_wise_report(
            db, start_date=start_date, end_date=end_date, site_id=site_id,
        ),
        "generated_at": datetime.now(tz=timezone.utc).isoformat(),
        "prepared_by": current_user.full_name,
    }


@router.get("/v2/supplier_wise")
def get_supplier_wise_report(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    start_date: date | None = None,
    end_date: date | None = None,
    site_id: int | None = None,
    supplier_id: int | None = None,
    category_id: int | None = None,
) -> dict:
    return {
        **report_service.supplier_wise_report(
            db, start_date=start_date, end_date=end_date,
            site_id=site_id, supplier_id=supplier_id, category_id=category_id,
        ),
        "generated_at": datetime.now(tz=timezone.utc).isoformat(),
        "prepared_by": current_user.full_name,
    }


@router.get("/v2/general_financial")
def get_general_financial_report(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    start_date: date | None = None,
    end_date: date | None = None,
    site_id: int | None = None,
    supplier_id: int | None = None,
    category_id: int | None = None,
) -> dict:
    return {
        **report_service.general_financial_report(
            db, start_date=start_date, end_date=end_date,
            site_id=site_id, supplier_id=supplier_id, category_id=category_id,
        ),
        "generated_at": datetime.now(tz=timezone.utc).isoformat(),
        "prepared_by": current_user.full_name,
    }


@router.get("/v2/payment_history_v2")
def get_payment_history_v2_report(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    start_date: date | None = None,
    end_date: date | None = None,
    site_id: int | None = None,
    supplier_id: int | None = None,
    category_id: int | None = None,
) -> dict:
    return {
        **report_service.payment_history_v2_report(
            db, start_date=start_date, end_date=end_date,
            site_id=site_id, supplier_id=supplier_id, category_id=category_id,
        ),
        "generated_at": datetime.now(tz=timezone.utc).isoformat(),
        "prepared_by": current_user.full_name,
    }


# ── v2 export endpoint ────────────────────────────────────────────────────────

@router.get("/v2/{report_type}/export")
def export_v2_report(
    report_type: str,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    format: Annotated[str, Query(pattern="^(xlsx|pdf)$")] = "pdf",
    start_date: date | None = None,
    end_date: date | None = None,
    site_id: int | None = None,
    supplier_id: int | None = None,
    category_id: int | None = None,
) -> StreamingResponse:
    if report_type not in _V2_REPORT_FUNCS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown v2 report type '{report_type}'. Valid: {sorted(_V2_REPORT_FUNCS)}",
        )
    kw = _v2_kwargs(report_type, start_date, end_date, site_id, supplier_id, category_id)
    report_data = _V2_REPORT_FUNCS[report_type](db, **kw)
    filters: dict[str, Any] = {k: v for k, v in {
        "start_date": start_date.isoformat() if start_date else None,
        "end_date":   end_date.isoformat()   if end_date   else None,
        "site_id":    site_id,
        "supplier_id": supplier_id,
        "category_id": category_id,
    }.items() if v is not None}

    content = export_service.render_v2_export(
        format=format,
        report_type=report_type,
        report_data=report_data,
        title=_V2_REPORT_TITLES[report_type],
        filters=filters,
        prepared_by=current_user.full_name,
    )
    safe_name = re.sub(r"[^a-z0-9-]+", "-", report_type.lower()).strip("-")
    ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    media = {
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "pdf":  "application/pdf",
    }
    return StreamingResponse(
        io.BytesIO(content),
        media_type=media[format],
        headers={"Content-Disposition": f'attachment; filename="{safe_name}-{ts}.{format}"'},
    )


# ── Legacy report helpers ─────────────────────────────────────────────────────

_VALID_REPORT_TYPES: frozenset[str] = frozenset({
    "site_expenses", "supplier_expenses", "category_expenses",
    "monthly_expenses", "approval_status", "site_operator_activity",
    "payment_history", "outstanding_payments", "custom",
})
_ADMIN_ONLY_TYPES: frozenset[str] = frozenset({"payment_history", "outstanding_payments", "custom"})


def _build_filters_applied(
    *, start_date, end_date, site_id, supplier_id, category_id,
    approval_status, payment_status, payment_date_from, payment_date_to, is_admin,
) -> dict[str, Any]:
    f: dict[str, Any] = {}
    if start_date:       f["start_date"]        = start_date.isoformat()
    if end_date:         f["end_date"]           = end_date.isoformat()
    if site_id:          f["site_id"]            = site_id
    if supplier_id:      f["supplier_id"]        = supplier_id
    if category_id:      f["category_id"]        = category_id
    if approval_status:  f["approval_status"]    = approval_status
    if is_admin:
        if payment_status:      f["payment_status"]      = payment_status
        if payment_date_from:   f["payment_date_from"]   = payment_date_from.isoformat()
        if payment_date_to:     f["payment_date_to"]     = payment_date_to.isoformat()
    return f


def _report_data(
    *, report_type, current_user, db, start_date, end_date,
    site_id, supplier_id, category_id, approval_status,
    payment_status, payment_date_from, payment_date_to, fields=None,
) -> tuple[list[dict], bool]:
    if report_type not in _VALID_REPORT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown report type '{report_type}'. Valid: {sorted(_VALID_REPORT_TYPES)}",
        )
    is_admin = current_user.role == UserRole.ADMIN
    if report_type in _ADMIN_ONLY_TYPES and not is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail=f"'{report_type}' is admin-only.")
    ck: dict[str, Any] = {
        "start_date": start_date, "end_date": end_date,
        "site_id": site_id, "supplier_id": supplier_id,
        "category_id": category_id, "approval_status": approval_status,
        "payment_status": payment_status if is_admin else None,
        "payment_date_from": payment_date_from if is_admin else None,
        "payment_date_to":   payment_date_to   if is_admin else None,
    }
    scoped = {
        "site_expenses":          report_service.site_expenses_report,
        "supplier_expenses":      report_service.supplier_expenses_report,
        "category_expenses":      report_service.category_expenses_report,
        "monthly_expenses":       report_service.monthly_expenses_report,
        "approval_status":        report_service.approval_status_report,
        "site_operator_activity": report_service.site_operator_activity_report,
    }
    if report_type in scoped:
        data = scoped[report_type](db, is_admin=is_admin, current_user_id=current_user.id, **ck)
    elif report_type == "custom":
        data = report_service.custom_report(
            db, fields=fields, start_date=start_date, end_date=end_date,
            site_id=site_id, supplier_id=supplier_id, category_id=category_id,
            approval_status=approval_status, payment_status=payment_status,
            payment_date_from=payment_date_from, payment_date_to=payment_date_to,
        )
    elif report_type == "payment_history":
        data = report_service.payment_history_report(db, **ck)
    else:
        data = report_service.outstanding_payments_report(db, **ck)
    return data, is_admin


# ── Legacy GET /{report_type} (wildcard — must stay AFTER all v2 routes) ──────

@router.get("/{report_type}")
def get_report(
    report_type: str,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    start_date: Annotated[date | None, Query()] = None,
    end_date:   Annotated[date | None, Query()] = None,
    site_id:    Annotated[int  | None, Query()] = None,
    supplier_id:  Annotated[int  | None, Query()] = None,
    category_id:  Annotated[int  | None, Query()] = None,
    approval_status:   Annotated[str | None, Query()] = None,
    payment_status:    Annotated[str | None, Query()] = None,
    payment_date_from: Annotated[date | None, Query()] = None,
    payment_date_to:   Annotated[date | None, Query()] = None,
    fields: Annotated[str | None, Query()] = None,
) -> dict:
    data, is_admin = _report_data(
        report_type=report_type, current_user=current_user, db=db,
        start_date=start_date, end_date=end_date, site_id=site_id,
        supplier_id=supplier_id, category_id=category_id,
        approval_status=approval_status, payment_status=payment_status,
        payment_date_from=payment_date_from, payment_date_to=payment_date_to,
        fields=fields,
    )
    return {
        "report_type": report_type,
        "generated_at": datetime.now(tz=timezone.utc).isoformat(),
        "filters_applied": _build_filters_applied(
            start_date=start_date, end_date=end_date, site_id=site_id,
            supplier_id=supplier_id, category_id=category_id,
            approval_status=approval_status, payment_status=payment_status,
            payment_date_from=payment_date_from, payment_date_to=payment_date_to,
            is_admin=is_admin,
        ),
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
    end_date:   date | None = None,
    site_id:    int  | None = None,
    supplier_id:  int  | None = None,
    category_id:  int  | None = None,
    approval_status:   str  | None = None,
    payment_status:    str  | None = None,
    payment_date_from: date | None = None,
    payment_date_to:   date | None = None,
    fields: str | None = None,
) -> StreamingResponse:
    data, is_admin = _report_data(
        report_type=report_type, current_user=current_user, db=db,
        start_date=start_date, end_date=end_date, site_id=site_id,
        supplier_id=supplier_id, category_id=category_id,
        approval_status=approval_status, payment_status=payment_status,
        payment_date_from=payment_date_from, payment_date_to=payment_date_to,
        fields=fields,
    )
    filters = _build_filters_applied(
        start_date=start_date, end_date=end_date, site_id=site_id,
        supplier_id=supplier_id, category_id=category_id,
        approval_status=approval_status, payment_status=payment_status,
        payment_date_from=payment_date_from, payment_date_to=payment_date_to,
        is_admin=is_admin,
    )
    content = export_service.render_export(format, data, report_type.replace("_", " ").title(), filters)
    safe_name = re.sub(r"[^a-z0-9-]+", "-", report_type.lower()).strip("-")
    ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    media = {
        "csv":  "text/csv; charset=utf-8",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "pdf":  "application/pdf",
    }
    return StreamingResponse(
        io.BytesIO(content),
        media_type=media[format],
        headers={"Content-Disposition": f'attachment; filename="{safe_name}-{ts}.{format}"'},
    )

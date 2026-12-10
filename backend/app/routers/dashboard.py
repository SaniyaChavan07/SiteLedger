"""
Role-specific dashboard summaries.

Admin dashboard: financial overview across all sites.
Operator dashboard: personal activity summary — NO financial data.
"""

from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Query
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
from app.schemas.dashboard import AdminChartsOut, OperatorChartsOut
from app.schemas.expenses import AdminDashboardOut, OperatorDashboardOut
from app.services.analytics import (
    DashboardFilters,
    OperatorFilters,
    admin_kpi,
    admin_charts,
    operator_kpi,
    operator_charts,
)

router = APIRouter(prefix="/api/v1/dashboard", tags=["Dashboard"])


# ── Shared filter dependency (admin) ─────────────────────────────────────────

def _dashboard_filters(
    date_from: Annotated[date | None, Query(description="Filter expenses from this date (inclusive)")] = None,
    date_to: Annotated[date | None, Query(description="Filter expenses up to this date (inclusive)")] = None,
    site_id: Annotated[int | None, Query(description="Filter expenses by site")] = None,
    category_id: Annotated[int | None, Query(description="Filter expenses by category")] = None,
    supplier_id: Annotated[int | None, Query(description="Filter expenses by supplier")] = None,
) -> DashboardFilters:
    return DashboardFilters(
        date_from=date_from,
        date_to=date_to,
        site_id=site_id,
        category_id=category_id,
        supplier_id=supplier_id,
    )


FiltersDep = Annotated[DashboardFilters, Depends(_dashboard_filters)]


# ── Operator filter dependency ────────────────────────────────────────────────

def _operator_filters(
    operator: OperatorUser,
    db: Annotated[Session, Depends(get_db)],
    date_from: Annotated[date | None, Query(description="Filter expenses from this date (inclusive)")] = None,
    date_to: Annotated[date | None, Query(description="Filter expenses up to this date (inclusive)")] = None,
    site_id: Annotated[int | None, Query(description="Filter by one of the operator's assigned sites")] = None,
) -> OperatorFilters:
    """
    Build OperatorFilters, silently ignoring site_id if it doesn't
    belong to the authenticated operator's active assignments.
    """
    validated_site_id: int | None = None
    if site_id is not None:
        assigned = (
            db.query(SiteAssignment.site_id)
            .filter(
                SiteAssignment.operator_id == operator.id,
                SiteAssignment.is_active.is_(True),
                SiteAssignment.site_id == site_id,
            )
            .first()
        )
        if assigned is not None:
            validated_site_id = site_id
        # else: silently ignore — not the operator's site

    return OperatorFilters(
        date_from=date_from,
        date_to=date_to,
        site_id=validated_site_id,
    )


OperatorFiltersDep = Annotated[OperatorFilters, Depends(_operator_filters)]


# ── Helper: fetch operator's currently-assigned site IDs ─────────────────────

def _operator_site_ids(operator_id: int, db: Session) -> list[int]:
    rows = (
        db.query(SiteAssignment.site_id)
        .filter(
            SiteAssignment.operator_id == operator_id,
            SiteAssignment.is_active.is_(True),
        )
        .all()
    )
    return [r.site_id for r in rows]


# ── Admin KPI endpoint ────────────────────────────────────────────────────────

@router.get("/admin", response_model=AdminDashboardOut)
def admin_dashboard(
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
    filters: FiltersDep,
):
    """
    Admin KPI summary.

    Site/operator counts are always global (unfiltered).
    Expense aggregates (total_expenses, pending_approval, approved_total,
    rejected_count) respect the optional query filters.
    """
    _ = _admin
    kpi = admin_kpi(db, filters)
    return AdminDashboardOut(**kpi)


# ── Admin charts endpoint ─────────────────────────────────────────────────────

@router.get("/admin/charts", response_model=AdminChartsOut)
def admin_dashboard_charts(
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
    filters: FiltersDep,
):
    """
    Admin chart data.

    Returns breakdown series for category, monthly trends, site-wise
    expenditure, supplier, approval distribution, and payment trends.
    All expense-based series respect the optional query filters.
    Payment monthly trends respect date_from / date_to only.
    """
    _ = _admin
    return admin_charts(db, filters)


# ── Operator KPI endpoint ─────────────────────────────────────────────────────

@router.get("/operator", response_model=OperatorDashboardOut)
def operator_dashboard(
    operator: OperatorUser,
    db: Annotated[Session, Depends(get_db)],
    filters: OperatorFiltersDep,
):
    """
    Personal activity summary for the authenticated operator.

    - assigned_sites always reflects current active assignments (unfiltered).
    - All expense counts (total_expenses, draft_expenses, …) respect the
      optional date_from / date_to / site_id filters.
    - site_id is silently ignored if it isn't one of the operator's sites.
    - No financial data, payment amounts or payment history is included.
    """
    kpi = operator_kpi(db, operator.id, filters)
    return OperatorDashboardOut(**kpi)


# ── Operator charts endpoint ──────────────────────────────────────────────────

@router.get("/operator/charts", response_model=OperatorChartsOut)
def operator_dashboard_charts(
    operator: OperatorUser,
    db: Annotated[Session, Depends(get_db)],
    filters: OperatorFiltersDep,
):
    """
    Chart data for the authenticated operator.

    Same optional filters as GET /operator (date_from, date_to, site_id).
    All series are scoped to expenses created by this operator.

    Contains ZERO amount / payment / financial fields.
    """
    site_ids = _operator_site_ids(operator.id, db)
    return operator_charts(db, operator.id, filters, site_ids)

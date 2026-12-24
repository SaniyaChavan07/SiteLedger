"""Administrator dashboard summaries and analytics."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies import AdminUser
from app.schemas.dashboard import (
    AdminChartsOut,
    AdminDashboardPageOut,
    RecentExpenseOut,
    RecentPaymentOut,
    SiteCardOut,
)
from app.schemas.expenses import AdminDashboardOut
from app.services.analytics import (
    DashboardFilters,
    admin_charts,
    admin_kpi,
    recent_expenses,
    recent_payments,
    site_financial_cards,
)

router = APIRouter(prefix="/api/v1/dashboard", tags=["Dashboard"])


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


@router.get("/admin", response_model=AdminDashboardOut)
def admin_dashboard(
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
    filters: FiltersDep,
):
    return AdminDashboardOut(**admin_kpi(db, filters))


@router.get("/admin/consolidated", response_model=AdminDashboardPageOut)
def admin_dashboard_consolidated(
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
    filters: FiltersDep,
):
    return AdminDashboardPageOut(
        overview=AdminDashboardOut(**admin_kpi(db, filters)),
        site_cards=[SiteCardOut(**card) for card in site_financial_cards(db)],
        recent_expenses=[RecentExpenseOut(**expense) for expense in recent_expenses(db)],
        recent_payments=[RecentPaymentOut(**payment) for payment in recent_payments(db)],
    )


@router.get("/admin/site-cards", response_model=list[SiteCardOut])
def admin_site_cards(
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    return [SiteCardOut(**card) for card in site_financial_cards(db)]


@router.get("/admin/recent-expenses", response_model=list[RecentExpenseOut])
def admin_recent_expenses(
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    return [RecentExpenseOut(**expense) for expense in recent_expenses(db)]


@router.get("/admin/recent-payments", response_model=list[RecentPaymentOut])
def admin_recent_payments(
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    return [RecentPaymentOut(**payment) for payment in recent_payments(db)]


@router.get("/admin/charts", response_model=AdminChartsOut)
def admin_dashboard_charts(
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
    filters: FiltersDep,
):
    return admin_charts(db, filters)

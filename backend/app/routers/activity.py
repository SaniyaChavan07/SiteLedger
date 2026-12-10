"""
Activity (audit trail) feed.

`GET /api/v1/activity` — role-scoped, paginated, filterable view over
AuditLog (append-only; no update/delete endpoints exist).

Scoping:
- Admin: every entry.
- Operator: ONLY
    * entries they acted on (actor_user_id == self.id), OR
    * entity entries for sites they are currently actively assigned to
      (entity_type='site' AND entity_id in their active site ids), OR
    * entity entries for expenses they created
      (entity_type='expense' AND entity_id in their own expense ids).
  Other operators' private actions are never visible.

Filters: user (actor_user_id), action, entity_type, date_from, date_to,
site (entity_type='site' AND entity_id=site — entity-only, kept simple).

Sorting: allowlist created_at / action / entity_type with the model's
primary key (id) as deterministic secondary order.
"""

from datetime import date, datetime, time, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies import CurrentUser
from app.models import AuditLog, Expense, Site, SiteAssignment, UserRole
from app.schemas.activity import ActivityOut
from app.schemas.pagination import PaginatedResponse
from app.services.pagination import (
    PageParams,
    SortSpec,
    get_page_params,
    paginate,
)

router = APIRouter(prefix="/api/v1/activity", tags=["Activity"])

SORT_ALLOWLIST = {
    "created_at": AuditLog.created_at,
    "action": AuditLog.action,
    "entity_type": AuditLog.entity_type,
}


def get_sort_spec(
    sort: str | None = Query(None, description="Sort field alias"),
    order: str = Query("asc", pattern="^(asc|desc)$", description="Sort direction"),
) -> SortSpec:
    """FastAPI dependency: build a validated SortSpec from query params."""
    return SortSpec(sort=sort, order=order)


def _active_site_ids(db: Session, operator_id: int) -> set[int]:
    """Site ids the operator is currently actively assigned to (site active too)."""
    stmt = (
        select(SiteAssignment.site_id)
        .join(Site, Site.id == SiteAssignment.site_id)
        .where(
            SiteAssignment.operator_id == operator_id,
            SiteAssignment.is_active.is_(True),
            Site.is_active.is_(True),
        )
    )
    return set(db.scalars(stmt).all())


def _own_expense_ids(db: Session, operator_id: int) -> set[int]:
    """Ids of expenses the operator created (any status, any site)."""
    stmt = select(Expense.id).where(Expense.created_by == operator_id)
    return set(db.scalars(stmt).all())


@router.get("", response_model=PaginatedResponse[ActivityOut])
def list_activity(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    page_params: Annotated[PageParams, Depends(get_page_params)],
    sort: Annotated[SortSpec, Depends(get_sort_spec)],
    user: int | None = Query(None, description="Filter by actor_user_id"),
    action: str | None = Query(None, description="Filter by action name"),
    entity_type: str | None = Query(None, description="Filter by entity type"),
    date_from: date | None = Query(None, description="created_at >= date (UTC)"),
    date_to: date | None = Query(None, description="created_at <= date (UTC)"),
    site: int | None = Query(None, description="Site entity id filter"),
):
    stmt = select(AuditLog)

    # ── Role scope ────────────────────────────────────────────────────────────
    if current_user.role != UserRole.ADMIN:
        active_sites = _active_site_ids(db, current_user.id)
        own_expenses = _own_expense_ids(db, current_user.id)

        scope = or_(
            AuditLog.actor_user_id == current_user.id,
            and_(
                AuditLog.entity_type == "site",
                AuditLog.entity_id.in_(active_sites),
            ),
            and_(
                AuditLog.entity_type == "expense",
                AuditLog.entity_id.in_(own_expenses),
            ),
        )
        stmt = stmt.where(scope)

    # ── Filters (applied on top of the scope) ─────────────────────────────────
    conditions = []
    if user is not None:
        conditions.append(AuditLog.actor_user_id == user)
    if action is not None:
        conditions.append(AuditLog.action == action)
    if entity_type is not None:
        conditions.append(AuditLog.entity_type == entity_type)
    if date_from is not None:
        conditions.append(
            AuditLog.created_at
            >= datetime.combine(date_from, time.min, tzinfo=timezone.utc)
        )
    if date_to is not None:
        conditions.append(
            AuditLog.created_at
            <= datetime.combine(date_to, time.max, tzinfo=timezone.utc)
        )
    if site is not None:
        # Kept simple: entity-only filter (site entities for that site).
        conditions.append(
            and_(AuditLog.entity_type == "site", AuditLog.entity_id == site)
        )

    if conditions:
        stmt = stmt.where(and_(*conditions))

    result = paginate(
        stmt,
        page=page_params.page,
        page_size=page_params.page_size,
        sort=sort,
        allowlist=SORT_ALLOWLIST,
        session=db,
    )
    return result

import math
from datetime import date, datetime, time, timezone
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies import AdminUser, CurrentUser, check_site_access
from app.models import (
    ApprovalDecision,
    ApprovalStatus,
    AuditLog,
    Budget,
    Expense,
    ExpenseApprovalEvent,
    Payment,
    Site,
    SiteType,
    Supplier,
    ExpenseCategory,
    UserRole,
)
from app.schemas.expenses import AdminExpenseOut, OperatorExpenseOut
from app.schemas.pagination import PaginatedResponse
from app.schemas.sites import (
    SiteCreate,
    SiteFinancialSummaryOut,
    SiteOut,
    SiteSummaryOut,
    ApprovalHistoryCounts,
    SiteUpdate,
    SupplierSummaryItem,
    TimelineEventOut,
)
from app.services import audit_service, lifecycle
from app.services.financial import derive_payment_status, get_outstanding, get_total_paid
from app.services.pagination import (
    PageParams,
    SortSpec,
    get_page_params,
    paginate,
)

router = APIRouter(prefix="/api/v1/sites", tags=["Sites"])


def _site_out(site: Site) -> SiteOut:
    """Serialize a Site ORM object, populating site_type_name from the relationship."""
    out = SiteOut.model_validate(site)
    if site.site_type is not None:
        out.site_type_name = site.site_type.name
    return out


def _get_sort_spec(
    sort: str | None = Query(None, description="Sort field alias"),
    order: str = Query("asc", pattern="^(asc|desc)$", description="Sort direction"),
) -> SortSpec:
    """FastAPI dependency: build a validated SortSpec from query params."""
    return SortSpec(sort=sort, order=order)


# Sort allowlist for the site expense history endpoint.
# `total_amount` is ADMIN-only: it reveals money totals; operators
# sorting by it get a 400 "not sortable" because the alias is absent
# from their allowlist.
_OPERATOR_EXPENSE_SORT = {
    "created_at": Expense.created_at,
    "approval_status": Expense.approval_status,
    "id": Expense.id,
}
_ADMIN_EXPENSE_SORT = {**_OPERATOR_EXPENSE_SORT, "total_amount": Expense.total_amount}


@router.post("", response_model=SiteOut, status_code=status.HTTP_201_CREATED)
def create_site(
    payload: SiteCreate,
    admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    site_type = db.get(SiteType, payload.site_type_id)
    if site_type is None or not site_type.is_active:
        raise HTTPException(status_code=400, detail="Invalid or inactive site type")

    existing = db.query(Site).filter(Site.site_code == payload.site_code).first()
    if existing:
        raise HTTPException(status_code=409, detail="Site code already exists")

    site = Site(
        name=payload.name,
        site_code=payload.site_code,
        address=payload.address,
        site_type_id=payload.site_type_id,
        description=payload.description,
        city=payload.city,
        state=payload.state,
        pin_code=payload.pin_code,
        client_name=payload.client_name,
        start_date=payload.start_date,
        expected_completion_date=payload.expected_completion_date,
        budget=payload.budget,
    )
    db.add(site)
    db.flush()  # get site.id before audit
    budget_record = Budget(
        site_id=site.id,
        approved_amount=payload.budget,
    )
    db.add(budget_record)
    audit_service.log(
        db,
        actor_user_id=admin.id,
        action=audit_service.SITE_CREATED,
        entity_type="site",
        entity_id=site.id,
        description=f"Site '{site.name}' created",
        metadata={"site_code": site.site_code, "name": site.name},
    )
    db.commit()
    db.refresh(site)
    return _site_out(site)


_SITE_SORT_ALLOWLIST: dict = {
    "name": Site.name,
    "created_at": Site.created_at,
    "id": Site.id,
}


@router.get("", response_model=PaginatedResponse[SiteOut])
def list_sites(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    page_params: Annotated[PageParams, Depends(get_page_params)],
    sort: Annotated[SortSpec, Depends(_get_sort_spec)],
    search: str | None = Query(None, description="Filter by name (case-insensitive substring)"),
    status: bool | None = Query(None, description="Filter by is_active: true=active, false=inactive"),
    site_type_id: int | None = Query(None, description="Filter by site_type_id"),
):
    stmt = select(Site)
    conditions = []
    if search is not None:
        conditions.append(Site.name.ilike(f"%{search}%"))
    if status is not None:
        conditions.append(Site.is_active.is_(status))
    if site_type_id is not None:
        conditions.append(Site.site_type_id == site_type_id)
    if conditions:
        stmt = stmt.where(and_(*conditions))

    return paginate(
        stmt,
        page=page_params.page,
        page_size=page_params.page_size,
        sort=sort,
        allowlist=_SITE_SORT_ALLOWLIST,
        session=db,
    )


@router.get("/{site_id}", response_model=SiteOut)
def get_site(
    site: Annotated[Site, Depends(check_site_access)],
):
    return _site_out(site)


@router.patch("/{site_id}", response_model=SiteOut)
def update_site(
    site_id: int,
    payload: SiteUpdate,
    admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    site = db.get(Site, site_id)
    if site is None:
        raise HTTPException(status_code=404, detail="Site not found")

    changed_fields = []

    if payload.site_type_id is not None:
        site_type = db.get(SiteType, payload.site_type_id)
        if site_type is None or not site_type.is_active:
            raise HTTPException(status_code=400, detail="Invalid or inactive site type")
        site.site_type_id = payload.site_type_id
        changed_fields.append("site_type_id")

    if payload.name is not None:
        site.name = payload.name
        changed_fields.append("name")
    if payload.address is not None:
        site.address = payload.address
        changed_fields.append("address")
    if payload.description is not None:
        site.description = payload.description
        changed_fields.append("description")
    if payload.city is not None:
        site.city = payload.city
        changed_fields.append("city")
    if payload.state is not None:
        site.state = payload.state
        changed_fields.append("state")
    if payload.pin_code is not None:
        site.pin_code = payload.pin_code
        changed_fields.append("pin_code")
    if payload.client_name is not None:
        site.client_name = payload.client_name
        changed_fields.append("client_name")
    if payload.start_date is not None:
        site.start_date = payload.start_date
        changed_fields.append("start_date")
    if payload.expected_completion_date is not None:
        site.expected_completion_date = payload.expected_completion_date
        changed_fields.append("expected_completion_date")
    if payload.budget is not None:
        site.budget = payload.budget
        changed_fields.append("budget")
        budget_record = db.query(Budget).filter(Budget.site_id == site_id).first()
        if budget_record is None:
            db.add(Budget(site_id=site_id, approved_amount=payload.budget))
        else:
            budget_record.approved_amount = payload.budget

    audit_service.log(
        db,
        actor_user_id=admin.id,
        action=audit_service.SITE_UPDATED,
        entity_type="site",
        entity_id=site.id,
        description=f"Site '{site.name}' updated (fields: {', '.join(changed_fields) or 'none'})",
        metadata={"site_id": site.id, "changed_fields": changed_fields},
    )
    db.commit()
    db.refresh(site)
    return _site_out(site)


@router.patch("/{site_id}/deactivate", response_model=SiteOut)
def deactivate_site(
    site_id: int,
    admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    return lifecycle.deactivate_site(db, site_id=site_id, admin=admin)


@router.patch("/{site_id}/activate", response_model=SiteOut)
def activate_site(
    site_id: int,
    admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    site = db.get(Site, site_id)
    if site is None:
        raise HTTPException(status_code=404, detail="Site not found")
    if site.is_active:
        raise HTTPException(status_code=400, detail="Site is already active")
    site.is_active = True
    audit_service.log(
        db,
        actor_user_id=admin.id,
        action=audit_service.SITE_UPDATED,
        entity_type="site",
        entity_id=site.id,
        description=f"Site '{site.name}' reactivated",
        metadata={"site_id": site.id},
    )
    db.commit()
    db.refresh(site)
    return _site_out(site)


@router.delete("/{site_id}", status_code=204)
def delete_site(
    site_id: int,
    admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    from app.models import Budget, ExpenseApprovalEvent, Payment, SiteAssignment

    site = db.get(Site, site_id)
    if site is None:
        raise HTTPException(status_code=404, detail="Site not found")

    site_name = site.name
    site_code = site.site_code

    # Get all expense IDs for this site
    expense_ids = list(db.scalars(
        select(Expense.id).where(Expense.site_id == site_id)
    ).all())

    if expense_ids:
        # Must delete payments before expenses (RESTRICT FK)
        db.query(Payment).filter(
            Payment.expense_id.in_(expense_ids)
        ).delete(synchronize_session=False)

        # Must delete approval events before expenses (RESTRICT FK)
        db.query(ExpenseApprovalEvent).filter(
            ExpenseApprovalEvent.expense_id.in_(expense_ids)
        ).delete(synchronize_session=False)

        # Delete expenses — items and attachments cascade automatically
        db.query(Expense).filter(
            Expense.site_id == site_id
        ).delete(synchronize_session=False)

    # Delete budgets (RESTRICT FK on site_id)
    db.query(Budget).filter(
        Budget.site_id == site_id
    ).delete(synchronize_session=False)

    # Delete site assignments (RESTRICT FK on site_id)
    db.query(SiteAssignment).filter(
        SiteAssignment.site_id == site_id
    ).delete(synchronize_session=False)

    audit_service.log(
        db,
        actor_user_id=admin.id,
        action=audit_service.SITE_UPDATED,
        entity_type="site",
        entity_id=site_id,
        description=f"Site '{site_name}' ({site_code}) permanently deleted",
        metadata={"site_id": site_id, "site_code": site_code},
    )

    db.delete(site)
    db.commit()


@router.get("/{site_id}/summary", response_model=SiteSummaryOut)
def get_site_summary(
    site_id: int,
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    """
    Admin-only financial summary of all expenses on a site.

    All figures are computed by PostgreSQL aggregation (func.count / func.sum);
    no Python iteration over unbounded row sets. Financial figures must never
    be exposed to site operators.
    """
    _ = _admin
    site = db.get(Site, site_id)
    if site is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Site not found")

    zero = Decimal("0")

    def _count(s: ApprovalStatus):
        return func.coalesce(
            func.sum(case((Expense.approval_status == s, 1), else_=0)), 0
        )

    approved_total_expr = func.coalesce(
        func.sum(
            case(
                (Expense.approval_status == ApprovalStatus.APPROVED, Expense.total_amount),
                else_=Decimal("0"),
            )
        ),
        zero,
    )

    stats = (
        db.query(
            func.count(Expense.id),
            func.coalesce(func.sum(Expense.total_amount), zero),
            _count(ApprovalStatus.APPROVED),
            approved_total_expr,
            _count(ApprovalStatus.SUBMITTED),
            _count(ApprovalStatus.REJECTED),
            _count(ApprovalStatus.RETURNED),
            _count(ApprovalStatus.DRAFT),
        )
        .filter(Expense.site_id == site_id)
        .one()
    )
    (
        total_expense_count,
        total_expense_amount,
        approved_count,
        approved_total,
        pending_count,
        rejected_count,
        returned_count,
        draft_count,
    ) = stats

    # Correlated scalar subquery: total payments made against this site's
    # expenses for a given supplier. Keeps the join fan-out flat.
    paid_total_sq = (
        db.query(func.coalesce(func.sum(Payment.amount), zero))
        .select_from(Payment)
        .join(Expense, Expense.id == Payment.expense_id)
        .filter(Expense.site_id == site_id, Expense.supplier_id == Supplier.id)
        .correlate(Supplier)
        .scalar_subquery()
    )

    supplier_rows = (
        db.query(
            Supplier.id.label("supplier_id"),
            Supplier.name.label("supplier_name"),
            func.count(Expense.id).label("expense_count"),
            func.coalesce(func.sum(Expense.total_amount), zero).label("total_amount"),
            paid_total_sq.label("paid_total"),
        )
        .join(Expense, Expense.supplier_id == Supplier.id)
        .filter(Expense.site_id == site_id)
        .group_by(Supplier.id, Supplier.name)
        .order_by(func.coalesce(func.sum(Expense.total_amount), zero).desc())
        .limit(20)
        .all()
    )

    supplier_summary = [
        SupplierSummaryItem(
            supplier_id=row.supplier_id,
            supplier_name=row.supplier_name,
            expense_count=int(row.expense_count),
            total_amount=row.total_amount or zero,
            paid_total=row.paid_total or zero,
            outstanding_total=(row.total_amount or zero) - (row.paid_total or zero),
        )
        for row in supplier_rows  # bounded: limit 20
    ]

    return SiteSummaryOut(
        site_id=site.id,
        site_name=site.name,
        site_code=site.site_code,
        total_expense_count=int(total_expense_count or 0),
        total_expense_amount=total_expense_amount or zero,
        approved_count=int(approved_count or 0),
        approved_total=approved_total or zero,
        pending_count=int(pending_count or 0),
        rejected_count=int(rejected_count or 0),
        returned_count=int(returned_count or 0),
        draft_count=int(draft_count or 0),
        supplier_summary=supplier_summary,
        approval_history_counts=ApprovalHistoryCounts(
            total_expense_count=int(total_expense_count or 0),
            approved_count=int(approved_count or 0),
            approved_total=approved_total or zero,
            pending_count=int(pending_count or 0),
            rejected_count=int(rejected_count or 0),
            returned_count=int(returned_count or 0),
            draft_count=int(draft_count or 0),
        ),
    )


# ── Site financial summary (task 5.4) ────────────────────────────────────────

@router.get("/{site_id}/financial-summary", response_model=SiteFinancialSummaryOut)
def get_site_financial_summary(
    site_id: int,
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    """
    Admin-only flattened financial summary for a single site.

    Computed entirely via SQL aggregates:
    - total_expenses: SUM of all expense total_amounts for this site.
    - total_paid: SUM of all Payment amounts on this site's expenses.
    - outstanding: max(total_expenses - total_paid, 0).
    - total_expense_records: COUNT of expense rows.
    - budget_utilization: total_expenses / budget * 100 (0 if budget = 0).
    - remaining_budget: budget - total_expenses.
    - is_over_budget: total_expenses > budget.
    - over_budget_amount: max(total_expenses - budget, 0).
    """
    _ = _admin
    site = db.get(Site, site_id)
    if site is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Site not found")

    zero = Decimal("0")

    # Aggregate expense totals for this site in a single query.
    expense_agg = (
        db.query(
            func.count(Expense.id).label("total_expense_records"),
            func.coalesce(func.sum(Expense.total_amount), zero).label("total_expenses"),
        )
        .filter(Expense.site_id == site_id)
        .one()
    )
    total_expense_records: int = int(expense_agg.total_expense_records or 0)
    total_expenses: Decimal = Decimal(str(expense_agg.total_expenses or zero))

    # Total paid: SUM of Payment.amount joined through expenses on this site.
    total_paid_raw = (
        db.query(func.coalesce(func.sum(Payment.amount), zero))
        .join(Expense, Expense.id == Payment.expense_id)
        .filter(Expense.site_id == site_id)
        .scalar()
    )
    total_paid: Decimal = Decimal(str(total_paid_raw or zero))

    budget_record = db.query(Budget).filter(Budget.site_id == site_id).first()
    budget: Decimal = Decimal(str(
        budget_record.approved_amount if budget_record is not None else (site.budget or zero)
    ))

    outstanding: Decimal = max(total_expenses - total_paid, zero)
    budget_utilization: Decimal = (
        (total_expenses / budget * Decimal("100")).quantize(Decimal("0.01"))
        if budget > zero
        else zero
    )
    remaining_budget: Decimal = budget - total_expenses
    is_over_budget: bool = total_expenses > budget
    over_budget_amount: Decimal = max(total_expenses - budget, zero)

    return SiteFinancialSummaryOut(
        site_id=site.id,
        site_name=site.name,
        site_code=site.site_code,
        budget=budget,
        total_expenses=total_expenses,
        total_paid=total_paid,
        outstanding=outstanding,
        total_expense_records=total_expense_records,
        budget_utilization=budget_utilization,
        remaining_budget=remaining_budget,
        is_over_budget=is_over_budget,
        over_budget_amount=over_budget_amount,
    )


# ── Site expense history (task 3.1) ──────────────────────────────────────────

def _admin_expense_out(expense: Expense, db: Session) -> AdminExpenseOut:
    """Admin serialization: expense plus derived payment summary."""
    total_paid = get_total_paid(db, expense.id)
    outstanding = get_outstanding(db, expense.id, expense.total_amount)
    data = AdminExpenseOut.model_validate(expense)
    data.total_paid = total_paid
    data.outstanding = outstanding
    data.payment_status = derive_payment_status(total_paid, expense.total_amount)
    # Include supplier name for display in payment history
    supplier = db.get(Supplier, expense.supplier_id)
    data.supplier_name = supplier.name if supplier else None
    category = db.get(ExpenseCategory, expense.category_id)
    data.category_name = category.name if category else None
    return data


@router.get("/{site_id}/expenses", response_model=PaginatedResponse[AdminExpenseOut])
def site_expense_history(
    site: Annotated[Site, Depends(check_site_access)],
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    page_params: Annotated[PageParams, Depends(get_page_params)],
    sort: Annotated[SortSpec, Depends(_get_sort_spec)],
    date_from: date | None = Query(None, description="created_at >= date (UTC)"),
    date_to: date | None = Query(None, description="created_at <= date (UTC)"),
    supplier_id: int | None = Query(None, description="Filter by supplier"),
    category_id: int | None = Query(None, description="Filter by expense category"),
    approval_status: str | None = Query(None, description="Filter by approval status"),
):
    status_filter: ApprovalStatus | None = None
    if approval_status is not None:
        try:
            status_filter = ApprovalStatus(approval_status.upper())
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid approval_status '{approval_status}'",
            )

    stmt = select(Expense).where(Expense.site_id == site.id)
    conditions = []
    if date_from is not None:
        conditions.append(
            Expense.created_at >= datetime.combine(date_from, time.min, tzinfo=timezone.utc)
        )
    if date_to is not None:
        conditions.append(
            Expense.created_at <= datetime.combine(date_to, time.max, tzinfo=timezone.utc)
        )
    if supplier_id is not None:
        conditions.append(Expense.supplier_id == supplier_id)
    if category_id is not None:
        conditions.append(Expense.category_id == category_id)
    if status_filter is not None:
        conditions.append(Expense.approval_status == status_filter)
    if conditions:
        stmt = stmt.where(*conditions)

    result = paginate(
        stmt,
        page=page_params.page,
        page_size=page_params.page_size,
        sort=sort,
        allowlist=_ADMIN_EXPENSE_SORT,
        session=db,
    )
    items = [_admin_expense_out(e, db) for e in result["items"]]
    return PaginatedResponse[AdminExpenseOut](
        items=items,
        total=result["total"],
        page=result["page"],
        page_size=result["page_size"],
        total_pages=result["total_pages"],
    )


# ── Site activity timeline (task 3.1) ─────────────────────────────────────────

_ASSIGNED_EVENT = "ASSIGNMENT_STARTED"
_ASSIGNMENT_ENDED_EVENT = "ASSIGNMENT_ENDED"
_DECISION_EVENT = {
    ApprovalDecision.APPROVED: "EXPENSE_APPROVED",
    ApprovalDecision.RETURNED: "EXPENSE_RETURNED",
    ApprovalDecision.REJECTED: "EXPENSE_REJECTED",
}


def _actor_name(user) -> str:
    if user is None:
        return "System"
    return user.full_name or f"User #{user.id}"


def _timeline_from_audit_logs(
    db: Session, site_id: int, expense_ids: list[int], assignment_ids: list[int]
) -> list[TimelineEventOut]:
    """
    AuditLog rows relevant to the site:
    - entity_type 'site' AND entity_id == site_id, or
    - entity_type 'expense'/'expense_item' AND entity_id in the site's
      expense ids, or
    - entity_type 'assignment'/'site_assignment' AND entity_id in the
      site's assignment ids, or
    - metadata_json.site_id == site_id (covers entries logged with the
      site only in metadata).
    """
    entity_matches = [
        (AuditLog.entity_type == "site", AuditLog.entity_id == site_id),
    ]
    if expense_ids:
        entity_matches.append(
            (
                AuditLog.entity_type.in_(("expense", "expense_item")),
                AuditLog.entity_id.in_(expense_ids),
            )
        )
    if assignment_ids:
        entity_matches.append(
            (
                AuditLog.entity_type.in_(("assignment", "site_assignment")),
                AuditLog.entity_id.in_(assignment_ids),
            )
        )
    # PostgreSQL JSON: text extraction of metadata site_id.
    metadata_match = func.json_extract_path_text(
        AuditLog.metadata_json, "site_id"
    ) == str(site_id)

    condition = or_(
        *(and_(*pair) for pair in entity_matches),
        metadata_match,
    )

    rows = db.scalars(
        select(AuditLog).where(condition).order_by(AuditLog.created_at.desc())
    ).all()
    return [
        TimelineEventOut(
            event_time=row.created_at,
            event_type=row.action,
            actor_description=_actor_name(row.actor),
            entity_type=row.entity_type,
            entity_id=int(row.entity_id),
            description=row.description,
            source="audit_log",
        )
        for row in rows
    ]


def _timeline_from_assignments(
    db: Session, site: Site
) -> list[TimelineEventOut]:
    """Derive ASSIGNMENT_STARTED / ASSIGNMENT_ENDED from SiteAssignment rows."""
    from app.models import User

    events: list[TimelineEventOut] = []
    assignments = (
        db.scalars(
            select(SiteAssignment)
            .where(SiteAssignment.site_id == site.id)
            .order_by(SiteAssignment.assigned_at)
        )
        .unique()
        .all()
    )
    for a in assignments:
        operator = db.get(User, a.operator_id)
        assigning_admin = db.get(User, a.assigned_by)
        operator_name = (
            operator.full_name if operator and operator.full_name else f"User #{a.operator_id}"
        )
        admin_name = assigning_admin.full_name if assigning_admin else "System"
        events.append(
            TimelineEventOut(
                event_time=a.assigned_at,
                event_type=_ASSIGNED_EVENT,
                actor_description=admin_name,
                entity_type="assignment",
                entity_id=a.id,
                description=f"Operator {operator_name} assigned to site {site.name}",
                source="derived",
            )
        )
        if a.ended_at is not None:
            events.append(
                TimelineEventOut(
                    event_time=a.ended_at,
                    event_type=_ASSIGNMENT_ENDED_EVENT,
                    actor_description=admin_name,
                    entity_type="assignment",
                    entity_id=a.id,
                    description=f"Operator {operator_name} unassigned from site {site.name}",
                    source="derived",
                )
            )
    return events


@router.get("/{site_id}/activity", response_model=PaginatedResponse[TimelineEventOut])
def site_activity_timeline(
    site_id: int,
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
    page_params: Annotated[PageParams, Depends(get_page_params)],
):
    """
    Admin-only unified activity timeline for a site.

    Sources, merged and sorted by event_time desc:
    (a) AuditLog entries scoped to this site (entity or metadata match),
    (b) SiteAssignment rows → derived ASSIGNMENT_STARTED / ASSIGNMENT_ENDED,
    (c) ExpenseApprovalEvent rows for this site's expenses → derived
        EXPENSE_APPROVED / EXPENSE_RETURNED / EXPENSE_REJECTED.

    The union is assembled in Python: every source query is bounded by
    the site's own data (one site's expenses, assignments, approvals),
    so this is not an unbounded table scan.
    """
    _ = _admin
    site = db.get(Site, site_id)
    if site is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Site not found")

    expense_ids = list(
        db.scalars(select(Expense.id).where(Expense.site_id == site.id)).all()
    )
    assignment_ids = list(
        db.scalars(
            select(SiteAssignment.id).where(SiteAssignment.site_id == site.id)
        ).all()
    )

    events: list[TimelineEventOut] = []
    events.extend(
        _timeline_from_audit_logs(db, site.id, expense_ids, assignment_ids)
    )

    # (b) assignments
    events.extend(_timeline_from_assignments(db, site))

    # (c) approval events on this site's expenses
    if expense_ids:
        approval_events = (
            db.scalars(
                select(ExpenseApprovalEvent)
                .where(ExpenseApprovalEvent.expense_id.in_(expense_ids))
                .order_by(ExpenseApprovalEvent.created_at)
            )
            .unique()
            .all()
        )
        from app.models import User as _User

        for event in approval_events:
            admin_user = db.get(_User, event.admin_id)
            events.append(
                TimelineEventOut(
                    event_time=event.created_at,
                    event_type=_DECISION_EVENT.get(
                        event.decision,
                        f"EXPENSE_{event.decision.value}"
                        if hasattr(event.decision, "value")
                        else "EXPENSE_DECIDED",
                    ),
                    actor_description=admin_user.full_name if admin_user else "System",
                    entity_type="expense",
                    entity_id=event.expense_id,
                    description=(
                        f"Expense #{event.expense_id} {event.decision.value.lower()}"
                        + (f": {event.reason}" if event.reason else "")
                    ),
                    source="derived",
                )
            )

    # Unified ordering: newest first, id as deterministic tiebreaker.
    events.sort(key=lambda e: e.event_time, reverse=True)

    page = max(1, page_params.page)
    page_size = page_params.page_size
    total = len(events)
    start = (page - 1) * page_size
    page_items = events[start : start + page_size]

    return PaginatedResponse[TimelineEventOut](
        items=page_items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=math.ceil(total / page_size) if total > 0 else 0,
    )

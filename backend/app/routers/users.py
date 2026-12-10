from datetime import date, datetime, time, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import and_, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.session import get_db
from app.dependencies import AdminUser
from app.models import Site, SiteAssignment, User, UserRole
from app.schemas.pagination import PaginatedResponse
from app.schemas.users import (
    AssignmentCreate,
    AssignmentOut,
    UserCreate,
    UserDetailOut,
    UserOut,
)
from app.services import audit_service, lifecycle, notification_service
from app.services.pagination import (
    PageParams,
    SortSpec,
    get_page_params,
    paginate,
)

router = APIRouter(prefix="/api/v1", tags=["Users"])

USER_SORT_ALLOWLIST: dict = {
    "full_name": User.full_name,
    "email": User.email,
    "created_at": User.created_at,
    "id": User.id,
}

ASSIGNMENT_SORT_ALLOWLIST: dict = {
    "assigned_at": SiteAssignment.assigned_at,
    "ended_at": SiteAssignment.ended_at,
    "is_active": SiteAssignment.is_active,
    "site_id": SiteAssignment.site_id,
    "operator_id": SiteAssignment.operator_id,
}


def _get_sort_spec(
    sort: str | None = Query(None, description="Sort field alias"),
    order: str = Query("asc", pattern="^(asc|desc)$", description="Sort direction"),
) -> SortSpec:
    """FastAPI dependency: build a validated SortSpec from query params."""
    return SortSpec(sort=sort, order=order)


def _enrich_assignments(assignments: list, db: Session) -> list[AssignmentOut]:
    """Convert ORM rows to AssignmentOut with site_name / operator_name."""
    result = []
    for a in assignments:
        site = db.get(Site, a.site_id)
        operator = db.get(User, a.operator_id)
        result.append(
            AssignmentOut(
                id=a.id,
                site_id=a.site_id,
                operator_id=a.operator_id,
                assigned_by=a.assigned_by,
                assigned_at=a.assigned_at,
                ended_at=a.ended_at,
                is_active=a.is_active,
                site_name=site.name if site is not None else None,
                operator_name=operator.full_name if operator is not None else None,
            )
        )
    return result


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(status_code=409, detail="Email already registered")

    user = User(
        full_name=payload.full_name,
        email=payload.email,
        password_hash=hash_password(payload.password),
        role=payload.role,
    )
    db.add(user)
    db.flush()  # get user.id before audit
    audit_service.log(
        db,
        actor_user_id=admin.id,
        action=audit_service.USER_CREATED,
        entity_type="user",
        entity_id=user.id,
        description=f"User '{user.email}' created with role {user.role.value}",
        metadata={"email": user.email, "role": user.role.value, "user_id": user.id},
    )
    db.commit()
    db.refresh(user)
    return user


@router.get("/users", response_model=PaginatedResponse[UserOut])
def list_users(
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
    page_params: Annotated[PageParams, Depends(get_page_params)],
    sort: Annotated[SortSpec, Depends(_get_sort_spec)],
    search: str | None = Query(None, description="Filter by full_name or email (case-insensitive substring)"),
    is_active: bool | None = Query(None, description="Filter by is_active"),
    role: str | None = Query(None, description="Filter by role (ADMIN / SITE_OPERATOR)"),
):
    """Admin-only paginated user list with optional filters and sorting."""
    _ = _admin
    stmt = select(User)

    conditions = []
    if search is not None:
        conditions.append(
            or_(
                User.full_name.ilike(f"%{search}%"),
                User.email.ilike(f"%{search}%"),
            )
        )
    if is_active is not None:
        conditions.append(User.is_active.is_(is_active))
    if role is not None:
        from app.models.user import UserRole as _UserRole
        try:
            role_enum = _UserRole(role.upper())
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid role '{role}'. Must be ADMIN or SITE_OPERATOR",
            )
        conditions.append(User.role == role_enum)
    if conditions:
        stmt = stmt.where(and_(*conditions))

    return paginate(
        stmt,
        page=page_params.page,
        page_size=page_params.page_size,
        sort=sort,
        allowlist=USER_SORT_ALLOWLIST,
        session=db,
    )


@router.post(
    "/sites/{site_id}/assignments",
    response_model=AssignmentOut,
    status_code=status.HTTP_201_CREATED,
)
def create_assignment(
    site_id: int,
    payload: AssignmentCreate,
    admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    site = db.get(Site, site_id)
    if site is None:
        raise HTTPException(status_code=404, detail="Site not found")

    operator = db.get(User, payload.operator_id)
    if operator is None or operator.role != UserRole.SITE_OPERATOR:
        raise HTTPException(status_code=400, detail="User is not a site operator")
    if not operator.is_active:
        raise HTTPException(status_code=400, detail="Operator account is inactive")

    # End any existing active assignment for this site
    existing = (
        db.query(SiteAssignment)
        .filter(
            SiteAssignment.site_id == site_id,
            SiteAssignment.is_active.is_(True),
        )
        .first()
    )
    if existing:
        existing.is_active = False
        existing.ended_at = datetime.now(timezone.utc)
        notification_service.notify(
            db,
            recipient_user_ids=[existing.operator_id],
            event_type=notification_service.ASSIGNMENT_ENDED,
            title="Site assignment ended",
            message=f"Your assignment to site #{site_id} has ended.",
            entity_type="site",
            entity_id=site_id,
        )

    assignment = SiteAssignment(
        site_id=site_id,
        operator_id=payload.operator_id,
        assigned_by=admin.id,
        is_active=True,
    )
    db.add(assignment)
    try:
        db.flush()  # get assignment.id before audit
        audit_service.log(
            db,
            actor_user_id=admin.id,
            action=audit_service.OPERATOR_ASSIGNED,
            entity_type="site_assignment",
            entity_id=assignment.id,
            description=f"Operator {operator.id} assigned to site {site_id}",
            metadata={
                "site_id": site_id,
                "operator_id": operator.id,
                "assignment_id": assignment.id,
            },
        )
        notification_service.notify(
            db,
            recipient_user_ids=[operator.id],
            event_type=notification_service.SITE_ASSIGNED,
            title=f"Assigned to {site.name}",
            message=f"You have been assigned to site {site.name}.",
            entity_type="site",
            entity_id=site.id,
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Site already has an active operator assignment",
        )
    db.refresh(assignment)
    return assignment


@router.get("/sites/{site_id}/assignments", response_model=list[AssignmentOut])
def list_assignments(
    site_id: int,
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    _ = _admin
    site = db.get(Site, site_id)
    if site is None:
        raise HTTPException(status_code=404, detail="Site not found")

    return (
        db.query(SiteAssignment)
        .filter(SiteAssignment.site_id == site_id)
        .order_by(SiteAssignment.assigned_at)
        .all()
    )


@router.post("/sites/{site_id}/assignments/{assignment_id}/end", response_model=AssignmentOut)
def end_assignment(
    site_id: int,
    assignment_id: int,
    admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    assignment = db.get(SiteAssignment, assignment_id)
    if assignment is None or assignment.site_id != site_id:
        raise HTTPException(status_code=404, detail="Assignment not found")
    if not assignment.is_active:
        raise HTTPException(status_code=400, detail="Assignment is already ended")

    assignment.is_active = False
    assignment.ended_at = datetime.now(timezone.utc)
    audit_service.log(
        db,
        actor_user_id=admin.id,
        action=audit_service.ASSIGNMENT_ENDED,
        entity_type="site_assignment",
        entity_id=assignment.id,
        description=f"Assignment {assignment.id} ended (site {site_id}, operator {assignment.operator_id})",
        metadata={
            "site_id": site_id,
            "operator_id": assignment.operator_id,
            "assignment_id": assignment.id,
            "ended_at": assignment.ended_at.isoformat(),
        },
    )
    notification_service.notify(
        db,
        recipient_user_ids=[assignment.operator_id],
        event_type=notification_service.ASSIGNMENT_ENDED,
        title="Site assignment ended",
        message=f"Your assignment to site #{site_id} has ended.",
        entity_type="site",
        entity_id=site_id,
    )
    db.commit()
    db.refresh(assignment)
    return assignment


# ── Deactivation / reactivation (task 2.3) ────────────────────────────────────

@router.patch("/users/{user_id}/deactivate", response_model=UserOut)
def deactivate_user(
    user_id: int,
    admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    """
    Admin-only. Transactional deactivation via lifecycle service:
    is_active=False, ALL active assignments ended, audit USER_DEACTIVATED,
    single commit. 404 unknown user; 400 for already-inactive target,
    self-deactivation, or another ADMIN target (documented choice:
    state-machine guards on the target, caller is already authorized).
    """
    return lifecycle.deactivate_user(db, user_id=user_id, admin=admin)


@router.patch("/users/{user_id}/reactivate", response_model=UserOut)
def reactivate_user(
    user_id: int,
    admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    """
    Admin-only. Sets is_active=True and audits USER_REACTIVATED.
    Assignments are NEVER restored: ended assignment rows stay ended
    even when their site currently has no active operator — the Admin
    must create a new assignment explicitly.
    """
    return lifecycle.reactivate_user(db, user_id=user_id, admin=admin)


# ── User detail + global assignment history (task 3.2) ────────────────────────

@router.get("/users/{user_id}", response_model=UserDetailOut)
def get_user_detail(
    user_id: int,
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    """
    Admin-only user detail: profile plus assignment splits.
    - current_assignments: only is_active=True rows.
    - assignment_history: ALL rows (active and ended), assigned_at desc.
    """
    _ = _admin
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    all_assignments = (
        db.query(SiteAssignment)
        .filter(SiteAssignment.operator_id == user_id)
        .order_by(SiteAssignment.assigned_at.desc())
        .all()
    )

    current = _enrich_assignments([a for a in all_assignments if a.is_active], db)
    history = _enrich_assignments(all_assignments, db)

    return UserDetailOut(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        role=user.role.value if hasattr(user.role, "value") else user.role,
        is_active=user.is_active,
        created_at=user.created_at,
        current_assignments=current,
        assignment_history=history,
    )


@router.get("/assignments", response_model=PaginatedResponse[AssignmentOut])
def list_all_assignments(
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
    page_params: Annotated[PageParams, Depends(get_page_params)],
    sort: Annotated[SortSpec, Depends(_get_sort_spec)],
    site_id: int | None = Query(None, description="Filter by site"),
    operator_id: int | None = Query(None, description="Filter by operator"),
    is_active: bool | None = Query(None, description="Filter active (true) / ended (false) / all (omitted)"),
    date_from: date | None = Query(None, description="assigned_at >= date (UTC)"),
    date_to: date | None = Query(None, description="assigned_at <= date (UTC)"),
):
    """
    Admin-only paginated global assignment history across all sites.
    Filters: site_id, operator_id, is_active, date_from/date_to on assigned_at.
    Sort allowlist: assigned_at, ended_at, is_active, site_id, operator_id
    (primary key id as deterministic secondary order).
    """
    _ = _admin
    stmt = select(SiteAssignment)

    conditions = []
    if site_id is not None:
        conditions.append(SiteAssignment.site_id == site_id)
    if operator_id is not None:
        conditions.append(SiteAssignment.operator_id == operator_id)
    if is_active is not None:
        conditions.append(SiteAssignment.is_active.is_(is_active))
    if date_from is not None:
        conditions.append(
            SiteAssignment.assigned_at
            >= datetime.combine(date_from, time.min, tzinfo=timezone.utc)
        )
    if date_to is not None:
        conditions.append(
            SiteAssignment.assigned_at
            <= datetime.combine(date_to, time.max, tzinfo=timezone.utc)
        )
    if conditions:
        stmt = stmt.where(and_(*conditions))

    result = paginate(
        stmt,
        page=page_params.page,
        page_size=page_params.page_size,
        sort=sort,
        allowlist=ASSIGNMENT_SORT_ALLOWLIST,
        session=db,
    )
    result["items"] = _enrich_assignments(result["items"], db)
    return result

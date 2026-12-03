from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.session import get_db
from app.dependencies import AdminUser
from app.models import Site, SiteAssignment, User, UserRole
from app.schemas.users import AssignmentCreate, AssignmentOut, UserCreate, UserOut

router = APIRouter(prefix="/api/v1", tags=["Users"])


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
    db.commit()
    db.refresh(user)
    return user


@router.get("/users", response_model=list[UserOut])
def list_users(
    admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    return db.query(User).order_by(User.id).all()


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

    assignment = SiteAssignment(
        site_id=site_id,
        operator_id=payload.operator_id,
        assigned_by=admin.id,
        is_active=True,
    )
    db.add(assignment)
    try:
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
    admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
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
    db.commit()
    db.refresh(assignment)
    return assignment

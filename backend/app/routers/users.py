from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.session import get_db
from app.dependencies import AdminUser
from app.models import User, UserRole
from app.schemas.pagination import PaginatedResponse
from app.schemas.users import UserCreate, UserOut
from app.services import audit_service, lifecycle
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


def _get_sort_spec(
    sort: str | None = Query(None, description="Sort field alias"),
    order: str = Query("asc", pattern="^(asc|desc)$", description="Sort direction"),
) -> SortSpec:
    return SortSpec(sort=sort, order=order)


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
        role=UserRole.ADMIN,
    )
    db.add(user)
    db.flush()
    audit_service.log(
        db,
        actor_user_id=admin.id,
        action=audit_service.USER_CREATED,
        entity_type="user",
        entity_id=user.id,
        description=f"Administrator '{user.email}' created",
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
    search: str | None = Query(None, description="Filter by full_name or email"),
    is_active: bool | None = Query(None, description="Filter by is_active"),
):
    stmt = select(User).where(User.role == UserRole.ADMIN)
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
    if conditions:
        stmt = stmt.where(*conditions)

    return paginate(
        stmt,
        page=page_params.page,
        page_size=page_params.page_size,
        sort=sort,
        allowlist=USER_SORT_ALLOWLIST,
        session=db,
    )


@router.patch("/users/{user_id}/deactivate", response_model=UserOut)
def deactivate_user(
    user_id: int,
    admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    user = db.get(User, user_id)
    if user is None or user.role != UserRole.ADMIN:
        raise HTTPException(status_code=404, detail="Administrator not found")
    return lifecycle.deactivate_user(db, user_id=user_id, admin=admin)


@router.patch("/users/{user_id}/reactivate", response_model=UserOut)
def reactivate_user(
    user_id: int,
    admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    user = db.get(User, user_id)
    if user is None or user.role != UserRole.ADMIN:
        raise HTTPException(status_code=404, detail="Administrator not found")
    return lifecycle.reactivate_user(db, user_id=user_id, admin=admin)


@router.get("/users/{user_id}", response_model=UserOut)
def get_user_detail(
    user_id: int,
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    user = db.get(User, user_id)
    if user is None or user.role != UserRole.ADMIN:
        raise HTTPException(status_code=404, detail="Administrator not found")
    return user

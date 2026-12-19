from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies import AdminUser, CurrentUser
from app.models import SiteType
from app.schemas.sites import SiteTypeOut

router = APIRouter(prefix="/api/v1/site-types", tags=["Site Types"])


class SiteTypeCreate(BaseModel):
    name: str


@router.get("", response_model=list[SiteTypeOut])
def list_site_types(
    _current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    """List all active site types. Used to populate dropdowns."""
    _ = _current_user
    return (
        db.query(SiteType)
        .filter(SiteType.is_active.is_(True))
        .order_by(SiteType.id)
        .all()
    )


@router.post("", response_model=SiteTypeOut, status_code=status.HTTP_201_CREATED)
def create_site_type(
    payload: SiteTypeCreate,
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    """Create a new site type (admin only)."""
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Name must not be blank")
    existing = db.query(SiteType).filter(SiteType.name == name).first()
    if existing:
        raise HTTPException(status_code=409, detail="Site type with this name already exists")
    site_type = SiteType(name=name, is_active=True)
    db.add(site_type)
    db.commit()
    db.refresh(site_type)
    return site_type

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies import AdminUser, CurrentUser, check_site_access
from app.models import Site, SiteType
from app.schemas.sites import SiteCreate, SiteOut, SiteUpdate

router = APIRouter(prefix="/api/v1/sites", tags=["Sites"])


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
    )
    db.add(site)
    db.commit()
    db.refresh(site)
    return site


@router.get("", response_model=list[SiteOut])
def list_sites(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    from app.models import SiteAssignment, UserRole
    if current_user.role == UserRole.ADMIN:
        return db.query(Site).order_by(Site.id).all()

    # Operator: only active sites with an active assignment
    assigned = (
        db.query(Site)
        .join(SiteAssignment, SiteAssignment.site_id == Site.id)
        .filter(
            SiteAssignment.operator_id == current_user.id,
            SiteAssignment.is_active.is_(True),
            Site.is_active.is_(True),
        )
        .order_by(Site.id)
        .all()
    )
    return assigned


@router.get("/{site_id}", response_model=SiteOut)
def get_site(
    site: Annotated[Site, Depends(check_site_access)],
):
    return site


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

    if payload.site_type_id is not None:
        site_type = db.get(SiteType, payload.site_type_id)
        if site_type is None or not site_type.is_active:
            raise HTTPException(status_code=400, detail="Invalid or inactive site type")
        site.site_type_id = payload.site_type_id

    if payload.name is not None:
        site.name = payload.name
    if payload.address is not None:
        site.address = payload.address

    db.commit()
    db.refresh(site)
    return site


@router.patch("/{site_id}/deactivate", response_model=SiteOut)
def deactivate_site(
    site_id: int,
    admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    site = db.get(Site, site_id)
    if site is None:
        raise HTTPException(status_code=404, detail="Site not found")
    site.is_active = False
    db.commit()
    db.refresh(site)
    return site

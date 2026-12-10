from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies import CurrentUser
from app.models import SiteType
from app.schemas.sites import SiteTypeOut

router = APIRouter(prefix="/api/v1/site-types", tags=["Site Types"])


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

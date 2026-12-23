"""
Lifecycle transactions: site and administrator deactivation.

Every function owns a single database transaction: the status flip and
audit entry commit (or roll back) together.

Idempotency: deactivate_* functions reject an already-inactive target
with HTTP 400 instead of silently returning it, so the state machine
stays observable and duplicate audit entries never occur.
"""

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Site, User, UserRole
from app.services import audit_service


def deactivate_site(db: Session, *, site_id: int, admin: User) -> Site:
    """
    Deactivate a site — one transaction.

    Steps:
      1. SELECT the site FOR UPDATE (404 if missing, 400 if already inactive).
      2. Set is_active=False.
      3. Write a SITE_DEACTIVATED audit entry.
      4. Commit once; rollback on any error.
    """
    site = db.execute(
        select(Site).where(Site.id == site_id).with_for_update()
    ).scalar_one_or_none()

    if site is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Site not found")
    if not site.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Site is already inactive")

    savepoint = db.begin_nested()
    try:
        site.is_active = False
        audit_service.log(
            db,
            actor_user_id=admin.id,
            action=audit_service.SITE_DEACTIVATED,
            entity_type="site",
            entity_id=site.id,
            description=f"Site '{site.name}' ({site.site_code}) deactivated",
            metadata={"site_name": site.name, "site_code": site.site_code},
        )
        db.commit()
        db.refresh(site)
        return site
    except HTTPException:
        savepoint.rollback()
        raise
    except Exception:
        savepoint.rollback()
        raise


def deactivate_user(db: Session, *, user_id: int, admin: User) -> User:
    """
    Deactivate an administrator — one transaction.

    Steps:
      1. SELECT the user FOR UPDATE (404 if missing; 400 if already inactive,
         if the target is another ADMIN, or if the admin targets themselves).
      2. Set is_active=False.
      3. Write a USER_DEACTIVATED audit entry.
      4. Commit once; rollback on any error.
    """
    user = db.execute(
        select(User).where(User.id == user_id).with_for_update()
    ).scalar_one_or_none()

    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="User is already inactive")
    if user.id == admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Admin cannot deactivate their own account",
        )
    if user.role == UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot deactivate another admin account",
        )

    savepoint = db.begin_nested()
    try:
        user.is_active = False
        audit_service.log(
            db,
            actor_user_id=admin.id,
            action=audit_service.USER_DEACTIVATED,
            entity_type="user",
            entity_id=user.id,
            description=f"User '{user.email}' ({user.role.value}) deactivated",
            metadata={"email": user.email, "role": user.role.value},
        )
        db.commit()
        db.refresh(user)
        return user
    except HTTPException:
        savepoint.rollback()
        raise
    except Exception:
        savepoint.rollback()
        raise


def reactivate_user(db: Session, *, user_id: int, admin: User) -> User:
    """Reactivate an administrator and audit the change."""
    user = db.execute(
        select(User).where(User.id == user_id).with_for_update()
    ).scalar_one_or_none()

    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if user.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="User is already active")

    savepoint = db.begin_nested()
    try:
        user.is_active = True
        audit_service.log(
            db,
            actor_user_id=admin.id,
            action=audit_service.USER_REACTIVATED,
            entity_type="user",
            entity_id=user.id,
            description=f"User '{user.email}' ({user.role.value}) reactivated",
            metadata={"email": user.email, "role": user.role.value},
        )
        db.commit()
        db.refresh(user)
        return user
    except HTTPException:
        savepoint.rollback()
        raise
    except Exception:
        savepoint.rollback()
        raise

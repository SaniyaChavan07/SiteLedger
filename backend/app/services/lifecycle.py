""" 
Lifecycle transactions: site and administrator deactivation.

Every function here owns ONE database transaction: the status flip,
assignment endings and audit entries commit (or roll back) together.
Routers call these services instead of mutating state
inline, so a partially-applied deactivation can never be observed.

Design decision — idempotency: `deactivate_site` REJECTS an already
inactive site with HTTP 400 ("Site is already inactive") instead of
returning it unchanged. A silent no-op would let a caller believe a
re-activation/deactivation cycle happened; an explicit 400 makes the
state machine observable and prevents duplicate audit
side effects for the same logical action.
"""

from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Site, SiteAssignment, User, UserRole
from app.services import audit_service


def deactivate_site(db: Session, *, site_id: int, admin: User) -> Site:
    """
    Deactivate a site and end its active assignment — one transaction.

    Steps (all inside a single commit):
      1. SELECT the site FOR UPDATE (404 if missing, 400 if already inactive).
      2. End every active SiteAssignment for the site
         (is_active=False, ended_at=now UTC).
      3. Write an audit SITE_DEACTIVATED entry (entity: site) carrying
         the site name/code and the ended assignment ids.
      4. Commit once; rollback on any error.

    History (expenses, payments, approvals, attachments, assignment
    rows) is preserved automatically — nothing is ever deleted.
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
        now = datetime.now(timezone.utc)

        active_assignments = db.execute(
            select(SiteAssignment)
            .where(
                SiteAssignment.site_id == site_id,
                SiteAssignment.is_active.is_(True),
            )
            .with_for_update()
        ).scalars().all()

        ended_assignment_ids: list[int] = []
        for assignment in active_assignments:
            assignment.is_active = False
            assignment.ended_at = now
            ended_assignment_ids.append(assignment.id)

        site.is_active = False

        audit_service.log(
            db,
            actor_user_id=admin.id,
            action=audit_service.SITE_DEACTIVATED,
            entity_type="site",
            entity_id=site.id,
            description=f"Site '{site.name}' ({site.site_code}) deactivated",
            metadata={
                "site_name": site.name,
                "site_code": site.site_code,
                "ended_assignment_ids": ended_assignment_ids,
            },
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


# ── Administrator deactivation ────────────────────────────────────────────────
#
# Error-code choice (documented per task 2.3): 400 (not 403) for both
# refusal cases — deactivating another ADMIN and deactivating yourself.
# Rationale: the caller has ALREADY passed admin authorization (AdminUser
# dependency); these are state-machine guards on the TARGET, not a lack of
# caller privileges, so 400 "Bad Request / invalid target" is the accurate
# status. 403 would imply the caller's role is insufficient, which is false.
# Idempotency mirrors deactivate_site: an already-inactive target is a 400
# so the state machine stays observable and no duplicate audit entries occur.

def deactivate_user(db: Session, *, user_id: int, admin: User) -> User:
    """
    Deactivate an administrator — one transaction.

    Steps (all inside a single commit):
      1. SELECT the user FOR UPDATE (404 if missing; 400 if already
         inactive, if the target is another ADMIN, or if the admin is
         targeting themselves).
      2. Set is_active=False.
      3. Write an audit USER_DEACTIVATED entry (entity: user) carrying
         email and role — never a password hash or token.
      4. Commit once; rollback on any error.

    Historical rows (expenses, payments, approvals, attachments,
    ended assignments) are preserved — nothing is deleted.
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
        now = datetime.now(timezone.utc)

        user.is_active = False

        audit_service.log(
            db,
            actor_user_id=admin.id,
            action=audit_service.USER_DEACTIVATED,
            entity_type="user",
            entity_id=user.id,
            description=f"User '{user.email}' ({user.role.value}) deactivated",
            metadata={
                "email": user.email,
                "role": user.role.value,
            },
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
    """
    Reactivate an administrator and audit the change.
    """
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
            metadata={
                "email": user.email,
                "role": user.role.value,
            },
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

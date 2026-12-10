"""
Lifecycle transactions: site and operator deactivation.

Every function here owns ONE database transaction: the status flip,
assignment endings, audit entry, and notifications all commit (or roll
back) together. Routers call these services instead of mutating state
inline, so a partially-applied deactivation can never be observed.

Design decision — idempotency: `deactivate_site` REJECTS an already
inactive site with HTTP 400 ("Site is already inactive") instead of
returning it unchanged. A silent no-op would let a caller believe a
re-activation/deactivation cycle happened; an explicit 400 makes the
state machine observable and prevents duplicate audit/notification
side effects for the same logical action.
"""

from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Site, SiteAssignment, User, UserRole
from app.services import audit_service, notification_service


def deactivate_site(db: Session, *, site_id: int, admin: User) -> Site:
    """
    Deactivate a site and end its active assignment — one transaction.

    Steps (all inside a single commit):
      1. SELECT the site FOR UPDATE (404 if missing, 400 if already inactive).
      2. End every active SiteAssignment for the site
         (is_active=False, ended_at=now UTC).
      3. Write an audit SITE_DEACTIVATED entry (entity: site) carrying
         the site name/code and the ended assignment ids.
      4. Notify each affected operator (SITE_DEACTIVATED, entity: site).
      5. Commit once; rollback on any error.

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

        operator_ids: list[int] = []
        ended_assignment_ids: list[int] = []
        for assignment in active_assignments:
            assignment.is_active = False
            assignment.ended_at = now
            ended_assignment_ids.append(assignment.id)
            if assignment.operator_id not in operator_ids:
                operator_ids.append(assignment.operator_id)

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
        for assignment in active_assignments:
            notification_service.notify(
                db,
                recipient_user_ids=[assignment.operator_id],
                event_type=notification_service.ASSIGNMENT_ENDED,
                title="Site assignment ended",
                message="Your active site assignment has ended because your account was deactivated.",
                entity_type="site",
                entity_id=assignment.site_id,
            )

        if operator_ids:
            notification_service.notify(
                db,
                recipient_user_ids=operator_ids,
                event_type=notification_service.SITE_DEACTIVATED,
                title=f"Site {site.name} deactivated",
                message=(
                    f"Site '{site.name}' ({site.site_code}) has been deactivated "
                    "and your assignment to it has ended."
                ),
                entity_type="site",
                entity_id=site.id,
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


# ── User (operator) deactivation ─────────────────────────────────────────────
#
# Error-code choice (documented per task 2.3): 400 (not 403) for both
# refusal cases — deactivating another ADMIN and deactivating yourself.
# Rationale: the caller has ALREADY passed admin authorization (AdminUser
# dependency); these are state-machine guards on the TARGET, not a lack of
# caller privileges, so 400 "Bad Request / invalid target" is the accurate
# status. 403 would imply the caller's role is insufficient, which is false.
# Idempotency mirrors deactivate_site: an already-inactive target is a 400
# so the state machine stays observable and no duplicate audit/notifications
# are emitted for the same logical action.

def deactivate_user(db: Session, *, user_id: int, admin: User) -> User:
    """
    Deactivate a user and end all their active assignments — one transaction.

    Steps (all inside a single commit):
      1. SELECT the user FOR UPDATE (404 if missing; 400 if already
         inactive, if the target is another ADMIN, or if the admin is
         targeting themselves).
      2. Set is_active=False.
      3. End every active SiteAssignment where operator_id == user
         (is_active=False, ended_at=now UTC).
      4. Write an audit USER_DEACTIVATED entry (entity: user) carrying
         email, role, and the ended assignment ids — never a password
         hash or token.
      5. Commit once; rollback on any error.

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
    savepoint = db.begin_nested()
    try:
        now = datetime.now(timezone.utc)

        active_assignments = db.execute(
            select(SiteAssignment)
            .where(
                SiteAssignment.operator_id == user_id,
                SiteAssignment.is_active.is_(True),
            )
            .with_for_update()
        ).scalars().all()

        ended_assignment_ids: list[int] = []
        for assignment in active_assignments:
            assignment.is_active = False
            assignment.ended_at = now
            ended_assignment_ids.append(assignment.id)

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
                "ended_assignment_ids": ended_assignment_ids,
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
    Reactivate a user — one transaction, NO assignment restore.

    Sets is_active=True and audits USER_REACTIVATED. Assignment rows
    are deliberately left as they are (ended stays ended): reactivation
    NEVER restores a site assignment, even when the site currently has
    no active operator — an Admin must create a new assignment through
    the normal assignment flow.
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
                "assignments_restored": "none",  # explicit: none, ever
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

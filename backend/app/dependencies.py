"""
Reusable FastAPI dependencies for authentication and authorization.

Security model:
- Role is ALWAYS read from the database, never from the JWT claim.
- Site access for operators is checked against active (ended_at IS NULL)
  assignments only.
- Deactivated users are rejected even when their JWT is still valid.
- Admins can access all sites (including inactive) for historical records.
"""

from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Path, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import Expense, Site, SiteAssignment, User, UserRole

_bearer = HTTPBearer()


# ── Current user ──────────────────────────────────────────────────────────────

def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(_bearer)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    """Extract Bearer JWT → validate → load user from DB → check is_active."""
    credentials_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        user_id = decode_access_token(credentials.credentials)
    except jwt.PyJWTError:
        raise credentials_exc

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise credentials_exc
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


# ── Role guards ───────────────────────────────────────────────────────────────

def require_admin(current_user: CurrentUser) -> User:
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")
    return current_user


def require_operator(current_user: CurrentUser) -> User:
    if current_user.role != UserRole.SITE_OPERATOR:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Operator access required")
    return current_user


AdminUser = Annotated[User, Depends(require_admin)]
OperatorUser = Annotated[User, Depends(require_operator)]


# ── Site access ───────────────────────────────────────────────────────────────

def check_site_access(
    site_id: Annotated[int, Path()],
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> Site:
    """
    Admin: any site (active or inactive) — for historical records.
    Operator: only sites with an active (ended_at IS NULL) assignment.
    """
    site = db.get(Site, site_id)
    if site is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Site not found")

    if current_user.role == UserRole.ADMIN:
        return site

    # Operator path — must have an active assignment
    assignment = (
        db.query(SiteAssignment)
        .filter(
            SiteAssignment.site_id == site_id,
            SiteAssignment.operator_id == current_user.id,
            SiteAssignment.is_active.is_(True),
        )
        .first()
    )
    if assignment is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not assigned to this site")

    # Operators cannot access deactivated sites
    if not site.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Site is not active")

    return site


# ── Expense access ────────────────────────────────────────────────────────────

def check_expense_access(
    expense_id: Annotated[int, Path()],
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> Expense:
    """
    Admin: any expense.
    Operator: only expenses they created, on a currently assigned active site.
    """
    expense = db.get(Expense, expense_id)
    if expense is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense not found")

    if current_user.role == UserRole.ADMIN:
        return expense

    # Operator must own the expense
    if expense.created_by != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    # And must still have an active assignment to that site
    assignment = (
        db.query(SiteAssignment)
        .filter(
            SiteAssignment.site_id == expense.site_id,
            SiteAssignment.operator_id == current_user.id,
            SiteAssignment.is_active.is_(True),
        )
        .first()
    )
    if assignment is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not assigned to this site")

    return expense

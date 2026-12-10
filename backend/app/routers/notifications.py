"""
Notifications router — /api/v1/notifications.

Authorization: every query is ALWAYS scoped to current_user.id.
No notification is ever readable or mutable by another user.
"""

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import and_, select, update
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies import CurrentUser
from app.models.notification import Notification
from app.schemas.notifications import MarkAllReadOut, NotificationOut, UnreadCountOut
from app.schemas.pagination import PaginatedResponse
from app.services.pagination import (
    PageParams,
    SortSpec,
    get_page_params,
    paginate,
)

router = APIRouter(prefix="/api/v1/notifications", tags=["Notifications"])

NOTIFICATION_SORT_ALLOWLIST: dict = {
    "created_at": Notification.created_at,
    "event_type": Notification.event_type,
}


def _get_sort_spec(
    sort: str | None = Query(None, description="Sort field: created_at | event_type"),
    order: str = Query("desc", pattern="^(asc|desc)$", description="Sort direction"),
) -> SortSpec:
    return SortSpec(sort=sort, order=order)


@router.get("", response_model=PaginatedResponse[NotificationOut])
def list_notifications(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    page_params: Annotated[PageParams, Depends(get_page_params)],
    sort: Annotated[SortSpec, Depends(_get_sort_spec)],
    is_read: bool | None = Query(None, description="Filter by read status"),
    event_type: str | None = Query(None, description="Filter by event type"),
    date_from: datetime | None = Query(None, description="Filter: created_at >= date_from"),
    date_to: datetime | None = Query(None, description="Filter: created_at <= date_to"),
):
    """Return the calling user's own notifications with optional filters."""
    stmt = select(Notification).where(
        Notification.recipient_user_id == current_user.id
    )

    conditions = []
    if is_read is True:
        conditions.append(Notification.read_at.is_not(None))
    elif is_read is False:
        conditions.append(Notification.read_at.is_(None))
    if event_type is not None:
        conditions.append(Notification.event_type == event_type)
    if date_from is not None:
        conditions.append(Notification.created_at >= date_from)
    if date_to is not None:
        conditions.append(Notification.created_at <= date_to)
    if conditions:
        stmt = stmt.where(and_(*conditions))

    # Default sort: created_at desc — resolve via SortSpec; fall back to
    # explicit column when no sort param was supplied.
    if sort.sort is None:
        sort = SortSpec(sort="created_at", order=sort.order)

    return paginate(
        stmt,
        page=page_params.page,
        page_size=page_params.page_size,
        sort=sort,
        allowlist=NOTIFICATION_SORT_ALLOWLIST,
        session=db,
    )


@router.get("/unread-count", response_model=UnreadCountOut)
def unread_count(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    """Return the number of unread notifications for the calling user."""
    count = (
        db.query(Notification)
        .filter(
            Notification.recipient_user_id == current_user.id,
            Notification.read_at.is_(None),
        )
        .count()
    )
    return UnreadCountOut(count=count)


@router.post("/{notification_id}/read", response_model=NotificationOut)
def mark_one_read(
    notification_id: int,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    """Mark a single notification as read. 404 if not found or not owned by caller."""
    notification = (
        db.query(Notification)
        .filter(
            Notification.id == notification_id,
            Notification.recipient_user_id == current_user.id,
        )
        .first()
    )
    if notification is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")

    if notification.read_at is None:
        notification.read_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(notification)

    return notification


@router.post("/read-all", response_model=MarkAllReadOut)
def mark_all_read(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    """Mark all unread notifications for the calling user as read."""
    now = datetime.now(timezone.utc)
    result = db.execute(
        update(Notification)
        .where(
            Notification.recipient_user_id == current_user.id,
            Notification.read_at.is_(None),
        )
        .values(read_at=now)
    )
    db.commit()
    return MarkAllReadOut(updated_count=result.rowcount)

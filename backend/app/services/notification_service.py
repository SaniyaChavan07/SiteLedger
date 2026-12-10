"""
Notification service.

`notify()` adds Notification rows on the CALLER's session and never
commits, so notifications persist (or roll back) with the business
action that triggered them.

Privacy by construction: the operator payment helper takes NO payment
details (no amount, mode, reference, or ledger data) — only an expense
id/number — so the generic message is the only thing it can ever send.
"""

from typing import Any, Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Notification, User, UserRole

# ── Event-type constants ─────────────────────────────────────────────────────

EXPENSE_SUBMITTED = "EXPENSE_SUBMITTED"
EXPENSE_RESUBMITTED = "EXPENSE_RESUBMITTED"

SITE_ASSIGNED = "SITE_ASSIGNED"
ASSIGNMENT_ENDED = "ASSIGNMENT_ENDED"
SITE_DEACTIVATED = "SITE_DEACTIVATED"

EXPENSE_APPROVED = "EXPENSE_APPROVED"
EXPENSE_RETURNED = "EXPENSE_RETURNED"
EXPENSE_REJECTED = "EXPENSE_REJECTED"

PAYMENT_RECORDED = "PAYMENT_RECORDED"

USER_DEACTIVATED = "USER_DEACTIVATED"

# The ONLY payment-related message an operator may receive.
_OPERATOR_PAYMENT_GENERIC_MESSAGE = (
    "A payment update was recorded for your expense."
)


def notify(
    db: Session,
    *,
    recipient_user_ids: Iterable[int],
    event_type: str,
    title: str,
    message: str,
    entity_type: str | None = None,
    entity_id: Any | None = None,
) -> list[Notification]:
    """
    Add one Notification per recipient on the caller's session — NO commit.

    Deduplicates recipient ids to avoid twin rows when a caller passes
    the same user twice.
    """
    seen: set[int] = set()
    rows: list[Notification] = []
    for uid in recipient_user_ids:
        if uid in seen:
            continue
        seen.add(uid)
        rows.append(
            Notification(
                recipient_user_id=uid,
                event_type=event_type,
                title=title[:200],
                message=message,
                entity_type=entity_type,
                entity_id=entity_id,
            )
        )
    if rows:
        db.add_all(rows)
        db.flush()
    return rows


def notify_admins(
    db: Session,
    *,
    event_type: str,
    title: str,
    message: str,
    entity_type: str | None = None,
    entity_id: Any | None = None,
) -> list[Notification]:
    """
    Resolve every ACTIVE admin user and notify them — NO commit.

    Deactivated admins are skipped (they cannot log in, so notifying
    them is dead weight).
    """
    admin_ids = db.execute(
        select(User.id).where(
            User.role == UserRole.ADMIN,
            User.is_active.is_(True),
        )
    ).scalars().all()
    return notify(
        db,
        recipient_user_ids=admin_ids,
        event_type=event_type,
        title=title,
        message=message,
        entity_type=entity_type,
        entity_id=entity_id,
    )


def notify_operator_payment_generic(
    db: Session,
    operator_user_id: int,
    expense_id: Any,
    expense_number: str,
) -> Notification:
    """
    Notify an operator that a payment update happened — NO commit.

    Deliberately takes NO payment details (no amount, mode, reference,
    or ledger fields), so the generic message below is the ONLY text it
    can ever produce. `expense_id` / `expense_number` are used solely
    as the deep-link target and reference in the title.
    """
    notification = Notification(
        recipient_user_id=operator_user_id,
        event_type=PAYMENT_RECORDED,
        title=f"Payment update for {expense_number}",
        message=_OPERATOR_PAYMENT_GENERIC_MESSAGE,
        entity_type="expense",
        entity_id=expense_id,
    )
    db.add(notification)
    db.flush()
    return notification

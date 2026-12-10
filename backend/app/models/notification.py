from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

if TYPE_CHECKING:
    from app.models.user import User


class Notification(Base):
    """
    Per-user notification created by business transactions.

    Business rules:
    - recipient_user_id is the only recipient; the row is never visible
      to anyone else (recipient-only authorization on all endpoints).
    - read_at stays NULL until the recipient marks it read.
    - entity_type/entity_id are optional deep-link targets.
    - No sensitive content (payment amounts, credentials) is stored;
      operator payment notifications use a generic message only.
    """

    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True)

    recipient_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    event_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    entity_type: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        default=None,
    )
    entity_id: Mapped[int | None] = mapped_column(nullable=True, default=None)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True,
    )
    read_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
    )

    # ── Relationships (one-directional; no change to the User model) ──────────
    recipient: Mapped["User"] = relationship(
        foreign_keys=[recipient_user_id],
    )

    # ── Constraints ───────────────────────────────────────────────────────────
    __table_args__ = (
        Index(
            "ix_notifications_recipient_read",
            "recipient_user_id",
            "read_at",
        ),
    )

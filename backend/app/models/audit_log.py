from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, JSON, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

if TYPE_CHECKING:
    from app.models.user import User


class AuditLog(Base):
    """
    Append-only audit trail of business actions.

    Business rules:
    - Rows are never updated or deleted; no update/delete endpoints exist.
    - actor_user_id records who performed the action (RESTRICT so the
      actor can never be removed while audit history references them).
    - metadata_json holds only safe context: IDs, names, statuses.
      No passwords, tokens, invoice bytes, or payment credentials.
    """

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True)

    actor_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    action: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
    )  # e.g. SITE_DEACTIVATED, EXPENSE_APPROVED
    entity_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )
    entity_id: Mapped[int] = mapped_column(nullable=False)
    description: Mapped[str] = mapped_column(String(500), nullable=False)
    metadata_json: Mapped[dict | None] = mapped_column(
        JSON,
        nullable=True,
        default=None,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        # indexed via Index("ix_audit_logs_created_at", ...) in __table_args__
    )

    # ── Relationships (one-directional; no change to the User model) ──────────
    actor: Mapped["User"] = relationship(
        foreign_keys=[actor_user_id],
    )

    # ── Constraints ───────────────────────────────────────────────────────────
    __table_args__ = (
        Index(
            "ix_audit_logs_entity_type_entity_id",
            "entity_type",
            "entity_id",
        ),
        Index("ix_audit_logs_created_at", "created_at"),
    )

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

if TYPE_CHECKING:
    from app.models.site import Site
    from app.models.user import User


class SiteAssignment(Base):
    """
    Records which operator is or was assigned to a site.

    Business rules:
    - is_active=True / ended_at IS NULL  → currently active assignment.
    - A site can have at most ONE active assignment at a time.
      Enforced by the partial unique index on (site_id) WHERE is_active.
    - One operator can hold active assignments on multiple sites.
    - Rows are never deleted; history is preserved permanently.
    - assigned_by records which admin created the assignment.
    """

    __tablename__ = "site_assignments"

    id: Mapped[int] = mapped_column(primary_key=True)

    site_id: Mapped[int] = mapped_column(
        ForeignKey("sites.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    operator_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    assigned_by: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        index=True,
    )

    # ── Relationships ─────────────────────────────────────────────────────────
    site: Mapped["Site"] = relationship(back_populates="assignments")
    operator: Mapped["User"] = relationship(
        back_populates="site_assignments",
        foreign_keys=[operator_id],
    )
    assigning_admin: Mapped["User"] = relationship(
        back_populates="assignments_made",
        foreign_keys=[assigned_by],
    )

    # ── Constraints ───────────────────────────────────────────────────────────
    __table_args__ = (
        # Partial unique index: only one active assignment per site.
        # Ended assignments (is_active=False) are excluded so history
        # rows never conflict.
        Index(
            "uq_site_assignments_active_site",
            "site_id",
            unique=True,
            postgresql_where="is_active = true",
        ),
    )

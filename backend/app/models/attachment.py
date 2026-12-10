from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

if TYPE_CHECKING:
    from app.models.expense import Expense
    from app.models.payment import Payment
    from app.models.user import User


class Attachment(Base):
    """
    Metadata for a private file attached to an expense or payment proof.

    Rules:
    - The actual file is stored in private local/object storage.
    - storage_filename is a UUID-based generated name — never the
      original filename — to prevent path traversal and collisions.
    - original_filename is stored for display purposes only.
    - Files are never served from a public URL; every download goes
      through an authorized API endpoint that verifies expense access.
    - payment_id is nullable: set only when this file is a payment proof.
    """

    __tablename__ = "attachments"

    id: Mapped[int] = mapped_column(primary_key=True)

    expense_id: Mapped[int] = mapped_column(
        ForeignKey("expenses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    uploaded_by: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    # Nullable: set only when this attachment is a payment proof document.
    payment_id: Mapped[int | None] = mapped_column(
        ForeignKey("payments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_filename: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    mime_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    file_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)

    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    expense: Mapped["Expense"] = relationship(back_populates="attachments")
    uploader: Mapped["User"] = relationship(foreign_keys=[uploaded_by])
    payment: Mapped["Payment | None"] = relationship(
        back_populates="proof_attachments",
        foreign_keys=[payment_id],
    )

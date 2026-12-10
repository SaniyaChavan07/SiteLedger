import enum
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

if TYPE_CHECKING:
    from app.models.expense import Expense
    from app.models.user import User


class ApprovalDecision(str, enum.Enum):
    APPROVED = "APPROVED"
    RETURNED = "RETURNED"
    REJECTED = "REJECTED"


class PaymentMode(str, enum.Enum):
    CASH = "CASH"
    BANK_TRANSFER = "BANK_TRANSFER"
    CHEQUE = "CHEQUE"
    UPI = "UPI"
    OTHER = "OTHER"


class ExpenseApprovalEvent(Base):
    """
    Append-only log of every admin decision on an expense.

    Rules:
    - Rows are never updated or deleted.
    - reason is mandatory for RETURNED and REJECTED decisions.
    - At approval time the admin may optionally record the payment
      mode and upload a payment proof attachment.
    - payment_amount here records what was paid at approval time
      (if any); ongoing partial payments are tracked in Payment.
    """

    __tablename__ = "expense_approval_events"

    id: Mapped[int] = mapped_column(primary_key=True)

    expense_id: Mapped[int] = mapped_column(
        ForeignKey("expenses.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    admin_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    decision: Mapped[ApprovalDecision] = mapped_column(
        Enum(ApprovalDecision, name="approvaldecision", create_type=True),
        nullable=False,
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Optional payment info recorded at approval time.
    payment_mode: Mapped[PaymentMode | None] = mapped_column(
        Enum(PaymentMode, name="paymentmode", create_type=True),
        nullable=True,
    )
    payment_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(14, 2), nullable=True
    )
    # Filename of the optional payment proof stored in private storage.
    payment_proof_filename: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    expense: Mapped["Expense"] = relationship(back_populates="approval_events")
    admin: Mapped["User"] = relationship(
        back_populates="approval_events",
        foreign_keys=[admin_id],
    )

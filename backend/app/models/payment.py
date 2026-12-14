from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Date, DateTime, Enum, ForeignKey, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.expense_approval_event import PaymentMode

if TYPE_CHECKING:
    from app.models.attachment import Attachment
    from app.models.expense import Expense
    from app.models.user import User


class Payment(Base):
    """
    Records a single payment transaction against an approved or recorded expense.

    Rules:
    - Only APPROVED expenses can receive payments.
    - Multiple partial payments are supported.
    - Payment status (NOT_PAID / PARTIALLY_PAID / PAID) is derived at
      query time: SUM(amount) vs expense.total_amount.
      It is NOT stored here to prevent conflicts with actual records.
    - recorded_by is always set from the authenticated admin JWT,
      never from browser input.
    - amount must be > 0 and must not exceed the outstanding balance
      (enforced in the service layer, not the DB constraint).
    """

    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(primary_key=True)

    expense_id: Mapped[int] = mapped_column(
        ForeignKey("expenses.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    recorded_by: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    payment_date: Mapped[date] = mapped_column(Date, nullable=False)
    payment_mode: Mapped[PaymentMode] = mapped_column(
        # Reuse the enum type already created by ExpenseApprovalEvent.
        # create_type=False tells SQLAlchemy the type exists in the DB.
        Enum(PaymentMode, name="paymentmode", create_type=False),
        nullable=False,
    )
    reference_number: Mapped[str | None] = mapped_column(String(150), nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    expense: Mapped["Expense"] = relationship(back_populates="payments")
    recorded_by_user: Mapped["User"] = relationship(
        back_populates="recorded_payments",
        foreign_keys=[recorded_by],
    )
    proof_attachments: Mapped[list["Attachment"]] = relationship(
        back_populates="payment",
        foreign_keys="Attachment.payment_id",
    )

    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_payments_amount_positive"),
    )

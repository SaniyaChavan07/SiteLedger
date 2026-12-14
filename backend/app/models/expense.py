import enum
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

if TYPE_CHECKING:
    from app.models.attachment import Attachment
    from app.models.contract import Contract
    from app.models.expense_approval_event import ExpenseApprovalEvent
    from app.models.expense_category import ExpenseCategory
    from app.models.expense_item import ExpenseItem
    from app.models.payment import Payment
    from app.models.site import Site
    from app.models.supplier import Supplier
    from app.models.user import User


class ApprovalStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    RETURNED = "RETURNED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    RECORDED = "RECORDED"


class Expense(Base):
    """
    Central expense record submitted by a site operator.

    Financial rules:
    - subtotal and total_amount are always calculated by the backend service.
    - Never trust browser-provided totals.
    - All monetary columns use Numeric(14, 2) — never float.
    - Payment status is derived at query time from Payment records;
      it is NOT stored here to avoid conflicts with actual payments.
    """

    __tablename__ = "expenses"

    id: Mapped[int] = mapped_column(primary_key=True)

    # ── References ────────────────────────────────────────────────────────────
    site_id: Mapped[int] = mapped_column(
        ForeignKey("sites.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    supplier_id: Mapped[int] = mapped_column(
        ForeignKey("suppliers.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    category_id: Mapped[int] = mapped_column(
        ForeignKey("expense_categories.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    contract_id: Mapped[int | None] = mapped_column(
        ForeignKey("contracts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_by: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    # ── Identity ──────────────────────────────────────────────────────────────
    expense_number: Mapped[str] = mapped_column(
        String(50), unique=True, nullable=False, index=True
    )
    supplier_invoice_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    recipient_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    recipient_address: Mapped[str | None] = mapped_column(Text, nullable=True)
    recipient_gstin: Mapped[str | None] = mapped_column(String(20), nullable=True)
    invoice_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── Financials (backend-calculated, never from browser) ───────────────────
    subtotal: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00")
    )
    additional_charges: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00")
    )
    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00")
    )

    # ── Approval ──────────────────────────────────────────────────────────────
    approval_status: Mapped[ApprovalStatus] = mapped_column(
        Enum(ApprovalStatus, name="approvalstatus", create_type=True),
        nullable=False,
        default=ApprovalStatus.DRAFT,
        index=True,
    )

    # ── Timestamps ────────────────────────────────────────────────────────────
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
    submitted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # ── Relationships ─────────────────────────────────────────────────────────
    site: Mapped["Site"] = relationship(back_populates="expenses")
    supplier: Mapped["Supplier"] = relationship(back_populates="expenses")
    category: Mapped["ExpenseCategory"] = relationship(back_populates="expenses")
    contract: Mapped["Contract | None"] = relationship(back_populates="expenses")
    created_by_user: Mapped["User"] = relationship(
        back_populates="created_expenses",
        foreign_keys=[created_by],
    )
    items: Mapped[list["ExpenseItem"]] = relationship(
        back_populates="expense",
        cascade="all, delete-orphan",
    )
    approval_events: Mapped[list["ExpenseApprovalEvent"]] = relationship(
        back_populates="expense",
        order_by="ExpenseApprovalEvent.created_at",
    )
    payments: Mapped[list["Payment"]] = relationship(back_populates="expense")
    attachments: Mapped[list["Attachment"]] = relationship(
        back_populates="expense",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        CheckConstraint("subtotal >= 0", name="ck_expenses_subtotal_non_negative"),
        CheckConstraint(
            "additional_charges >= 0",
            name="ck_expenses_additional_charges_non_negative",
        ),
        CheckConstraint(
            "total_amount >= 0", name="ck_expenses_total_amount_non_negative"
        ),
    )

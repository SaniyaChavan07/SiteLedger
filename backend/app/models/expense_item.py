from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

if TYPE_CHECKING:
    from app.models.expense import Expense


class ExpenseItem(Base):
    """
    A single line item within an expense.

    Financial rule:
    - line_total = quantity * unit_price, always calculated by the backend.
    - Uses Numeric(14, 2) for prices and Numeric(10, 3) for quantities
      to support fractional units (e.g. 2.5 MT of steel).
    """

    __tablename__ = "expense_items"

    id: Mapped[int] = mapped_column(primary_key=True)

    expense_id: Mapped[int] = mapped_column(
        ForeignKey("expenses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # Snapshots — copied at creation time, never updated from catalogue.
    item_name: Mapped[str] = mapped_column(String(200), nullable=False)
    unit: Mapped[str] = mapped_column(String(50), nullable=False)

    quantity: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    line_total: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)

    expense: Mapped["Expense"] = relationship(back_populates="items")
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_expense_items_quantity_positive"),
        CheckConstraint("unit_price >= 0", name="ck_expense_items_unit_price_non_negative"),
        CheckConstraint("line_total >= 0", name="ck_expense_items_line_total_non_negative"),
    )

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

if TYPE_CHECKING:
    from app.models.expense_category import ExpenseCategory
    from app.models.expense_item import ExpenseItem


class Material(Base):
    """
    Reference catalogue of materials/services.

    When an operator selects a material, its name and unit are
    copied as snapshots into ExpenseItem — so catalogue changes
    never alter historical expense records.
    """

    __tablename__ = "materials"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    unit: Mapped[str] = mapped_column(String(50), nullable=False)
    category_id: Mapped[int] = mapped_column(
        ForeignKey("expense_categories.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    category: Mapped["ExpenseCategory"] = relationship(back_populates="materials")
    expense_items: Mapped[list["ExpenseItem"]] = relationship(back_populates="material")

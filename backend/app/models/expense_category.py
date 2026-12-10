from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

if TYPE_CHECKING:
    from app.models.expense import Expense
    from app.models.material import Material
    from app.models.site_type import SiteType


class ExpenseCategory(Base):
    """
    An expense category.

    - site_type_id IS NULL  → shared across all site types.
    - site_type_id IS NOT NULL → specific to that site type only.

    The unique constraint prevents duplicate category names within
    the same site-type scope (including the global NULL scope).
    """

    __tablename__ = "expense_categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    site_type_id: Mapped[int | None] = mapped_column(
        ForeignKey("site_types.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    site_type: Mapped["SiteType | None"] = relationship(back_populates="categories")
    materials: Mapped[list["Material"]] = relationship(back_populates="category")
    expenses: Mapped[list["Expense"]] = relationship(back_populates="category")

    __table_args__ = (
        UniqueConstraint("name", "site_type_id", name="uq_expense_category_name_site_type"),
    )

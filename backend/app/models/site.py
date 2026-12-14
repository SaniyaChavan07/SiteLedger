from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

if TYPE_CHECKING:
    from app.models.budget import Budget
    from app.models.contract import Contract
    from app.models.expense import Expense
    from app.models.site_assignment import SiteAssignment
    from app.models.site_type import SiteType


class Site(Base):
    __tablename__ = "sites"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    site_code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    address: Mapped[str | None] = mapped_column(String(500), nullable=True)
    site_type_id: Mapped[int] = mapped_column(
        ForeignKey("site_types.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    budget: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    pin_code: Mapped[str | None] = mapped_column(String(10), nullable=True)
    client_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    expected_completion_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    site_type: Mapped["SiteType"] = relationship(back_populates="sites")

    assignments: Mapped[list["SiteAssignment"]] = relationship(
        back_populates="site",
        order_by="SiteAssignment.assigned_at",
    )
    expenses: Mapped[list["Expense"]] = relationship(back_populates="site")
    budgets: Mapped[list["Budget"]] = relationship(back_populates="site")
    contracts: Mapped[list["Contract"]] = relationship(back_populates="site")

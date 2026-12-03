from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, ForeignKey, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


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

    site_type: Mapped["SiteType"] = relationship(back_populates="sites")  # noqa: F821

    assignments: Mapped[list["SiteAssignment"]] = relationship(  # noqa: F821
        back_populates="site",
        order_by="SiteAssignment.assigned_at",
    )
    expenses: Mapped[list["Expense"]] = relationship(back_populates="site")  # noqa: F821
    budgets: Mapped[list["Budget"]] = relationship(back_populates="site")  # noqa: F821
    contracts: Mapped[list["Contract"]] = relationship(back_populates="site")  # noqa: F821

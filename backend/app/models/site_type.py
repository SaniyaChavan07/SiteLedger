from datetime import datetime

from sqlalchemy import Boolean, DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class SiteType(Base):
    __tablename__ = "site_types"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    # Forward reference — Site is defined in site.py
    sites: Mapped[list["Site"]] = relationship(back_populates="site_type")  # noqa: F821
    categories: Mapped[list["ExpenseCategory"]] = relationship(  # noqa: F821
        back_populates="site_type",
    )

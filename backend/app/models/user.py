import enum
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Enum, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

if TYPE_CHECKING:
    from app.models.expense import Expense
    from app.models.payment import Payment


class UserRole(str, enum.Enum):
    ADMIN = "ADMIN"
    SITE_OPERATOR = "SITE_OPERATOR"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="userrole", create_type=True),
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    recorded_payments: Mapped[list["Payment"]] = relationship(
        back_populates="recorded_by_user",
        foreign_keys="Payment.recorded_by",
    )
    created_expenses: Mapped[list["Expense"]] = relationship(
        back_populates="created_by_user",
        foreign_keys="Expense.created_by",
    )

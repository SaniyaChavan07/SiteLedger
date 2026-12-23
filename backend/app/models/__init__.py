# Import every model here so that:
#   1. All tables are registered on Base.metadata before Alembic inspects it.
#   2. SQLAlchemy relationship() forward references resolve correctly.
#   3. Any module that does `from app.models import User` works cleanly.
#
# Order matters for forward-reference resolution:
#   - Independent lookup tables first (User, SiteType).
#   - Tables with FKs to those next (Site, Supplier, ExpenseCategory).
#   - Junction / child tables last (Expense, ExpenseItem, Payment, etc.).

from app.models.user import User, UserRole  # noqa: F401
from app.models.site_type import SiteType  # noqa: F401
from app.models.site import Site  # noqa: F401
from app.models.supplier import Supplier  # noqa: F401
from app.models.expense_category import ExpenseCategory  # noqa: F401
from app.models.budget import Budget  # noqa: F401
from app.models.expense import Expense, ApprovalStatus  # noqa: F401
from app.models.expense_item import ExpenseItem  # noqa: F401
from app.models.payment import Payment, PaymentMode  # noqa: F401
from app.models.audit_log import AuditLog  # noqa: F401
from app.models.activity_log import ActivityLog  # noqa: F401

__all__ = [
    "User",
    "UserRole",
    "SiteType",
    "Site",
    "Supplier",
    "ExpenseCategory",
    "Budget",
    "Expense",
    "ApprovalStatus",
    "ExpenseItem",
    "PaymentMode",
    "Payment",
    "AuditLog",
    "ActivityLog",
]

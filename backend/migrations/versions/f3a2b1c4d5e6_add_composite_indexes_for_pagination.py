"""add_composite_indexes_for_pagination

Adds composite indexes to support the new paginated list endpoint query patterns.
All operations are purely additive (create_index only); no table or column changes.

Revision ID: f3a2b1c4d5e6
Revises: c8880c5abdee
Create Date: 2026-12-01 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'f3a2b1c4d5e6'
down_revision: Union[str, Sequence[str], None] = 'c8880c5abdee'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """
    Add composite indexes for the new paginated list query patterns.

    Existing single-column indexes already cover:
      expenses: ix_expenses_site_id, ix_expenses_created_by, ix_expenses_approval_status
      payments: ix_payments_expense_id
      site_assignments: ix_site_assignments_operator_id, ix_site_assignments_is_active

    New composite indexes below support the multi-column filter combinations
    that the pagination endpoints now issue.
    """
    # expenses(site_id, approval_status) — GET /expenses?site_id=&approval_status=
    op.create_index(
        'ix_expenses_site_id_approval_status',
        'expenses',
        ['site_id', 'approval_status'],
        unique=False,
    )

    # expenses(created_by, approval_status) — operator scope + status filter
    op.create_index(
        'ix_expenses_created_by_approval_status',
        'expenses',
        ['created_by', 'approval_status'],
        unique=False,
    )

    # payments(expense_id, payment_date) — per-expense payment list ordered by date
    op.create_index(
        'ix_payments_expense_id_payment_date',
        'payments',
        ['expense_id', 'payment_date'],
        unique=False,
    )

    # site_assignments(operator_id, is_active) — operator active-site lookup
    op.create_index(
        'ix_site_assignments_operator_id_is_active',
        'site_assignments',
        ['operator_id', 'is_active'],
        unique=False,
    )


def downgrade() -> None:
    """Drop composite indexes added in upgrade()."""
    op.drop_index('ix_site_assignments_operator_id_is_active', table_name='site_assignments')
    op.drop_index('ix_payments_expense_id_payment_date', table_name='payments')
    op.drop_index('ix_expenses_created_by_approval_status', table_name='expenses')
    op.drop_index('ix_expenses_site_id_approval_status', table_name='expenses')

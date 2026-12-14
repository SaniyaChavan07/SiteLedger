"""add_expense_recipient_fields

Adds recipient contact columns to the `expenses` table.
All new columns are nullable — no existing rows are affected.

Revision ID: c2d3e4f5a6b7
Revises: b1e2f3a4c5d6
Create Date: 2026-12-02 00:01:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c2d3e4f5a6b7'
down_revision: Union[str, Sequence[str], None] = 'b1e2f3a4c5d6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('expenses', sa.Column('recipient_name', sa.String(length=200), nullable=True))
    op.add_column('expenses', sa.Column('recipient_address', sa.Text(), nullable=True))
    op.add_column('expenses', sa.Column('recipient_gstin', sa.String(length=20), nullable=True))


def downgrade() -> None:
    op.drop_column('expenses', 'recipient_gstin')
    op.drop_column('expenses', 'recipient_address')
    op.drop_column('expenses', 'recipient_name')

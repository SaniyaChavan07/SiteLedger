"""add_site_extended_fields

Adds extended descriptive and scheduling columns to the `sites` table.
All new columns are nullable — no existing rows are affected.

Revision ID: b1e2f3a4c5d6
Revises: a3f1c9d2e7b4, f3a2b1c4d5e6
Create Date: 2026-12-02 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b1e2f3a4c5d6'
down_revision: Union[str, Sequence[str], None] = ('a3f1c9d2e7b4', 'f3a2b1c4d5e6')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('sites', sa.Column('description', sa.Text(), nullable=True))
    op.add_column('sites', sa.Column('city', sa.String(length=100), nullable=True))
    op.add_column('sites', sa.Column('state', sa.String(length=100), nullable=True))
    op.add_column('sites', sa.Column('pin_code', sa.String(length=10), nullable=True))
    op.add_column('sites', sa.Column('client_name', sa.String(length=200), nullable=True))
    op.add_column('sites', sa.Column('start_date', sa.Date(), nullable=True))
    op.add_column('sites', sa.Column('expected_completion_date', sa.Date(), nullable=True))


def downgrade() -> None:
    op.drop_column('sites', 'expected_completion_date')
    op.drop_column('sites', 'start_date')
    op.drop_column('sites', 'client_name')
    op.drop_column('sites', 'pin_code')
    op.drop_column('sites', 'state')
    op.drop_column('sites', 'city')
    op.drop_column('sites', 'description')

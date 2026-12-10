"""create audit_logs and notifications tables

Revision ID: a3f1c9d2e7b4
Revises: c8880c5abdee
Create Date: 2026-11-27 10:00:00.000000

Purely additive migration: creates only the new `audit_logs` and
`notifications` tables required by Phases 7-8. No existing table,
column, constraint, or index is modified or dropped.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a3f1c9d2e7b4'
down_revision: Union[str, Sequence[str], None] = 'c8880c5abdee'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── audit_logs ────────────────────────────────────────────────────────
    op.create_table(
        'audit_logs',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column(
            'actor_user_id',
            sa.Integer(),
            nullable=False,
        ),
        sa.Column('action', sa.String(length=100), nullable=False),
        sa.Column('entity_type', sa.String(length=50), nullable=False),
        sa.Column('entity_id', sa.Integer(), nullable=False),
        sa.Column('description', sa.String(length=500), nullable=False),
        sa.Column('metadata_json', sa.JSON(), nullable=True),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ['actor_user_id'],
            ['users.id'],
            ondelete='RESTRICT',
        ),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        'ix_audit_logs_actor_user_id', 'audit_logs', ['actor_user_id']
    )
    op.create_index('ix_audit_logs_action', 'audit_logs', ['action'])
    op.create_index('ix_audit_logs_entity_type', 'audit_logs', ['entity_type'])
    op.create_index(
        'ix_audit_logs_entity_type_entity_id',
        'audit_logs',
        ['entity_type', 'entity_id'],
    )
    op.create_index('ix_audit_logs_created_at', 'audit_logs', ['created_at'])

    # ── notifications ─────────────────────────────────────────────────────
    op.create_table(
        'notifications',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column(
            'recipient_user_id',
            sa.Integer(),
            nullable=False,
        ),
        sa.Column('event_type', sa.String(length=50), nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('message', sa.Text(), nullable=False),
        sa.Column('entity_type', sa.String(length=50), nullable=True),
        sa.Column('entity_id', sa.Integer(), nullable=True),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.Column('read_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ['recipient_user_id'],
            ['users.id'],
            ondelete='RESTRICT',
        ),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        'ix_notifications_recipient_user_id',
        'notifications',
        ['recipient_user_id'],
    )
    op.create_index(
        'ix_notifications_event_type', 'notifications', ['event_type']
    )
    op.create_index(
        'ix_notifications_created_at', 'notifications', ['created_at']
    )
    op.create_index(
        'ix_notifications_recipient_read',
        'notifications',
        ['recipient_user_id', 'read_at'],
    )


def downgrade() -> None:
    op.drop_index(
        'ix_notifications_recipient_read', table_name='notifications'
    )
    op.drop_index(
        'ix_notifications_created_at', table_name='notifications'
    )
    op.drop_index(
        'ix_notifications_event_type', table_name='notifications'
    )
    op.drop_index(
        'ix_notifications_recipient_user_id', table_name='notifications'
    )
    op.drop_table('notifications')

    op.drop_index('ix_audit_logs_created_at', table_name='audit_logs')
    op.drop_index(
        'ix_audit_logs_entity_type_entity_id', table_name='audit_logs'
    )
    op.drop_index('ix_audit_logs_entity_type', table_name='audit_logs')
    op.drop_index('ix_audit_logs_action', table_name='audit_logs')
    op.drop_index('ix_audit_logs_actor_user_id', table_name='audit_logs')
    op.drop_table('audit_logs')

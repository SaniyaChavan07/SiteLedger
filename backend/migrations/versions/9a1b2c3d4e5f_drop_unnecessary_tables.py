"""drop confirmed unnecessary tables

Revision ID: 9a1b2c3d4e5f
Revises: 2b2fbb09cb70
"""

from alembic import op
from sqlalchemy import inspect


revision = "9a1b2c3d4e5f"
down_revision = "2b2fbb09cb70"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    existing_tables = set(inspector.get_table_names())

    for table_name in ("attachments", "expense_approval_events"):
        if table_name in existing_tables:
            op.drop_table(table_name)

    def drop_foreign_key_and_column(
        table_name: str,
        column_name: str,
        index_name: str,
    ) -> None:
        if table_name not in inspector.get_table_names():
            return

        columns = {column["name"] for column in inspector.get_columns(table_name)}
        if column_name not in columns:
            return

        if index_name in {index["name"] for index in inspector.get_indexes(table_name)}:
            op.drop_index(index_name, table_name=table_name)

        for foreign_key in inspector.get_foreign_keys(table_name):
            if column_name in foreign_key["constrained_columns"] and foreign_key["name"]:
                op.drop_constraint(
                    foreign_key["name"],
                    table_name,
                    type_="foreignkey",
                )
                break

        op.drop_column(table_name, column_name)

    drop_foreign_key_and_column("expenses", "contract_id", "ix_expenses_contract_id")
    drop_foreign_key_and_column(
        "expense_items",
        "material_id",
        "ix_expense_items_material_id",
    )

    existing_tables = set(inspector.get_table_names())
    for table_name in ("materials", "contracts"):
        if table_name in existing_tables:
            op.drop_table(table_name)

    op.execute(
        "DO $$ BEGIN "
        "IF EXISTS (SELECT 1 FROM pg_type WHERE typname = 'approvaldecision') "
        "THEN DROP TYPE approvaldecision; END IF; "
        "END $$"
    )


def downgrade() -> None:
    raise RuntimeError("This destructive migration cannot be downgraded automatically")

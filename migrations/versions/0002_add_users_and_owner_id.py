"""add users table and conversation owner_id

Revision ID: 0002_add_users_and_owner_id
Revises: 0001_create_conversations
Create Date: 2026-12-30
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_add_users_and_owner_id"
down_revision: str | Sequence[str] | None = "0001_create_conversations"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False, unique=True),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("idx_users_email", "users", ["email"], unique=True)

    with op.batch_alter_table("conversations") as batch_op:
        batch_op.add_column(sa.Column("owner_id", sa.Uuid(), nullable=True))
        batch_op.create_foreign_key(
            "fk_conversations_owner_id_users",
            "users",
            ["owner_id"],
            ["id"],
            ondelete="CASCADE",
        )
        batch_op.create_index(
            "idx_conversations_owner_updated",
            ["owner_id", "updated_at"],
        )


def downgrade() -> None:
    with op.batch_alter_table("conversations") as batch_op:
        batch_op.drop_index("idx_conversations_owner_updated")
        batch_op.drop_constraint("fk_conversations_owner_id_users", type_="foreignkey")
        batch_op.drop_column("owner_id")

    op.drop_index("idx_users_email", table_name="users")
    op.drop_table("users")

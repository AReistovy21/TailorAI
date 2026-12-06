"""Harness plugins and their secrets (P12.2b).

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-06 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _stamps() -> list[sa.Column[sa.DateTime]]:
    return [
        sa.Column(
            name,
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        )
        for name in ("created_at", "updated_at")
    ]


def upgrade() -> None:
    op.create_table(
        "harness_plugins",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("plugin_id", sa.String(100), nullable=False),
        sa.Column("manifest", sa.JSON(), nullable=False),
        sa.Column("command", sa.JSON(), nullable=False),
        *_stamps(),
        sa.PrimaryKeyConstraint("id", name="harness_plugins_pkey"),
        sa.UniqueConstraint(
            "owner_id", "plugin_id", name="harness_plugins_owner_id_plugin_id_unique"
        ),
    )
    op.create_index("harness_plugins_owner_id_idx", "harness_plugins", ["owner_id"])
    op.create_table(
        "harness_plugin_secrets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("plugin_id", sa.String(100), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("ciphertext", sa.Text(), nullable=False),
        *_stamps(),
        sa.PrimaryKeyConstraint("id", name="harness_plugin_secrets_pkey"),
        sa.UniqueConstraint(
            "owner_id",
            "plugin_id",
            "name",
            name="harness_plugin_secrets_owner_id_plugin_id_name_unique",
        ),
        sa.ForeignKeyConstraint(
            ["owner_id", "plugin_id"],
            ["harness_plugins.owner_id", "harness_plugins.plugin_id"],
            name="harness_plugin_secrets_owner_id_fkey",
            ondelete="CASCADE",
        ),
    )


def downgrade() -> None:
    op.drop_table("harness_plugin_secrets")
    op.drop_table("harness_plugins")

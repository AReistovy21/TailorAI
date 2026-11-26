"""Artifacts table (P2.4).

Revision ID: 0001
Revises:
Create Date: 2026-11-25 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "artifacts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("source_model", sa.String(300), nullable=False),
        sa.Column("method", sa.String(50), nullable=False),
        sa.Column("format", sa.String(50), nullable=False),
        sa.Column("recipe_hash", sa.String(64), nullable=False),
        sa.Column("path", sa.String(500), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="artifacts_pkey"),
        sa.UniqueConstraint("owner_id", "sha256", name="artifacts_owner_id_unique"),
        sa.CheckConstraint("size_bytes >= 0", name="artifacts_size_non_negative_check"),
    )
    op.create_index("artifacts_owner_id_idx", "artifacts", ["owner_id"])
    op.create_index("artifacts_recipe_hash_idx", "artifacts", ["recipe_hash"])


def downgrade() -> None:
    op.drop_table("artifacts")

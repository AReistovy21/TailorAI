"""Imatrix cache table (P2.6b).

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-28 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "imatrix_cache",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("source_model", sa.String(300), nullable=False),
        sa.Column("dataset_hash", sa.String(64), nullable=False),
        sa.Column("source_fingerprint", sa.String(64), nullable=False),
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
        sa.CheckConstraint(
            "size_bytes >= 0", name="imatrix_cache_size_non_negative_check"
        ),
        sa.PrimaryKeyConstraint("id", name="imatrix_cache_pkey"),
        sa.UniqueConstraint(
            "source_model",
            "dataset_hash",
            "source_fingerprint",
            name="imatrix_cache_source_model_unique",
        ),
    )


def downgrade() -> None:
    op.drop_table("imatrix_cache")

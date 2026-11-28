"""Inference profiles table (P2.10b).

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-28 15:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "inference_profiles",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("engine", sa.String(100), nullable=False),
        sa.Column("kv_cache_type", sa.String(50), nullable=True),
        sa.Column(
            "cuda_graphs", sa.Boolean(), server_default=sa.false(), nullable=False
        ),
        sa.Column("context_size", sa.Integer(), nullable=True),
        sa.Column("temperature", sa.Float(), nullable=True),
        sa.Column("top_p", sa.Float(), nullable=True),
        sa.Column("top_k", sa.Integer(), nullable=True),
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
            "context_size >= 1", name="inference_profiles_context_size_positive_check"
        ),
        sa.CheckConstraint(
            "temperature >= 0 AND temperature <= 2",
            name="inference_profiles_temperature_range_check",
        ),
        sa.CheckConstraint(
            "top_p >= 0 AND top_p <= 1", name="inference_profiles_top_p_range_check"
        ),
        sa.CheckConstraint(
            "top_k >= 0", name="inference_profiles_top_k_non_negative_check"
        ),
        sa.PrimaryKeyConstraint("id", name="inference_profiles_pkey"),
        sa.UniqueConstraint(
            "owner_id", "name", name="inference_profiles_owner_name_key"
        ),
    )
    op.create_index(
        "ix_inference_profiles_owner_id", "inference_profiles", ["owner_id"]
    )


def downgrade() -> None:
    op.drop_table("inference_profiles")

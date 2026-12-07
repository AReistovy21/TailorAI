"""Remote machines (P11.1).

Revision ID: 0019
Revises: 0018
Create Date: 2026-12-07 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0019"
down_revision: str | None = "0018"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "remote_machines",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("hardware", sa.JSON(), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name="remote_machines_pkey"),
    )
    op.create_index("remote_machines_owner_id_idx", "remote_machines", ["owner_id"])
    op.create_index(
        "remote_machines_owner_name_key",
        "remote_machines",
        ["owner_id", sa.text("lower(name)")],
        unique=True,
    )
    op.create_index(
        "remote_machines_token_hash_key", "remote_machines", ["token_hash"], unique=True
    )


def downgrade() -> None:
    op.drop_table("remote_machines")

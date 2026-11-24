"""Download speed and time left on jobs (P1c.9a).

Revision ID: 0006
Revises: 0005
Create Date: 2026-11-23 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("jobs", sa.Column("bytes_per_second", sa.BigInteger()))
    op.add_column("jobs", sa.Column("eta_seconds", sa.BigInteger()))


def downgrade() -> None:
    op.drop_column("jobs", "eta_seconds")
    op.drop_column("jobs", "bytes_per_second")

"""Job log lines up to 16000 characters (P7.2): the column becomes TEXT.

The runner cuts a line at 16000 characters; the column itself has no limit.
Downgrade fails if a stored line is longer than 2000 characters.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-04 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column("job_logs", "line", type_=sa.Text(), existing_type=sa.String(2000))


def downgrade() -> None:
    op.alter_column("job_logs", "line", type_=sa.String(2000), existing_type=sa.Text())

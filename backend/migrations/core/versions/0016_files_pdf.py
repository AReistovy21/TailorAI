"""Files: pdf replaces pptx; extracted_text becomes doc_text.

Existing pptx rows are deleted (dev data only); their files stay on disk.

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-09 20:00:00.000000
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0016"
down_revision: str | None = "0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("DELETE FROM file_entries WHERE kind = 'pptx'")
    op.alter_column("file_entries", "extracted_text", new_column_name="doc_text")


def downgrade() -> None:
    # pdf rows cannot exist as pptx: they are deleted, their files stay on disk.
    op.execute("DELETE FROM file_entries WHERE kind = 'pdf'")
    op.alter_column("file_entries", "doc_text", new_column_name="extracted_text")

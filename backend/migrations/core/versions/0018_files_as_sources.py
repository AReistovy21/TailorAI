"""Files are the only source of notes: graph sources point to file ids.

Old notes become files.

The `notes` table is kept until the next release (no destructive drop here).
Existing graph rows keep their ids: a migrated note keeps its id as a file id.

Revision ID: 0018
Revises: 0017
Create Date: 2026-12-09 23:00:00.000000
"""

from collections.abc import Sequence

from alembic import op

from app.core.settings import data_dir_from_env
from app.files.migrate_notes import migrate

revision: str = "0018"
down_revision: str | None = "0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint(
        "graph_node_sources_note_id_fkey", "graph_node_sources", "foreignkey"
    )
    op.drop_constraint("graph_chains_note_id_fkey", "graph_chains", "foreignkey")
    migrate(op.get_bind(), data_dir_from_env())


def downgrade() -> None:
    # Graph rows of files that are not old notes cannot keep the foreign keys: the
    # graph is derived data and is rebuilt. The migrated files stay.
    for table in ("graph_chains", "graph_node_sources"):
        op.execute(f"DELETE FROM {table} WHERE note_id NOT IN (SELECT id FROM notes)")
    for table in ("graph_node_sources", "graph_chains"):
        op.create_foreign_key(
            f"{table}_note_id_fkey", table, "notes", ["note_id"], ["id"],
            ondelete="CASCADE",
        )  # fmt: skip

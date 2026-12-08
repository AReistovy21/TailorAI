"""Knowledge graph: nodes, sources, chains and premises.

Revision ID: 0014
Revises: 0012
Create Date: 2026-12-09 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0014"
down_revision: str | None = "0013"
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


def _fk(column: str, target: str, table: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        [column], [target], ondelete="CASCADE", name=f"{table}_{column}_fkey"
    )


def upgrade() -> None:
    op.create_table(
        "graph_nodes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        *_stamps(),
        _fk("user_id", "users.id", "graph_nodes"),
        sa.PrimaryKeyConstraint("id", name="graph_nodes_pkey"),
    )
    op.create_index("graph_nodes_user_idx", "graph_nodes", ["user_id"])
    op.create_table(
        "graph_node_sources",
        sa.Column("node_id", sa.Uuid(), nullable=False),
        sa.Column("note_id", sa.Uuid(), nullable=False),
        sa.Column("quote", sa.String(600), nullable=False),
        _fk("node_id", "graph_nodes.id", "graph_node_sources"),
        _fk("note_id", "notes.id", "graph_node_sources"),
        sa.PrimaryKeyConstraint("node_id", "note_id", name="graph_node_sources_pkey"),
    )
    op.create_table(
        "graph_chains",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("note_id", sa.Uuid(), nullable=False),
        sa.Column("conclusion_id", sa.Uuid(), nullable=False),
        sa.Column("justification", sa.String(600), nullable=False),
        *_stamps(),
        _fk("user_id", "users.id", "graph_chains"),
        _fk("note_id", "notes.id", "graph_chains"),
        _fk("conclusion_id", "graph_nodes.id", "graph_chains"),
        sa.PrimaryKeyConstraint("id", name="graph_chains_pkey"),
    )
    op.create_index("graph_chains_user_idx", "graph_chains", ["user_id"])
    op.create_table(
        "graph_chain_premises",
        sa.Column("chain_id", sa.Uuid(), nullable=False),
        sa.Column("node_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        _fk("chain_id", "graph_chains.id", "graph_chain_premises"),
        _fk("node_id", "graph_nodes.id", "graph_chain_premises"),
        sa.PrimaryKeyConstraint(
            "chain_id", "node_id", name="graph_chain_premises_pkey"
        ),
    )


def downgrade() -> None:
    op.drop_table("graph_chain_premises")
    op.drop_index("graph_chains_user_idx", table_name="graph_chains")
    op.drop_table("graph_chains")
    op.drop_table("graph_node_sources")
    op.drop_index("graph_nodes_user_idx", table_name="graph_nodes")
    op.drop_table("graph_nodes")

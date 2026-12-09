"""Knowledge graph of a user: propositions (nodes) and inferential chains."""

import uuid

from sqlalchemy import ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.core import CoreBase, Timestamps


class GraphNode(Timestamps, CoreBase):
    """One self-contained true claim."""

    __tablename__ = "graph_nodes"
    __table_args__ = (Index("graph_nodes_user_idx", "user_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    text: Mapped[str] = mapped_column(Text)


class GraphNodeSource(CoreBase):
    """A file a proposition comes from, with its supporting quote."""

    __tablename__ = "graph_node_sources"

    node_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("graph_nodes.id", ondelete="CASCADE"), primary_key=True
    )
    # A file id (md or pdf); no foreign key, so a deleted file keeps its rows
    # until the graph is rebuilt.
    note_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    quote: Mapped[str] = mapped_column(String(600), default="")


class GraphChain(Timestamps, CoreBase):
    """premises -> conclusion, with a one-line justification."""

    __tablename__ = "graph_chains"
    __table_args__ = (Index("graph_chains_user_idx", "user_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    # The file it was extracted from; a rebuild of that file replaces the chain.
    note_id: Mapped[uuid.UUID]
    conclusion_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("graph_nodes.id", ondelete="CASCADE")
    )
    justification: Mapped[str] = mapped_column(String(600), default="")


class GraphChainPremise(CoreBase):
    __tablename__ = "graph_chain_premises"

    chain_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("graph_chains.id", ondelete="CASCADE"), primary_key=True
    )
    node_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("graph_nodes.id", ondelete="CASCADE"), primary_key=True
    )
    position: Mapped[int] = mapped_column(Integer, default=0)

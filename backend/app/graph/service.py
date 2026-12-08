"""Graph storage of one user; every function takes the owner id."""

import uuid
from dataclasses import dataclass, field

from sqlalchemy import delete, exists, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.graph.models import GraphChain, GraphChainPremise, GraphNode, GraphNodeSource
from app.notes.models import Note


@dataclass(frozen=True)
class NoteText:
    id: uuid.UUID
    title: str
    body: str


@dataclass
class Item:
    """A proposition in memory; `sources` maps note id to supporting quote."""

    id: uuid.UUID
    text: str
    sources: dict[uuid.UUID, str] = field(default_factory=dict)


@dataclass
class ChainItem:
    note_id: uuid.UUID
    premises: list[uuid.UUID]
    conclusion: uuid.UUID
    justification: str


@dataclass(frozen=True)
class NodeView:
    id: uuid.UUID
    text: str
    quote: str
    note_ids: list[uuid.UUID]


@dataclass(frozen=True)
class ChainView:
    id: uuid.UUID
    premise_ids: list[uuid.UUID]
    conclusion_id: uuid.UUID
    justification: str


async def load_notes(
    session: AsyncSession, user_id: uuid.UUID, note_ids: list[uuid.UUID] | None
) -> list[NoteText]:
    """The user's notes (all, or the listed ones); an id that is not theirs is 404."""
    query = select(Note).where(Note.user_id == user_id).order_by(Note.created_at)
    if note_ids is not None:
        query = query.where(Note.id.in_(note_ids))
    notes = list(await session.scalars(query))
    if note_ids is not None and len(notes) != len(set(note_ids)):
        raise NotFoundError("note_not_found", "Note not found")
    return [NoteText(n.id, n.title, n.body) for n in notes]


async def load_pool(
    session: AsyncSession, user_id: uuid.UUID, rebuilt: list[uuid.UUID]
) -> list[Item]:
    """Nodes that keep a source outside the notes being rebuilt (they survive)."""
    rows = await session.execute(
        select(GraphNode, GraphNodeSource)
        .join(GraphNodeSource, GraphNodeSource.node_id == GraphNode.id)
        .where(GraphNode.user_id == user_id, GraphNodeSource.note_id.not_in(rebuilt))
        .order_by(GraphNode.created_at, GraphNode.id)
    )
    items: dict[uuid.UUID, Item] = {}
    for node, source in rows:
        item = items.setdefault(node.id, Item(node.id, node.text))
        item.sources[source.note_id] = source.quote
    return list(items.values())


async def apply_graph(
    session: AsyncSession,
    user_id: uuid.UUID,
    rebuilt: list[uuid.UUID],
    items: list[Item],
    chains: list[ChainItem],
) -> None:
    """Replace what the rebuilt notes produced, in one transaction."""
    await session.execute(
        delete(GraphChain).where(
            GraphChain.user_id == user_id, GraphChain.note_id.in_(rebuilt)
        )
    )
    await session.execute(
        delete(GraphNodeSource).where(
            GraphNodeSource.note_id.in_(rebuilt),
            GraphNodeSource.node_id.in_(
                select(GraphNode.id).where(GraphNode.user_id == user_id)
            ),
        )
    )
    # Nodes left without any source are gone; so are the chains that used them.
    orphans = select(GraphNode.id).where(
        GraphNode.user_id == user_id,
        ~exists().where(GraphNodeSource.node_id == GraphNode.id),
    )
    await session.execute(
        delete(GraphChain).where(
            GraphChain.id.in_(
                select(GraphChainPremise.chain_id).where(
                    GraphChainPremise.node_id.in_(orphans)
                )
            )
        )
    )
    await session.execute(delete(GraphNode).where(GraphNode.id.in_(orphans)))
    await session.flush()
    known = set(
        await session.scalars(select(GraphNode.id).where(GraphNode.user_id == user_id))
    )
    for item in items:
        if item.id not in known:
            session.add(GraphNode(id=item.id, user_id=user_id, text=item.text))
    await session.flush()
    sources = [
        {"node_id": i.id, "note_id": note_id, "quote": quote[:600]}
        for i in items
        for note_id, quote in i.sources.items()
    ]
    if sources:
        await session.execute(
            insert(GraphNodeSource).values(sources).on_conflict_do_nothing()
        )
    for chain in chains:
        row = GraphChain(
            user_id=user_id,
            note_id=chain.note_id,
            conclusion_id=chain.conclusion,
            justification=chain.justification[:600],
        )
        session.add(row)
        await session.flush()
        session.add_all(
            GraphChainPremise(chain_id=row.id, node_id=node_id, position=i)
            for i, node_id in enumerate(chain.premises)
        )
    await session.commit()


async def read_graph(
    session: AsyncSession, user_id: uuid.UUID
) -> tuple[list[NodeView], list[ChainView]]:
    nodes = await _nodes(session, user_id)
    ids = {n.id for n in nodes}
    chains = [
        c
        for c in await _chains(session, user_id)
        if c.conclusion_id in ids and set(c.premise_ids) <= ids
    ]
    return nodes, chains


async def _nodes(session: AsyncSession, user_id: uuid.UUID) -> list[NodeView]:
    rows = await session.execute(
        select(GraphNode, GraphNodeSource)
        .join(GraphNodeSource, GraphNodeSource.node_id == GraphNode.id)
        .where(GraphNode.user_id == user_id)
        .order_by(GraphNode.created_at, GraphNode.id, GraphNodeSource.note_id)
    )
    views: dict[uuid.UUID, NodeView] = {}
    for node, source in rows:
        view = views.setdefault(node.id, NodeView(node.id, node.text, source.quote, []))
        view.note_ids.append(source.note_id)
    return list(views.values())


async def _chains(session: AsyncSession, user_id: uuid.UUID) -> list[ChainView]:
    rows = await session.execute(
        select(GraphChain, GraphChainPremise.node_id)
        .join(GraphChainPremise, GraphChainPremise.chain_id == GraphChain.id)
        .where(GraphChain.user_id == user_id)
        .order_by(GraphChain.created_at, GraphChain.id, GraphChainPremise.position)
    )
    views: dict[uuid.UUID, ChainView] = {}
    for chain, node_id in rows:
        view = views.setdefault(
            chain.id,
            ChainView(chain.id, [], chain.conclusion_id, chain.justification),
        )
        view.premise_ids.append(node_id)
    return list(views.values())


async def get_node(
    session: AsyncSession, user_id: uuid.UUID, node_id: uuid.UUID
) -> tuple[NodeView, list[tuple[Note, str]], list[uuid.UUID]]:
    """The node, its sources (note, quote) and the chains it takes part in."""
    nodes, chains = await read_graph(session, user_id)
    node = next((n for n in nodes if n.id == node_id), None)
    if node is None:
        raise NotFoundError("node_not_found", "Node not found")
    quotes = {
        s.note_id: s.quote
        for s in await session.scalars(
            select(GraphNodeSource).where(GraphNodeSource.node_id == node_id)
        )
    }
    notes = await session.scalars(select(Note).where(Note.id.in_(list(quotes))))
    sources = [(n, quotes[n.id]) for n in notes]
    chain_ids = [
        c.id for c in chains if node_id == c.conclusion_id or node_id in c.premise_ids
    ]
    return node, sources, chain_ids


async def clear_graph(session: AsyncSession, user_id: uuid.UUID) -> None:
    await session.execute(delete(GraphChain).where(GraphChain.user_id == user_id))
    await session.execute(delete(GraphNode).where(GraphNode.user_id == user_id))
    await session.commit()

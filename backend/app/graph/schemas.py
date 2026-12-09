"""API shapes of the knowledge graph."""

import uuid

from pydantic import Field

from app.core.schemas import ApiModel


class BuildCreate(ApiModel):
    note_ids: list[uuid.UUID] | None = Field(default=None, max_length=500)


class NodeRead(ApiModel):
    id: uuid.UUID
    text: str
    quote: str
    note_ids: list[uuid.UUID]
    tags: list[str]


class SourceRead(ApiModel):
    note_id: uuid.UUID
    note_title: str
    quote: str


class ChainRead(ApiModel):
    id: uuid.UUID
    premise_ids: list[uuid.UUID]
    conclusion_id: uuid.UUID
    justification: str


class GraphRead(ApiModel):
    nodes: list[NodeRead]
    chains: list[ChainRead]


class NodeDetail(NodeRead):
    sources: list[SourceRead]
    chain_ids: list[uuid.UUID]

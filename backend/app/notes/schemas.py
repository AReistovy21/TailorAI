"""API shapes for user notes."""

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import ConfigDict, Field, StringConstraints, model_validator

from app.core.schemas import ApiModel

TitleStr = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]


class NoteSummary(ApiModel):
    """Note metadata returned in list responses."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    source_kind: str
    updated_at: datetime


class NoteRead(NoteSummary):
    """Full note representation including body and provenance."""

    body: str
    source_ref: str | None
    created_at: datetime


class NoteList(ApiModel):
    """Paged list of note summaries."""

    items: list[NoteSummary]
    total: int


class NoteCreate(ApiModel):
    """Body of POST /api/lab/notes."""

    title: TitleStr
    body: str = Field(default="", max_length=200_000)


class NoteUpdate(ApiModel):
    """Body of PUT /api/lab/notes/<id>."""

    title: TitleStr | None = None
    body: str | None = Field(default=None, max_length=200_000)

    @model_validator(mode="after")
    def _require_any_field(self) -> "NoteUpdate":
        if self.title is None and self.body is None:
            raise ValueError("At least one of title or body is required")
        return self

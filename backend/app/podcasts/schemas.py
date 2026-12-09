"""API shapes of the podcasts."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import ConfigDict, Field

from app.core.schemas import ApiModel, PageQuery

Style = Literal["lesson", "dialogue"]
Length = Literal["short", "medium", "long"]


class Segment(ApiModel):
    speaker: Literal["A", "B"]
    text: str


class GenerateBody(ApiModel):
    note_ids: list[uuid.UUID] = Field(min_length=1, max_length=10)
    style: Style
    length: Length
    area_folder_id: uuid.UUID | None = None
    language: Literal["it", "en"] | None = None


class PodcastPatch(ApiModel):
    title: str = Field(min_length=1, max_length=200)


class PodcastRead(ApiModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    style: str
    length: str
    language: str
    segments: list[Segment]
    area_folder_id: uuid.UUID | None
    segment_count: int
    created_at: datetime


class PodcastItem(ApiModel):
    id: uuid.UUID
    title: str
    style: str
    length: str
    area_folder_id: uuid.UUID | None
    segment_count: int
    created_at: datetime


class PodcastList(ApiModel):
    items: list[PodcastItem]
    total: int


class ListQuery(PageQuery):
    pass

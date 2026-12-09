"""API shapes of the tags."""

import uuid
from typing import Literal

from pydantic import Field

from app.core.schemas import ApiModel


class TagsBody(ApiModel):
    tags: list[str] = Field(max_length=12)


class FileTags(ApiModel):
    entry_id: uuid.UUID
    tags: list[str]


class TagItem(ApiModel):
    tag: str
    count: int
    source: Literal["user", "auto", "folder"]


class TagList(ApiModel):
    items: list[TagItem]

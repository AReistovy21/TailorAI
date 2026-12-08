"""API shapes of the tutor."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import ConfigDict, Field

from app.core.schemas import ApiModel


class ChatCreate(ApiModel):
    title: str = Field(default="", max_length=200)


class MessageCreate(ApiModel):
    content: str = Field(min_length=1, max_length=8000)


class ChatRead(ApiModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    created_at: datetime
    updated_at: datetime


class ChatList(ApiModel):
    items: list[ChatRead]
    total: int


class CitationRead(ApiModel):
    note_id: uuid.UUID
    title: str


class MessageRead(ApiModel):
    id: uuid.UUID
    role: Literal["user", "assistant"]
    content: str
    citations: list[CitationRead]
    created_at: datetime


class ChatDetail(ChatRead):
    messages: list[MessageRead]

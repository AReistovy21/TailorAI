"""API shapes of the study dashboard."""

import datetime as dt
import uuid
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from app.core.schemas import ApiModel

Title = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
]
Label = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]
Clock = Annotated[str, StringConstraints(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]
Kind = Literal["tutor", "exam", "manual"]


class NextExam(ApiModel):
    id: uuid.UUID
    title: str
    date: dt.date


class Area(ApiModel):
    folder_id: uuid.UUID
    name: str
    path: str
    program_file_id: uuid.UUID | None
    topics_total: int
    topics_done: int
    percent: int | None
    next_exam: NextExam | None
    last_studied_at: dt.datetime | None
    sessions7d: int = Field(alias="sessions7d")


class AreaList(ApiModel):
    items: list[Area]


class AreaCreate(ApiModel):
    folder_id: uuid.UUID


class AreaPatch(ApiModel):
    program_file_id: uuid.UUID | None


class ProgramItem(ApiModel):
    index: int
    text: str
    done: bool


class Program(ApiModel):
    file_id: uuid.UUID | None
    items: list[ProgramItem]
    percent: int | None
    needs_extraction: bool


class ItemDone(ApiModel):
    done: bool


class Event(ApiModel):
    id: uuid.UUID
    title: str
    date: dt.date
    time: str | None
    area_folder_id: uuid.UUID | None
    note: str | None
    google_event_id: str | None


class EventList(ApiModel):
    items: list[Event]


class EventCreate(ApiModel):
    title: Title
    date: dt.date
    time: Clock | None = None
    area_folder_id: uuid.UUID | None = None
    note: Annotated[str, Field(max_length=500)] | None = None


class EventPatch(ApiModel):
    """Only the fields sent change; null clears time, area and note."""

    title: Title | None = None
    date: dt.date | None = None
    time: Clock | None = None
    area_folder_id: uuid.UUID | None = None
    note: Annotated[str, Field(max_length=500)] | None = None


class RangeQuery(ApiModel):
    from_: dt.date | None = Field(default=None, alias="from")
    to: dt.date | None = None


class Session(ApiModel):
    id: uuid.UUID
    area_folder_id: uuid.UUID
    area_name: str
    kind: Kind
    ref_id: str | None
    label: str | None
    started_at: dt.datetime


class SessionList(ApiModel):
    items: list[Session]
    total: int


class SessionCreate(ApiModel):
    area_folder_id: uuid.UUID
    kind: Kind
    ref_id: Annotated[str, Field(max_length=100)] | None = None
    label: Label | None = None

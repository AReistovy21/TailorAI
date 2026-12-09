"""API shapes of the flashcards."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.core.schemas import ApiModel, PageQuery
from app.flashcards.scheduler import Grade


class FlashcardCreate(ApiModel):
    front: str = Field(min_length=1, max_length=500)
    back: str = Field(min_length=1, max_length=2000)
    area_folder_id: uuid.UUID | None = None


class FlashcardPatch(ApiModel):
    front: str | None = Field(default=None, min_length=1, max_length=500)
    back: str | None = Field(default=None, min_length=1, max_length=2000)


class ReviewBody(ApiModel):
    grade: Grade


class GenerateBody(ApiModel):
    note_ids: list[uuid.UUID] = Field(min_length=1, max_length=10)
    count: int = Field(default=10, ge=1, le=30)
    area_folder_id: uuid.UUID | None = None


class ListQuery(PageQuery):
    area_folder_id: uuid.UUID | None = None
    due: bool = False


class FlashcardRead(ApiModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    front: str
    back: str
    area_folder_id: uuid.UUID | None
    source_file_id: uuid.UUID | None
    due_at: datetime
    interval_days: int
    ease: float
    reps: int


class FlashcardList(ApiModel):
    items: list[FlashcardRead]
    total: int


class GenerateResult(ApiModel):
    created: int
    items: list[FlashcardRead]


class DeckSummary(ApiModel):
    area_folder_id: uuid.UUID | None
    total: int
    due: int


class DeckSummaryList(ApiModel):
    items: list[DeckSummary]


class GeneratedCard(BaseModel):
    front: str
    back: str


class GeneratedCards(BaseModel):
    cards: list[GeneratedCard]

"""API shapes of the study statistics."""

import uuid
from datetime import date
from typing import Literal

from pydantic import Field

from app.core.schemas import ApiModel
from app.flashcards.schemas import FlashcardRead


class StatsQuery(ApiModel):
    area_folder_id: uuid.UUID | None = None


class DayCount(ApiModel):
    date: date
    count: int


class Overview(ApiModel):
    total_cards: int
    due_now: int
    due_next7: list[DayCount]
    reviews_last30: list[DayCount]
    streak_days: int
    new_cards: int
    learning: int
    mature: int


class TopicStat(ApiModel):
    tag: str
    cards: int
    reviews: int
    accuracy: float
    low_data: bool
    overdue: int
    exam_avg: float | None = None


class ExamPoint(ApiModel):
    exam_id: uuid.UUID
    date: date
    score: float


class AreaStat(ApiModel):
    area_folder_id: uuid.UUID | None
    name: str
    cards: int
    reviews: int
    accuracy: float
    low_data: bool
    new_cards: int
    learning: int
    mature: int
    exam_scores: list[ExamPoint]
    next_exam_date: date | None = None
    readiness: int | None = None
    topics: list[TopicStat]


class HardCard(ApiModel):
    id: uuid.UUID
    front: str
    area_folder_id: uuid.UUID | None
    again_count: int
    reviews: int


class Reason(ApiModel):
    code: Literal["low_accuracy", "overdue", "weak_exam", "exam_soon", "never_reviewed"]
    value: float


class FocusItem(ApiModel):
    area_folder_id: uuid.UUID | None
    area_name: str
    tag: str
    priority: float
    confidence: Literal["low", "ok"]
    reasons: list[Reason]


class StudyStats(ApiModel):
    overview: Overview
    areas: list[AreaStat]
    hard_cards: list[HardCard]
    focus: list[FocusItem] = Field(max_length=5)


class FromExamResult(ApiModel):
    created: int
    items: list[FlashcardRead]

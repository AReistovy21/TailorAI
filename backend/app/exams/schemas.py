"""API shapes of the exams."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.schemas import ApiModel

Kind = Literal["multiple_choice", "open"]


class ExamCreate(ApiModel):
    note_ids: list[uuid.UUID] = Field(min_length=1, max_length=10)
    area_folder_id: uuid.UUID | None = None
    style_ids: list[uuid.UUID] = Field(default=[], max_length=10)
    question_count: int = Field(default=8, ge=1, le=20)
    kinds: list[Kind] = Field(default=["multiple_choice", "open"], min_length=1)


class AnswerIn(ApiModel):
    question_id: uuid.UUID
    answer: str = Field(max_length=8000)


class ExamSubmit(ApiModel):
    answers: list[AnswerIn] = Field(max_length=20)


class QuestionRead(ApiModel):
    """Answer-key fields (correctIndex, referenceAnswer, answer, score, feedback)
    are null until the exam is submitted."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: Kind
    prompt: str
    options: list[str] | None
    correct_index: int | None
    reference_answer: str | None
    answer: str | None
    score: float | None
    feedback: str | None


class ExamRead(ApiModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    note_ids: list[uuid.UUID]
    created_at: datetime
    submitted_at: datetime | None
    score: float | None
    area_folder_id: uuid.UUID | None


class ExamDetail(ExamRead):
    questions: list[QuestionRead]


class ExamList(ApiModel):
    items: list[ExamRead]
    total: int


class GeneratedQuestion(BaseModel):
    """One question as the model writes it (camelCase keys, validated)."""

    kind: Kind
    prompt: str = Field(min_length=1)
    options: list[str] | None = None
    correctIndex: int | None = None  # noqa: N815  # the key the prompt asks for
    referenceAnswer: str | None = None  # noqa: N815

    @model_validator(mode="after")
    def _complete(self) -> "GeneratedQuestion":
        if self.kind == "multiple_choice":
            ok = (
                self.options is not None
                and 2 <= len(self.options) <= 6
                and self.correctIndex is not None
                and 0 <= self.correctIndex < len(self.options)
            )
            if not ok:
                raise ValueError("bad multiple choice")
        elif not self.referenceAnswer:
            raise ValueError("open question needs a referenceAnswer")
        return self


class GeneratedExam(BaseModel):
    questions: list[GeneratedQuestion]


class GeneratedGrade(BaseModel):
    score: float = Field(ge=0, le=1)
    feedback: str

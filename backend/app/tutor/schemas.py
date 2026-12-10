"""API shapes of the tutor."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import ConfigDict, Field, model_validator

from app.core.ai_settings.schemas import MODEL_ID_PATTERN, AiProvider
from app.core.schemas import ApiModel

ChatMode = Literal["tutor", "explain", "research"]


class ChatCreate(ApiModel):
    title: str = Field(default="", max_length=200)


class ModelChoice(ApiModel):
    provider: AiProvider
    model: str = Field(min_length=1, max_length=100, pattern=MODEL_ID_PATTERN)


class QuestionAnswer(ApiModel):
    question_id: uuid.UUID
    choice: int | None = Field(ge=0)  # None = "I don't know"
    confidence: int = Field(ge=0, le=100)
    thinking: str = Field(default="", max_length=4000)


class MessageCreate(ApiModel):
    content: str | None = Field(default=None, min_length=1, max_length=8000)
    answer: QuestionAnswer | None = None
    model: ModelChoice | None = None
    effort: Literal["low", "medium", "high"] | None = None
    mode: ChatMode = "tutor"

    @model_validator(mode="after")
    def _one_of(self) -> "MessageCreate":
        if (self.content is None) == (self.answer is None):
            raise ValueError("send exactly one of content or answer")
        return self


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
    path: str | None = None  # absent in citations saved before N22


class QuestionRead(ApiModel):
    id: uuid.UUID
    prompt: str
    options: list[str]
    answer: QuestionAnswer | None


class ResearchPlanStep(ApiModel):
    id: str
    question: str


class ResearchAttachment(ApiModel):
    entry_id: uuid.UUID
    kind: Literal["file", "folder"]
    name: str = ""
    path: str = ""
    missing: bool = False


class AttachmentsInput(ApiModel):
    model_config = ConfigDict(
        alias_generator=ApiModel.model_config["alias_generator"],
        populate_by_name=True,
        extra="forbid",
    )

    entry_ids: list[uuid.UUID] = Field(max_length=20)


class ResearchPlan(ApiModel):
    plan_id: uuid.UUID
    title: str
    goal: str
    steps: list[ResearchPlanStep]
    status: Literal["draft", "approved", "running", "done", "failed", "cancelled"]
    job_id: uuid.UUID | None = None
    report_file_id: uuid.UUID | None = None
    error_code: str | None = None
    attachments: list[ResearchAttachment] = []
    attachment_count: int = 0


class StepInput(ApiModel):
    question: str = Field(min_length=3, max_length=300)


class ResearchPlanInput(ApiModel):
    title: str = Field(min_length=1, max_length=120)
    goal: str = Field(min_length=1, max_length=500)
    steps: list[StepInput] = Field(min_length=1, max_length=8)


class ResearchStart(ApiModel):
    model: ModelChoice


class ResearchStarted(ApiModel):
    job_id: uuid.UUID
    plan: ResearchPlan


class AppendedReport(ApiModel):
    file_id: uuid.UUID
    title: str
    updated_at: datetime


class ResearchReport(ApiModel):
    file_id: uuid.UUID
    title: str
    path: str


class MessageRead(ApiModel):
    id: uuid.UUID
    role: Literal["user", "assistant"]
    content: str
    citations: list[CitationRead]
    question: QuestionRead | None
    plan: ResearchPlan | None
    report: ResearchReport | None = None
    follow_up: bool = False
    appended: bool = False
    created_at: datetime


class ChatDetail(ChatRead):
    messages: list[MessageRead]

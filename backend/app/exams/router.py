"""HTTP routes of the exams."""

import uuid
from collections.abc import Callable
from pathlib import Path

from flask import Blueprint, Response, current_app, request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.ai_settings.deps import user_ai
from app.core.auth.guard import current_user, require_login
from app.core.schemas import PageQuery, parse, parse_query, parse_uuid
from app.db.core import get_core_session
from app.exams import service
from app.exams.models import Exam, ExamQuestion
from app.exams.schemas import (
    ExamCreate,
    ExamDetail,
    ExamList,
    ExamRead,
    ExamSubmit,
    QuestionRead,
)
from app.tutor.model import ChatModel


class ExamListQuery(PageQuery):
    area_folder_id: uuid.UUID | None = None


blueprint = Blueprint("exams", __name__, url_prefix="/api/lab/exams")


def _json(model: ExamDetail | ExamList, status: int = 200) -> tuple[Response, int]:
    return Response(
        model.model_dump_json(by_alias=True), mimetype="application/json"
    ), status


def _detail(exam: Exam, questions: list[ExamQuestion]) -> ExamDetail:
    """The answer key leaves the server only after the exam is submitted."""
    done = exam.submitted_at is not None
    return ExamDetail.model_validate(
        {
            **ExamRead.model_validate(exam).model_dump(),
            "questions": [
                QuestionRead(
                    id=q.id,
                    kind=q.kind,  # type: ignore[arg-type]  # stored from the Kind literal
                    prompt=q.prompt,
                    options=q.options,
                    correct_index=q.correct_index if done else None,
                    reference_answer=q.reference_answer if done else None,
                    answer=q.answer if done else None,
                    score=q.score if done else None,
                    feedback=q.feedback if done else None,
                )
                for q in questions
            ],
        }
    )


def _data_dir() -> Path:
    data_dir: Path = current_app.extensions["data_dir"]
    return data_dir


async def _user_model(session: AsyncSession) -> ChatModel:
    """The model of the user's saved provider, key and preference."""
    ai = await user_ai(session)
    factory: Callable[[str, str, str | None], ChatModel] = current_app.extensions[
        "tutor_model_factory"
    ]
    return factory(ai.provider, ai.model, ai.key)


@blueprint.post("")
@require_login
async def create_exam() -> tuple[Response, int]:
    data = parse(ExamCreate, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        model = await _user_model(session)
        exam = await service.create_exam(
            session, current_user().user_id, data, model, _data_dir()
        )
        questions = await service.list_questions(session, exam.id)
        return _json(_detail(exam, questions), 201)


@blueprint.get("")
@require_login
async def list_exams() -> tuple[Response, int]:
    page = parse_query(ExamListQuery, request.args)
    async with get_core_session() as session:
        exams, total = await service.list_exams(
            session,
            current_user().user_id,
            page.limit,
            page.offset,
            page.area_folder_id,
        )
    return _json(
        ExamList(items=[ExamRead.model_validate(e) for e in exams], total=total)
    )


@blueprint.get("/<examId>")
@require_login
async def get_exam(examId: str) -> tuple[Response, int]:  # noqa: N803  # matches the contract
    async with get_core_session() as session:
        exam = await service.get_exam(
            session, current_user().user_id, parse_uuid(examId, "examId")
        )
        return _json(_detail(exam, await service.list_questions(session, exam.id)))


@blueprint.post("/<examId>/submit")
@require_login
async def submit_exam(examId: str) -> tuple[Response, int]:  # noqa: N803  # matches the contract
    exam_id = parse_uuid(examId, "examId")
    data = parse(ExamSubmit, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        user_id = current_user().user_id
        await service.get_exam(session, user_id, exam_id)
        model = await _user_model(session)
        exam = await service.submit_exam(
            session, user_id, exam_id, data, model, _data_dir()
        )
        return _json(_detail(exam, await service.list_questions(session, exam.id)))


@blueprint.delete("/<examId>")
@require_login
async def delete_exam(examId: str) -> tuple[str, int]:  # noqa: N803  # matches the contract
    async with get_core_session() as session:
        await service.delete_exam(
            session, current_user().user_id, parse_uuid(examId, "examId")
        )
    return "", 204

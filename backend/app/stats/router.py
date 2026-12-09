"""HTTP routes of the study statistics."""

from flask import Blueprint, Response, request
from pydantic import BaseModel

from app.core.auth.guard import current_user, require_login
from app.core.schemas import parse_query, parse_uuid
from app.db.core import get_core_session
from app.flashcards.schemas import FlashcardRead
from app.stats import service
from app.stats.schemas import FromExamResult, StatsQuery

blueprint = Blueprint("stats", __name__, url_prefix="/api/lab")


def _json(model: BaseModel, status: int = 200) -> tuple[Response, int]:
    return Response(
        model.model_dump_json(by_alias=True), mimetype="application/json"
    ), status


@blueprint.get("/stats/study")
@require_login
async def study() -> tuple[Response, int]:
    q = parse_query(StatsQuery, request.args)
    async with get_core_session() as session:
        return _json(
            await service.study_stats(session, current_user().user_id, q.area_folder_id)
        )


@blueprint.post("/exams/<examId>/flashcards")
@require_login
async def from_exam(examId: str) -> tuple[Response, int]:  # noqa: N803  # matches the contract
    async with get_core_session() as session:
        cards = await service.cards_from_exam(
            session, current_user().user_id, parse_uuid(examId, "id")
        )
        return _json(
            FromExamResult(
                created=len(cards),
                items=[FlashcardRead.model_validate(c) for c in cards],
            ),
            201,
        )

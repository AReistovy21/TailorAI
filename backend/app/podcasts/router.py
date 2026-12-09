"""HTTP routes of the podcasts."""

import json
from collections.abc import Callable
from pathlib import Path

from flask import Blueprint, Response, current_app, request, send_file
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.ai_settings.deps import user_ai
from app.core.auth.guard import current_user, require_login
from app.core.schemas import parse, parse_query, parse_uuid
from app.db.core import get_core_session
from app.podcasts import service
from app.podcasts.models import Podcast
from app.podcasts.schemas import (
    GenerateBody,
    ListQuery,
    PodcastItem,
    PodcastList,
    PodcastPatch,
    PodcastRead,
    Segment,
)
from app.tutor.model import ChatModel

blueprint = Blueprint("podcasts", __name__, url_prefix="/api/lab/podcasts")


def _json(model: BaseModel, status: int = 200) -> tuple[Response, int]:
    return Response(
        model.model_dump_json(by_alias=True), mimetype="application/json"
    ), status


async def _user_model(session: AsyncSession) -> ChatModel:
    """The model of the user's saved provider, key and preference."""
    ai = await user_ai(session)
    factory: Callable[[str, str, str | None], ChatModel] = current_app.extensions[
        "tutor_model_factory"
    ]
    return factory(ai.provider, ai.model, ai.key)


def _read(p: Podcast) -> PodcastRead:
    return PodcastRead(
        id=p.id,
        title=p.title,
        style=p.style,
        length=p.length,
        language=p.language,
        segments=[Segment.model_validate(s) for s in p.segments],
        area_folder_id=p.area_folder_id,
        segment_count=len(p.segments),
        created_at=p.created_at,
    )


@blueprint.get("")
@require_login
async def list_podcasts() -> tuple[Response, int]:
    q = parse_query(ListQuery, request.args)
    async with get_core_session() as session:
        rows, total = await service.list_podcasts(
            session, current_user().user_id, q.limit, q.offset
        )
    return _json(
        PodcastList(
            items=[
                PodcastItem(
                    id=p.id,
                    title=p.title,
                    style=p.style,
                    length=p.length,
                    area_folder_id=p.area_folder_id,
                    segment_count=len(p.segments),
                    created_at=p.created_at,
                )
                for p in rows
            ],
            total=total,
        )
    )


@blueprint.post("/generate")
@require_login
async def generate() -> tuple[Response, int]:
    data = parse(GenerateBody, request.get_json(silent=True), "body")
    data_dir: Path = current_app.extensions["data_dir"]
    async with get_core_session() as session:
        model = await _user_model(session)
        p = await service.generate(
            session, current_user().user_id, data, model, data_dir
        )
        return _json(_read(p), 201)


@blueprint.get("/<podcastId>")
@require_login
async def get_podcast(podcastId: str) -> tuple[Response, int]:  # noqa: N803  # matches the contract
    async with get_core_session() as session:
        p = await service.get_podcast(
            session, current_user().user_id, parse_uuid(podcastId, "id")
        )
        return _json(_read(p))


@blueprint.patch("/<podcastId>")
@require_login
async def patch_podcast(podcastId: str) -> tuple[Response, int]:  # noqa: N803  # matches the contract
    data = parse(PodcastPatch, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        p = await service.rename(
            session, current_user().user_id, parse_uuid(podcastId, "id"), data.title
        )
        return _json(_read(p))


@blueprint.delete("/<podcastId>")
@require_login
async def delete_podcast(podcastId: str) -> tuple[str, int]:  # noqa: N803  # matches the contract
    async with get_core_session() as session:
        await service.delete(
            session, current_user().user_id, parse_uuid(podcastId, "id")
        )
    return "", 204


@blueprint.get("/voices")
@require_login
async def voices() -> tuple[Response, int]:
    return Response(
        json.dumps({"cloud": current_app.extensions["podcast_tts"] is not None}),
        mimetype="application/json",
    ), 200


@blueprint.get("/<podcastId>/audio/<int:index>")
@require_login
async def audio(podcastId: str, index: int) -> Response:  # noqa: N803  # matches the contract
    async with get_core_session() as session:
        path = await service.segment_audio(
            session,
            current_user().user_id,
            parse_uuid(podcastId, "id"),
            index,
            current_app.extensions["podcast_tts"],
            current_app.extensions["data_dir"],
        )
    return send_file(path, mimetype="audio/mpeg", max_age=3600)

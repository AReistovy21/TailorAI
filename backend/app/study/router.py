"""HTTP routes of the study dashboard."""

from collections.abc import Callable
from pathlib import Path

from flask import Blueprint, Response, current_app, request
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.ai_settings.deps import user_ai
from app.core.auth.guard import current_user, require_login
from app.core.crypto import TokenCipher
from app.core.schemas import PageQuery, parse, parse_query, parse_uuid
from app.db.core import get_core_session
from app.drive.client import DriveConfig, DriveHttp
from app.gcal import service as calendar
from app.study import service
from app.study.models import StudyEvent, StudySession
from app.study.schemas import (
    AreaCreate,
    AreaList,
    AreaPatch,
    Event,
    EventCreate,
    EventList,
    EventPatch,
    ItemDone,
    RangeQuery,
    Session,
    SessionCreate,
    SessionList,
)
from app.tutor.model import ChatModel

blueprint = Blueprint("study", __name__, url_prefix="/api/lab/study")


def _json(model: BaseModel, status: int = 200) -> tuple[Response, int]:
    return Response(
        model.model_dump_json(by_alias=True), mimetype="application/json"
    ), status


def _data_dir() -> Path:
    data_dir: Path = current_app.extensions["data_dir"]
    return data_dir


async def _user_model(session: AsyncSession) -> ChatModel:
    ai = await user_ai(session)
    factory: Callable[[str, str, str | None], ChatModel] = current_app.extensions[
        "tutor_model_factory"
    ]
    return factory(ai.provider, ai.model, ai.key)


def _calendar() -> tuple[TokenCipher | None, DriveConfig | None, DriveHttp]:
    ext = current_app.extensions
    return ext["credentials_cipher"], ext["calendar_config"], ext["drive_http"]


def _event(e: StudyEvent) -> Event:
    return Event(
        id=e.id,
        title=e.title,
        date=e.date,
        time=e.time,
        area_folder_id=e.area_folder_id,
        note=e.note,
        google_event_id=e.google_event_id,
    )


def _session(s: StudySession, area_name: str) -> Session:
    return Session(
        id=s.id,
        area_folder_id=s.area_folder_id,
        area_name=area_name,
        kind=s.kind,  # type: ignore[arg-type]  # stored from the Kind literal
        ref_id=s.ref_id,
        label=s.label,
        started_at=s.started_at,
    )


@blueprint.get("/areas")
@require_login
async def list_areas() -> tuple[Response, int]:
    async with get_core_session() as session:
        items = await service.list_areas(session, current_user().user_id, _data_dir())
    return _json(AreaList(items=items))


@blueprint.post("/areas")
@require_login
async def create_area() -> tuple[Response, int]:
    data = parse(AreaCreate, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        area = await service.create_area(
            session, current_user().user_id, _data_dir(), data.folder_id
        )
    return _json(area, 201)


@blueprint.patch("/areas/<folderId>")
@require_login
async def patch_area(folderId: str) -> tuple[Response, int]:  # noqa: N803  # matches the contract
    folder_id = parse_uuid(folderId, "folderId")
    data = parse(AreaPatch, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        area = await service.patch_area(
            session, current_user().user_id, _data_dir(), folder_id, data
        )
    return _json(area)


@blueprint.delete("/areas/<folderId>")
@require_login
async def delete_area(folderId: str) -> tuple[str, int]:  # noqa: N803  # matches the contract
    folder_id = parse_uuid(folderId, "folderId")
    async with get_core_session() as session:
        await service.delete_area(session, current_user().user_id, folder_id)
    return "", 204


@blueprint.get("/areas/<folderId>/program")
@require_login
async def get_program(folderId: str) -> tuple[Response, int]:  # noqa: N803  # matches the contract
    folder_id = parse_uuid(folderId, "folderId")
    async with get_core_session() as session:
        prog = await service.get_program(
            session, current_user().user_id, _data_dir(), folder_id
        )
    return _json(prog)


@blueprint.post("/areas/<folderId>/program/extract")
@require_login
async def extract_program(folderId: str) -> tuple[Response, int]:  # noqa: N803  # matches the contract
    folder_id = parse_uuid(folderId, "folderId")
    async with get_core_session() as session:
        user_id = current_user().user_id
        await service.get_area(session, user_id, _data_dir(), folder_id)  # 404 first
        model = await _user_model(session)
        prog = await service.extract_program(
            session, user_id, _data_dir(), folder_id, model
        )
    return _json(prog, 201)


@blueprint.put("/areas/<folderId>/program/items/<int:index>")
@require_login
async def set_item(folderId: str, index: int) -> tuple[Response, int]:  # noqa: N803  # matches the contract
    folder_id = parse_uuid(folderId, "folderId")
    data = parse(ItemDone, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        prog = await service.set_item(
            session, current_user().user_id, _data_dir(), folder_id, index, data.done
        )
    return _json(prog)


@blueprint.get("/events")
@require_login
async def list_events() -> tuple[Response, int]:
    query = parse_query(RangeQuery, request.args)
    async with get_core_session() as session:
        rows = await service.list_events(
            session, current_user().user_id, query.from_, query.to
        )
    return _json(EventList(items=[_event(e) for e in rows]))


@blueprint.post("/events")
@require_login
async def create_event() -> tuple[Response, int]:
    data = parse(EventCreate, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        user_id = current_user().user_id
        event = await service.create_event(session, user_id, data)
        await calendar.push_event(session, *_calendar(), user_id, event)
    return _json(_event(event), 201)


@blueprint.patch("/events/<eventId>")
@require_login
async def patch_event(eventId: str) -> tuple[Response, int]:  # noqa: N803  # matches the contract
    event_id = parse_uuid(eventId, "eventId")
    data = parse(EventPatch, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        user_id = current_user().user_id
        event = await service.patch_event(session, user_id, event_id, data)
        await calendar.push_event(session, *_calendar(), user_id, event)
    return _json(_event(event))


@blueprint.delete("/events/<eventId>")
@require_login
async def delete_event(eventId: str) -> tuple[str, int]:  # noqa: N803  # matches the contract
    event_id = parse_uuid(eventId, "eventId")
    async with get_core_session() as session:
        user_id = current_user().user_id
        google_id = await service.delete_event(session, user_id, event_id)
        await calendar.drop_event(session, *_calendar(), user_id, google_id)
    return "", 204


@blueprint.get("/sessions")
@require_login
async def list_sessions() -> tuple[Response, int]:
    page = parse_query(PageQuery, request.args)
    async with get_core_session() as session:
        rows, total = await service.list_sessions(
            session, current_user().user_id, page.limit, page.offset
        )
    return _json(SessionList(items=[_session(s, n) for s, n in rows], total=total))


@blueprint.post("/sessions")
@require_login
async def create_session() -> tuple[Response, int]:
    data = parse(SessionCreate, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        row, name = await service.create_session(session, current_user().user_id, data)
    return _json(_session(row, name), 201)

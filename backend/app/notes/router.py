"""HTTP routes for user notes."""

from flask import Blueprint, Response, request

from app.core.auth.guard import current_user, require_login
from app.core.schemas import ApiModel, PageQuery, parse, parse_query, parse_uuid
from app.db.core import get_core_session
from app.notes import service
from app.notes.schemas import NoteCreate, NoteList, NoteRead, NoteSummary, NoteUpdate

blueprint = Blueprint("notes", __name__, url_prefix="/api/lab/notes")


def _json(model: ApiModel, status: int = 200) -> tuple[Response, int]:
    return (
        Response(
            model.model_dump_json(by_alias=True),
            mimetype="application/json",
        ),
        status,
    )


@blueprint.get("")
@require_login
async def list_notes() -> tuple[Response, int]:
    query = parse_query(PageQuery, request.args)
    async with get_core_session() as session:
        notes, total = await service.list_notes(
            session, current_user().user_id, limit=query.limit, offset=query.offset
        )
    items = [NoteSummary.model_validate(note) for note in notes]
    return _json(NoteList(items=items, total=total))


@blueprint.post("")
@require_login
async def create_note() -> tuple[Response, int]:
    data = parse(NoteCreate, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        note = await service.create_note(
            session, current_user().user_id, title=data.title, body=data.body
        )
    return _json(NoteRead.model_validate(note), 201)


@blueprint.get("/<note_id>")
@require_login
async def get_note(note_id: str) -> tuple[Response, int]:
    parsed_id = parse_uuid(note_id, "id")
    async with get_core_session() as session:
        note = await service.get_note(session, current_user().user_id, parsed_id)
    return _json(NoteRead.model_validate(note))


@blueprint.put("/<note_id>")
@require_login
async def update_note(note_id: str) -> tuple[Response, int]:
    parsed_id = parse_uuid(note_id, "id")
    data = parse(NoteUpdate, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        note = await service.update_note(
            session,
            current_user().user_id,
            parsed_id,
            title=data.title,
            body=data.body,
        )
    return _json(NoteRead.model_validate(note))


@blueprint.delete("/<note_id>")
@require_login
async def delete_note(note_id: str) -> tuple[str, int]:
    parsed_id = parse_uuid(note_id, "id")
    async with get_core_session() as session:
        await service.delete_note(session, current_user().user_id, parsed_id)
    return "", 204

"""HTTP routes of the knowledge graph."""

from collections.abc import Callable

from flask import Blueprint, Response, current_app, request

from app.core.ai_settings.service import get_api_key, read_settings
from app.core.auth.guard import current_user, require_login
from app.core.crypto import TokenCipher
from app.core.errors import ConflictError, UnprocessableError
from app.core.jobs.models import Job
from app.core.jobs.runner import JobRunner
from app.core.jobs.schemas import JobRead
from app.core.schemas import parse, parse_uuid
from app.db.core import get_core_session
from app.graph import service
from app.graph.extractor import JOB_KIND, make_handler
from app.graph.schemas import (
    BuildCreate,
    ChainRead,
    GraphRead,
    NodeDetail,
    NodeRead,
    SourceRead,
)
from app.tutor.model import ChatModel

blueprint = Blueprint("graph", __name__, url_prefix="/api/lab/graph")


def _json(
    model: GraphRead | NodeDetail | JobRead, status: int = 200
) -> tuple[Response, int]:
    return Response(
        model.model_dump_json(by_alias=True), mimetype="application/json"
    ), status


@blueprint.post("/build")
@require_login
async def build() -> tuple[Response, int]:
    data = parse(BuildCreate, request.get_json(silent=True) or {}, "body")
    user_id = current_user().user_id
    cipher: TokenCipher | None = current_app.extensions["credentials_cipher"]
    async with get_core_session() as session:
        prefs = await read_settings(session, cipher, user_id)
        key = (
            await get_api_key(session, cipher, user_id, prefs.provider)
            if prefs.provider
            else None
        )
        if not (prefs.provider and prefs.model and key):
            raise ConflictError(
                "ai_not_configured", "Choose a provider, a model and save its key first"
            )
        notes = await service.load_notes(session, user_id, data.note_ids)
        if not notes:
            raise UnprocessableError("no_notes", "There are no notes to read")
        factory: Callable[[str, str, str], ChatModel] = current_app.extensions[
            "tutor_model_factory"
        ]
        job = Job(
            owner_id=user_id,
            kind=JOB_KIND,
            params={"noteIds": [str(n.id) for n in notes]},
        )
        session.add(job)
        await session.commit()
        await session.refresh(job)
    handler = make_handler(
        current_app.extensions["core_sessionmaker"],
        factory(prefs.provider, prefs.model, key),
        user_id,
        [n.id for n in notes],
    )
    runner: JobRunner = current_app.extensions["jobs_runner"]
    runner.submit(handler, job.id, job.machine_id)
    return _json(JobRead.model_validate(job), 202)


@blueprint.get("")
@require_login
async def read() -> tuple[Response, int]:
    async with get_core_session() as session:
        nodes, chains = await service.read_graph(session, current_user().user_id)
    return _json(
        GraphRead(
            nodes=[NodeRead.model_validate(n, from_attributes=True) for n in nodes],
            chains=[ChainRead.model_validate(c, from_attributes=True) for c in chains],
        )
    )


@blueprint.get("/nodes/<nodeId>")
@require_login
async def get_node(nodeId: str) -> tuple[Response, int]:  # noqa: N803  # matches the contract
    node_id = parse_uuid(nodeId, "nodeId")
    async with get_core_session() as session:
        node, sources, chain_ids = await service.get_node(
            session, current_user().user_id, node_id
        )
    return _json(
        NodeDetail(
            **NodeRead.model_validate(node, from_attributes=True).model_dump(),
            sources=[
                SourceRead(note_id=n.id, note_title=n.title, quote=q)
                for n, q in sources
            ],
            chain_ids=chain_ids,
        )
    )


@blueprint.delete("")
@require_login
async def clear() -> tuple[str, int]:
    async with get_core_session() as session:
        await service.clear_graph(session, current_user().user_id)
    return "", 204

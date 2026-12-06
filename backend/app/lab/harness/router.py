"""HTTP routes of harness runs (`contracts/P8.2.openapi.json`)."""

import os
import uuid

from flask import Blueprint, Response, current_app, jsonify, request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.auth.guard import current_user, require_login
from app.core.errors import ConflictError, NotFoundError, ServiceUnavailableError
from app.core.schemas import parse, parse_query
from app.db.core import get_core_session
from app.lab.harness import service
from app.lab.harness.process import HarnessRunner
from app.lab.harness.schemas import HarnessPageQuery, HarnessRunCreate
from app.lab.harness_remote_engine.service import load_engine

blueprint = Blueprint("lab_harness", __name__, url_prefix="/api/lab/harness")


def _lab_maker() -> async_sessionmaker[AsyncSession]:
    maker: async_sessionmaker[AsyncSession] | None = current_app.extensions.get(
        "lab_sessionmaker"
    )
    if maker is None:
        raise ServiceUnavailableError(
            "lab_database_unavailable", "The Lab database is not configured."
        )
    return maker


def _harness() -> HarnessRunner:
    harness: HarnessRunner = current_app.extensions["lab_harness"]
    return harness


async def _engine(core_session: AsyncSession) -> service.Engine | None:
    """The user's saved remote engine first, else the local engine session."""
    remote = await load_engine(
        core_session, current_app.extensions["hf_token_cipher"], current_user().user_id
    )
    return remote or service.local_engine(current_app.extensions["lab_engine_manager"])


def _run_id(value: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError:
        raise NotFoundError("harness_run_not_found", "Harness run not found.") from None


@blueprint.get("")
@require_login
async def get_harness_status() -> Response:
    async with get_core_session() as core_session:
        try:
            engine = await _engine(core_session)
        except ConflictError:  # the saved engine cannot be read: none usable
            engine = None
    status = service.harness_status(
        _harness(), current_app.extensions["lab_sandbox"], engine
    )
    return jsonify(status.model_dump(by_alias=True))


@blueprint.post("/runs")
@require_login
async def start_harness_run() -> tuple[Response, int]:
    data = parse(HarnessRunCreate, request.get_json(silent=True), "body")
    maker = _lab_maker()
    async with get_core_session() as core_session:
        body = await service.start_run(
            core_session,
            maker,
            current_app.extensions["jobs_runner"],
            _harness(),
            current_app.extensions["lab_sandbox"],
            await _engine(core_session),
            current_app.extensions["lab_data_dir"],
            current_app.extensions["lab_harness_image"],
            os.environ,
            current_user().user_id,
            data,
        )
    return jsonify(body.model_dump(by_alias=True, mode="json")), 202


@blueprint.get("/runs")
@require_login
async def list_harness_runs() -> Response:
    query = parse_query(HarnessPageQuery, request.args)
    async with _lab_maker()() as session:
        body = await service.list_runs(
            session, current_user().user_id, query.limit, query.offset
        )
    return jsonify(body.model_dump(by_alias=True, mode="json"))


@blueprint.get("/runs/<runId>")
@require_login
async def get_harness_run(runId: str) -> Response:  # noqa: N803  # matches contract
    run_id = _run_id(runId)
    async with _lab_maker()() as session:
        body = await service.get_run(session, current_user().user_id, run_id)
    return jsonify(body.model_dump(by_alias=True, mode="json"))


@blueprint.get("/runs/<runId>/events")
@require_login
async def list_harness_events(runId: str) -> Response:  # noqa: N803  # matches contract
    run_id = _run_id(runId)
    query = parse_query(HarnessPageQuery, request.args)
    async with _lab_maker()() as session:
        body = await service.list_events(
            session,
            current_app.extensions["lab_data_dir"],
            current_user().user_id,
            run_id,
            query.limit,
            query.offset,
        )
    return jsonify(body.model_dump(by_alias=True, mode="json"))

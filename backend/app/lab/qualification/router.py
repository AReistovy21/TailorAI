"""HTTP routes of qualifications (`contracts/P8.5.openapi.json`)."""

import os
import uuid

from flask import Blueprint, Response, current_app, jsonify, request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.auth.guard import current_user, require_login
from app.core.errors import NotFoundError, ServiceUnavailableError
from app.core.schemas import parse, parse_query
from app.db.core import get_core_session
from app.lab.qualification import service
from app.lab.qualification.schemas import QualificationCreate, QualificationPageQuery

blueprint = Blueprint(
    "lab_qualification", __name__, url_prefix="/api/lab/qualifications"
)


def _lab_maker() -> async_sessionmaker[AsyncSession]:
    maker: async_sessionmaker[AsyncSession] | None = current_app.extensions.get(
        "lab_sessionmaker"
    )
    if maker is None:
        raise ServiceUnavailableError(
            "lab_database_unavailable", "The Lab database is not configured."
        )
    return maker


def _deps() -> service.QualificationDeps:
    ext = current_app.extensions
    return service.QualificationDeps(
        core_maker=ext["core_sessionmaker"],
        lab_maker=_lab_maker(),
        jobs=ext["jobs_runner"],
        harness=ext["lab_harness"],
        sandbox=ext["lab_sandbox"],
        engine_manager=ext["lab_engine_manager"],
        data_dir=ext["lab_data_dir"],
        image=ext["lab_harness_image"],
        host_env=os.environ,
    )


# Registered before `/<qualificationId>` so the suites path is never taken for an id.
@blueprint.get("/suites")
@require_login
async def list_qualification_suites() -> Response:
    return jsonify(service.list_suites().model_dump(by_alias=True))


@blueprint.post("")
@require_login
async def start_qualification() -> tuple[Response, int]:
    data = parse(QualificationCreate, request.get_json(silent=True), "body")
    deps = _deps()
    async with get_core_session() as core_session:
        body = await service.start_qualification(
            core_session, deps, current_user().user_id, data
        )
    return jsonify(body.model_dump(by_alias=True, mode="json")), 202


@blueprint.get("")
@require_login
async def list_qualifications() -> Response:
    query = parse_query(QualificationPageQuery, request.args)
    async with _lab_maker()() as session:
        body = await service.list_qualifications(
            session, current_user().user_id, query.limit, query.offset
        )
    return jsonify(body.model_dump(by_alias=True, mode="json"))


@blueprint.get("/<qualificationId>")
@require_login
async def get_qualification(qualificationId: str) -> Response:  # noqa: N803  # matches contract
    try:
        qualification_id = uuid.UUID(qualificationId)
    except ValueError:
        raise NotFoundError(
            "qualification_not_found", "Qualification not found."
        ) from None
    async with _lab_maker()() as session:
        body = await service.get_qualification(
            session, current_user().user_id, qualification_id
        )
    return jsonify(body.model_dump(by_alias=True, mode="json"))

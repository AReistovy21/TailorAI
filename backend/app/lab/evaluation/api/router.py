"""HTTP routes of evaluations."""

import asyncio
import logging
from pathlib import Path
from uuid import UUID

from flask import Blueprint, Response, current_app, jsonify, request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.auth.guard import current_user, require_login
from app.core.errors import DomainError, ServiceUnavailableError
from app.core.jobs import service as jobs_service
from app.core.jobs.runner import JobContext, JobFailure, JobHandler, JobRunner
from app.core.jobs.schemas import JobRead
from app.core.schemas import parse, parse_query
from app.db.core import get_core_session
from app.lab.evaluation.api import service
from app.lab.evaluation.api.schemas import CompareQuery, EvaluationCreate
from app.lab.evaluation.repro.env import SystemEnvSources
from app.lab.machines.target import resolve_machine_target

KIND = "evaluation"

logger = logging.getLogger(__name__)
blueprint = Blueprint("lab_evaluation", __name__, url_prefix="/api/lab/evaluations")


def _lab_maker() -> async_sessionmaker[AsyncSession]:
    maker: async_sessionmaker[AsyncSession] | None = current_app.extensions.get(
        "lab_sessionmaker"
    )
    if maker is None:
        raise ServiceUnavailableError(
            "lab_database_unavailable", "The Lab database is not configured."
        )
    return maker


def _handler(
    maker: async_sessionmaker[AsyncSession],
    runner: service.BenchmarkRunner,
    data_dir: Path,
    owner_id: UUID,
    data: EvaluationCreate,
) -> JobHandler:
    async def go(ctx: JobContext) -> None:
        async with maker() as session:
            await service.run_evaluation(
                session,
                runner,
                SystemEnvSources(),
                data_dir,
                owner_id,
                data.artifact_id,
                data.benchmark,
                data.limit,
                ctx,
                data.include_base,
            )

    def handler(ctx: JobContext) -> None:
        try:
            asyncio.run(go(ctx))
        except DomainError as error:
            raise JobFailure(error.code, error.message) from None
        except Exception:  # the text may hold paths: log only
            logger.exception("Evaluation job failed")
            raise JobFailure("evaluation_failed", "The evaluation failed.") from None

    return handler


@blueprint.post("")
@require_login
async def start_evaluation() -> tuple[Response, int]:
    data = parse(EvaluationCreate, request.get_json(silent=True), "body")
    maker = _lab_maker()
    owner_id = current_user().user_id
    data_dir: Path = current_app.extensions["lab_data_dir"]
    async with maker() as session:
        await service.check_evaluation(
            session, data_dir, owner_id, data.artifact_id, data.include_base
        )
    handler = _handler(
        maker,
        current_app.extensions["lab_evaluation_runner"],
        data_dir,
        owner_id,
        data,
    )
    async with get_core_session() as session:
        job, handler = await jobs_service.create_job(
            session, owner_id, KIND, None, {KIND: handler}, resolve_machine_target
        )
    runner: JobRunner = current_app.extensions["jobs_runner"]
    runner.submit(handler, job.id, job.machine_id)
    return Response(
        JobRead.model_validate(job).model_dump_json(by_alias=True),
        mimetype="application/json",
    ), 202


@blueprint.get("/compare")
@require_login
async def compare_evaluations() -> Response:
    query = parse_query(CompareQuery, request.args)
    async with _lab_maker()() as session:
        body = await service.compare_artifacts(
            session,
            current_app.extensions["lab_data_dir"],
            current_user().user_id,
            query.left_artifact_id,
            query.right_artifact_id,
            query.dataset,
            query.left_variant,
            query.right_variant,
        )
    return jsonify(body.model_dump(by_alias=True, mode="json"))

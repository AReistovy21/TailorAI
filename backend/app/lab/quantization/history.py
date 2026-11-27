"""History of quantization runs: recipe from the Lab DB, status from the Core job."""

from collections.abc import Callable
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.jobs import service as jobs_service
from app.core.jobs.models import Job, JobStatus
from app.lab.artifacts import service as artifacts_service
from app.lab.quantization.models import QuantizationRun
from app.lab.quantization.schemas import QuantizationRunList, QuantizationRunRead
from app.lab.recipes.schema import Recipe

_FINAL = {JobStatus.SUCCEEDED, JobStatus.FAILED, JobStatus.CANCELLED}


async def record_run(
    session: AsyncSession,
    owner_id: UUID,
    job_id: UUID,
    recipe: Recipe,
    engine: str,
    machine_id: UUID,
) -> None:
    session.add(
        QuantizationRun(
            owner_id=owner_id,
            job_id=job_id,
            source_model=recipe.source_model,
            method=recipe.method,
            format=recipe.format,
            engine=engine,
            calibration_dataset=recipe.calibration_dataset,
            recipe_hash=recipe.hash(),
            machine_id=machine_id,
        )
    )
    await session.commit()


def _read(
    run: QuantizationRun, job: Job | None, artifacts: dict[str, UUID]
) -> QuantizationRunRead:
    status = job.status if job else JobStatus.FAILED
    # shortcut: updated_at is the last write of the job, until jobs get a finished_at
    duration = (
        int((job.updated_at - job.created_at).total_seconds())
        if job and status in _FINAL
        else None
    )
    return QuantizationRunRead(
        id=run.id,
        job_id=run.job_id,
        source_model=run.source_model,
        method=run.method,
        format=run.format,
        engine=run.engine,
        calibration_dataset=run.calibration_dataset,
        recipe_hash=run.recipe_hash,
        machine_id=run.machine_id,
        status=status,
        error_code=job.error_code if job else "job_missing",
        message=job.message if job else None,
        created_at=run.created_at,
        duration_seconds=duration,
        artifact_id=artifacts.get(run.recipe_hash)
        if status == JobStatus.SUCCEEDED
        else None,
    )


async def list_runs(
    lab_maker: async_sessionmaker[AsyncSession],
    core_session: Callable[[], AsyncSession],
    owner_id: UUID,
    limit: int,
    offset: int,
) -> QuantizationRunList:
    """The owner's runs, newest first, with status from jobs and the artifact."""
    async with lab_maker() as lab:
        total = await lab.scalar(
            select(func.count())
            .select_from(QuantizationRun)
            .where(QuantizationRun.owner_id == owner_id)
        )
        rows = list(
            await lab.scalars(
                select(QuantizationRun)
                .where(QuantizationRun.owner_id == owner_id)
                .order_by(QuantizationRun.created_at.desc(), QuantizationRun.id)
                .limit(limit)
                .offset(offset)
            )
        )
    async with core_session() as core:
        jobs = await jobs_service.get_jobs(core, owner_id, [r.job_id for r in rows])
    hashes = {
        r.recipe_hash
        for r in rows
        if (j := jobs.get(r.job_id)) and j.status == JobStatus.SUCCEEDED
    }
    artifacts: dict[str, UUID] = {}
    if hashes:
        async with lab_maker() as lab:
            artifacts = await artifacts_service.latest_by_recipe_hash(
                lab, owner_id, hashes
            )
    return QuantizationRunList(
        items=[_read(r, jobs.get(r.job_id), artifacts) for r in rows],
        total=total or 0,
    )

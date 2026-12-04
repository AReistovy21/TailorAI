"""LoRA / QLoRA training runs: validation, job lifecycle, artifact registration."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import shutil
import time
import uuid
from collections.abc import Mapping
from pathlib import Path
from typing import cast
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.errors import (
    ConflictError,
    DomainError,
    NotFoundError,
    UnprocessableError,
)
from app.core.jobs import service as jobs_service
from app.core.jobs.models import Job, JobStatus
from app.core.jobs.runner import JobContext, JobFailure, JobHandler, JobRunner
from app.lab.artifacts.hashing import hash_artifact
from app.lab.artifacts.models import Artifact
from app.lab.downloads import service as downloads
from app.lab.downloads.paths import UnsafePathError, safe_folder
from app.lab.downloads.store import DownloadStore
from app.lab.generation.service import resolve_model
from app.lab.hardware.probe import HardwareProbe
from app.lab.hardware.store import ProfileStore
from app.lab.machines.target import resolve_machine_target
from app.lab.training import datasets, gate
from app.lab.training.models import TrainingRun
from app.lab.training.schemas import (
    TrainingCreate,
    TrainingMethod,
    TrainingParams,
    TrainingRunList,
    TrainingRunRead,
    TrainingStatus,
)
from app.lab.training.trainer import Trainer, TrainOutcome, TrainSpec

KIND = "training"
ADAPTERS_FOLDER = "adapters"
ADAPTER_FORMAT = "adapter"
_FORBIDDEN_CHARS = ("\\", "\0", ":")

logger = logging.getLogger(__name__)


def _to_read(row: TrainingRun) -> TrainingRunRead:
    return TrainingRunRead(
        id=row.id,
        job_id=row.job_id,
        base_model=row.base_model,
        dataset_id=row.dataset_id,
        machine_id=row.machine_id,
        params=TrainingParams(
            method=cast(TrainingMethod, row.method),
            rank=row.rank,
            alpha=row.alpha,
            learning_rate=row.learning_rate,
            epochs=row.epochs,
            batch_size=row.batch_size,
            max_seq_length=row.max_seq_length,
            max_steps=row.max_steps,
            seed=row.seed,
        ),
        status=cast(TrainingStatus, row.status),
        error_code=row.error_code,
        message=row.message,
        created_at=row.created_at,
        duration_seconds=row.duration_seconds,
        final_loss=row.final_loss,
        adapter_artifact_id=row.adapter_artifact_id,
    )


def _resolve_base_model(data_dir: Path, owner_id: UUID, base_model: str) -> Path:
    """Validate `org/name` folder download of `owner_id` under `<data dir>/models`."""
    if (
        not base_model
        or base_model.startswith("/")
        or any(ch in base_model for ch in _FORBIDDEN_CHARS)
        or any(part in (".", "..") for part in base_model.split("/"))
    ):
        raise UnprocessableError(
            "invalid_model_file", "The model file path is not valid."
        )
    parts = base_model.split("/")
    if len(parts) != 2 or not all(parts):
        raise UnprocessableError(
            "invalid_model_kind",
            "Training requires a downloaded model folder org/name.",
        )
    models_root = data_dir / "models"
    try:
        safe_folder(models_root, base_model)
    except UnsafePathError:
        raise UnprocessableError(
            "invalid_model_file", "The model file path is not valid."
        ) from None
    store = DownloadStore(data_dir)
    resolved = resolve_model(
        models_root,
        base_model,
        None,
        lambda model_id: downloads.finished_folder_size(store, owner_id, model_id),
    )
    return Path(resolved.ref)


def _resolve_dataset_path(data_dir: Path, rel_path: str) -> Path:
    root = data_dir.resolve()
    raw = data_dir / rel_path
    if raw.is_symlink() or raw.is_junction():
        raise NotFoundError("training_dataset_not_found", "Training dataset not found.")
    resolved = raw.resolve()
    if not resolved.is_relative_to(root) or not resolved.is_file():
        raise NotFoundError("training_dataset_not_found", "Training dataset not found.")
    return resolved


def _adapter_output_dir(data_dir: Path, run_id: UUID) -> Path:
    """Return a confined directory `<data dir>/adapters/<run_id>`."""
    adapters_root = (data_dir / ADAPTERS_FOLDER).resolve()
    target = (adapters_root / str(run_id)).resolve()
    if not target.is_relative_to(adapters_root) or target == adapters_root:
        raise DomainError(
            "artifact_outside_data_dir", "The adapter output is outside the data dir."
        )
    return target


def _recipe_hash(base_model: str, dataset_id: UUID, data: TrainingCreate) -> str:
    payload = json.dumps(
        {
            "baseModel": base_model,
            "datasetId": str(dataset_id),
            "method": data.method,
            "rank": data.rank,
            "alpha": data.alpha,
            "learningRate": data.learning_rate,
            "epochs": data.epochs,
            "batchSize": data.batch_size,
            "maxSeqLength": data.max_seq_length,
            "maxSteps": data.max_steps,
            "seed": data.seed,
        },
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


async def require_no_live_training(
    core_session: AsyncSession, runner: JobRunner, owner_id: UUID
) -> None:
    """Allow only one live (queued or running) training job per user."""
    live = await core_session.scalars(
        select(Job.id).where(
            Job.owner_id == owner_id,
            Job.kind == KIND,
            Job.status.in_((JobStatus.QUEUED, JobStatus.RUNNING)),
        )
    )
    if any(runner.is_active(job_id) for job_id in live):
        raise ConflictError(
            "training_running", "A training job of yours is still running."
        )


async def _find_artifact(
    session: AsyncSession, owner_id: UUID, sha256: str
) -> Artifact | None:
    return await session.scalar(
        select(Artifact).where(Artifact.owner_id == owner_id, Artifact.sha256 == sha256)
    )


async def _register_adapter_artifact(
    session: AsyncSession,
    data_dir: Path,
    owner_id: UUID,
    base_model: str,
    method: str,
    recipe_hash: str,
    output_dir: Path,
) -> Artifact:
    if output_dir.is_symlink() or output_dir.is_junction():
        raise DomainError("artifact_unsafe", "The adapter folder path is a link.")
    resolved = output_dir.resolve()
    root = data_dir.resolve()
    if not resolved.is_relative_to(root):
        raise DomainError(
            "artifact_outside_data_dir", "The adapter is outside the data directory."
        )
    digest = hash_artifact(resolved)
    rel = resolved.relative_to(root).as_posix()
    existing = await _find_artifact(session, owner_id, digest.sha256)
    if existing is None:
        artifact = Artifact(
            owner_id=owner_id,
            source_model=base_model,
            method=method,
            format=ADAPTER_FORMAT,
            recipe_hash=recipe_hash,
            path=rel,
            size_bytes=digest.size_bytes,
            sha256=digest.sha256,
            is_folder=digest.is_folder,
        )
        session.add(artifact)
        try:
            await session.commit()
            return artifact
        except IntegrityError:
            await session.rollback()
            existing = await _find_artifact(session, owner_id, digest.sha256)
            if existing is None:
                raise
    if existing.path != rel:
        shutil.rmtree(resolved, ignore_errors=True)
    return existing


async def _update_run(
    lab_maker: async_sessionmaker[AsyncSession],
    run_id: UUID,
    **values: object,
) -> None:
    async with lab_maker() as session:
        await session.execute(
            update(TrainingRun).where(TrainingRun.id == run_id).values(**values)
        )
        await session.commit()


def _cleanup_dir(path: Path) -> None:
    shutil.rmtree(path, ignore_errors=True)


def _make_handler(
    lab_maker: async_sessionmaker[AsyncSession],
    trainer: Trainer,
    data_dir: Path,
    owner_id: UUID,
    run_id: UUID,
    base_model: str,
    recipe_hash: str,
    spec: TrainSpec,
) -> JobHandler:
    """Build the synchronous job handler executed by `JobRunner`."""

    async def _finish_success(outcome: TrainOutcome, duration: int) -> None:
        async with lab_maker() as session:
            artifact = await _register_adapter_artifact(
                session,
                data_dir,
                owner_id,
                base_model,
                spec.method,
                recipe_hash,
                spec.output_dir,
            )
            await session.execute(
                update(TrainingRun)
                .where(TrainingRun.id == run_id)
                .values(
                    status="succeeded",
                    final_loss=outcome.final_loss,
                    duration_seconds=duration,
                    adapter_artifact_id=artifact.id,
                    error_code=None,
                    message=None,
                )
            )
            await session.commit()

    def handler(ctx: JobContext) -> None:
        started = time.monotonic()
        asyncio.run(_update_run(lab_maker, run_id, status="running"))
        try:
            outcome = trainer.train(spec, ctx)
            duration = int(time.monotonic() - started)
            if ctx.is_cancelled():
                _cleanup_dir(spec.output_dir)
                asyncio.run(
                    _update_run(
                        lab_maker,
                        run_id,
                        status="cancelled",
                        duration_seconds=duration,
                        message="Training cancelled.",
                    )
                )
                return
            ctx.log(
                json.dumps(
                    {
                        "done": {
                            "steps": outcome.steps,
                            "finalLoss": outcome.final_loss,
                        }
                    }
                )
            )
            asyncio.run(_finish_success(outcome, duration))
        except DomainError as error:
            duration = int(time.monotonic() - started)
            _cleanup_dir(spec.output_dir)
            if ctx.is_cancelled():
                asyncio.run(
                    _update_run(
                        lab_maker,
                        run_id,
                        status="cancelled",
                        duration_seconds=duration,
                        message="Training cancelled.",
                    )
                )
                return
            asyncio.run(
                _update_run(
                    lab_maker,
                    run_id,
                    status="failed",
                    error_code=error.code,
                    message=error.message[:500],
                    duration_seconds=duration,
                )
            )
            raise JobFailure(error.code, error.message) from None
        except Exception as error:  # noqa: BLE001  # never leak host paths or traces
            duration = int(time.monotonic() - started)
            _cleanup_dir(spec.output_dir)
            if ctx.is_cancelled():
                asyncio.run(
                    _update_run(
                        lab_maker,
                        run_id,
                        status="cancelled",
                        duration_seconds=duration,
                        message="Training cancelled.",
                    )
                )
                return
            logger.warning("Training job failed: %s", type(error).__name__)
            code = "training_failed"
            message = "Training failed."
            asyncio.run(
                _update_run(
                    lab_maker,
                    run_id,
                    status="failed",
                    error_code=code,
                    message=message,
                    duration_seconds=duration,
                )
            )
            raise JobFailure(code, message) from None

    return handler


async def start_training(
    core_session: AsyncSession,
    lab_maker: async_sessionmaker[AsyncSession],
    runner: JobRunner,
    trainer: Trainer,
    probe: HardwareProbe,
    store: ProfileStore,
    bandwidth_table: Mapping[str, float],
    data_dir: Path,
    owner_id: UUID,
    data: TrainingCreate,
) -> Job:
    """Validate inputs, create the run and job, and queue training."""
    model_dir = _resolve_base_model(data_dir, owner_id, data.base_model)
    async with lab_maker() as lab_session:
        dataset = await datasets.get_dataset(lab_session, owner_id, data.dataset_id)
    dataset_path = _resolve_dataset_path(data_dir, dataset.path)
    target = resolve_machine_target(data.machine_id)
    verdict = gate.training_gate(
        probe, store, bandwidth_table, data.method, data.machine_id
    )
    if not verdict.allowed:
        raise ConflictError(
            "hardware_insufficient",
            verdict.reason or "Hardware does not meet training requirements.",
        )
    if data.alpha > 8 * data.rank:
        raise UnprocessableError(
            "alpha_rank_invalid",
            "Alpha must be at most 8 times the rank.",
        )
    trainer.check_dependencies(data.method)
    await require_no_live_training(core_session, runner, owner_id)

    run_id = uuid.uuid4()
    output_dir = _adapter_output_dir(data_dir, run_id)
    spec = TrainSpec(
        model_dir=model_dir,
        dataset_path=dataset_path,
        output_dir=output_dir,
        method=data.method,
        rank=data.rank,
        alpha=data.alpha,
        learning_rate=data.learning_rate,
        epochs=data.epochs,
        batch_size=data.batch_size,
        max_seq_length=data.max_seq_length,
        max_steps=data.max_steps,
        seed=data.seed,
    )
    recipe_hash = _recipe_hash(data.base_model, data.dataset_id, data)
    handler = _make_handler(
        lab_maker,
        trainer,
        data_dir,
        owner_id,
        run_id,
        data.base_model,
        recipe_hash,
        spec,
    )

    job, bound_handler = await jobs_service.create_job(
        core_session,
        owner_id,
        KIND,
        target.id,
        {KIND: handler},
        resolve_machine_target,
    )
    try:
        async with lab_maker() as lab_session:
            row = TrainingRun(
                id=run_id,
                owner_id=owner_id,
                job_id=job.id,
                base_model=data.base_model,
                dataset_id=data.dataset_id,
                machine_id=job.machine_id,
                method=data.method,
                rank=data.rank,
                alpha=data.alpha,
                learning_rate=data.learning_rate,
                epochs=data.epochs,
                batch_size=data.batch_size,
                max_seq_length=data.max_seq_length,
                max_steps=data.max_steps,
                seed=data.seed,
                status="queued",
            )
            lab_session.add(row)
            await lab_session.commit()
    except Exception:
        await jobs_service.cancel_job(core_session, owner_id, job.id)
        raise

    runner.submit(bound_handler, job.id, job.machine_id)
    return job


async def list_runs(
    session: AsyncSession, owner_id: UUID, limit: int, offset: int
) -> TrainingRunList:
    """The owner's training runs, newest first."""
    total = await session.scalar(
        select(func.count())
        .select_from(TrainingRun)
        .where(TrainingRun.owner_id == owner_id)
    )
    rows = await session.scalars(
        select(TrainingRun)
        .where(TrainingRun.owner_id == owner_id)
        .order_by(TrainingRun.created_at.desc(), TrainingRun.id)
        .limit(limit)
        .offset(offset)
    )
    return TrainingRunList(
        items=[_to_read(row) for row in rows],
        total=total or 0,
    )


async def get_run(
    session: AsyncSession, owner_id: UUID, run_id: UUID
) -> TrainingRunRead:
    """One training run owned by `owner_id`, or 404."""
    row = await session.scalar(
        select(TrainingRun).where(
            TrainingRun.id == run_id,
            TrainingRun.owner_id == owner_id,
        )
    )
    if row is None:
        raise NotFoundError("training_run_not_found", "Training run not found.")
    return _to_read(row)

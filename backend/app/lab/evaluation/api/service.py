"""Run a benchmark on an artifact and compare the stored results of two artifacts."""

import asyncio
import hashlib
import json
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Protocol
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, DomainError, NotFoundError
from app.lab.artifacts.models import Artifact
from app.lab.evaluation.api.schemas import EvaluationComparison, KpiDeltaRead
from app.lab.evaluation.repro.env import EngineInfo, EnvSources, build_env, env_hash
from app.lab.evaluation.results.compare import Target, compare_targets
from app.lab.evaluation.results.records import MeasureRecord
from app.lab.evaluation.results.service import store_records

if TYPE_CHECKING:  # lm-eval is the optional `eval` extra: not imported at start-up
    from app.lab.evaluation.benchmarks.runner import BenchmarkRun, TaskResult

_UNPINNED = "unpinned"
_Z95 = 1.96  # normal approximation of the 95 % interval around an accuracy


class ProgressJob(Protocol):
    def log(self, line: str) -> None: ...

    def is_cancelled(self) -> bool: ...


class BenchmarkRunner(Protocol):
    def run(
        self,
        artifact: Path,
        benchmark: str,
        limit: int | None,
        data_dir: Path,
        job: ProgressJob,
    ) -> "BenchmarkRun":
        """Prepare the data of `benchmark` and score the artifact on it."""
        ...


class LmEvalRunner:
    """The real runner: lm-eval over a transformers folder (not run in tests)."""

    def run(
        self,
        artifact: Path,
        benchmark: str,
        limit: int | None,
        data_dir: Path,
        job: ProgressJob,
    ) -> "BenchmarkRun":
        # imported here: torch and transformers are heavy and optional at start-up
        try:
            from app.lab.evaluation.benchmarks.prepare import prepare_benchmark_data
            from app.lab.evaluation.benchmarks.runner import run_benchmarks
            from app.lab.evaluation.sources.transformers_source import (
                TransformersLogitsSource,
            )
        except ImportError:
            raise DomainError(
                "eval_extra_missing",
                "The optional eval extra is not installed on this machine.",
            ) from None

        if not artifact.is_dir():
            raise DomainError(
                "evaluation_unsupported", "The model folder of the artifact is missing."
            )
        prepare_benchmark_data([benchmark], data_dir, job)
        source = TransformersLogitsSource(artifact)
        try:
            return run_benchmarks(source, [benchmark], limit, data_dir)
        finally:
            source.close()


async def find_artifact(
    session: AsyncSession, owner_id: UUID, artifact_id: UUID
) -> Artifact:
    row = await session.scalar(
        select(Artifact).where(
            Artifact.id == artifact_id, Artifact.owner_id == owner_id
        )
    )
    if row is None:
        raise NotFoundError("artifact_not_found", "Artifact not found.")
    return row


def _hash(data: object) -> str:
    text = json.dumps(data, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode()).hexdigest()


def _records(
    artifact: Artifact,
    task: "TaskResult",
    run: "BenchmarkRun",
    config_hash: str,
    env: str,
    now: datetime,
) -> list[MeasureRecord]:
    revision = task.dataset_revision or _UNPINNED
    catalog = _hash(
        {
            "lmEval": run.lm_eval_version,
            "task": task.name,
            "v": task.version,
            "dataset": task.dataset_ref,
            "revision": revision,
        }
    )
    measures = [("acc", task.acc, task.acc_stderr)]
    if task.acc_norm is not None:
        measures.append(("acc_norm", task.acc_norm, task.acc_norm_stderr))
    records = []
    for kpi_id, value, stderr in measures:
        half = None if stderr is None else _Z95 * stderr
        low = None if half is None else max(0.0, value - half)
        high = None if half is None else min(1.0, value + half)
        records.append(
            MeasureRecord(
                kpi_id=kpi_id,
                value=value,
                unit="fraction",
                ci_low=low,
                ci_high=high,
                n=task.examples,
                source="lm-eval",
                config_hash=config_hash,
                env_hash=env,
                catalog_hash=catalog,
                recorded_at=now,
                model_id=artifact.source_model,
                quantization=artifact.format,
                dataset=task.name,
                artifact_sha256=artifact.sha256,
                dataset_revision=revision,
            )
        )
    return records


async def run_evaluation(
    session: AsyncSession,
    runner: BenchmarkRunner,
    env_sources: EnvSources,
    data_dir: Path,
    owner_id: UUID,
    artifact_id: UUID,
    benchmark: str,
    limit: int | None,
    job: ProgressJob,
) -> None:
    """Score the artifact and store one record per measure."""
    artifact = await find_artifact(session, owner_id, artifact_id)
    try:  # the runner module needs the optional eval extra
        from app.lab.evaluation.benchmarks.runner import FEWSHOT, SEED
    except ImportError:
        raise DomainError(
            "eval_extra_missing", "The optional eval extra is not installed."
        ) from None
    # job.log runs its own event loop, so it must leave this one
    await asyncio.to_thread(job.log, f"Evaluating on {benchmark}")
    result = await asyncio.to_thread(
        runner.run, data_dir / artifact.path, benchmark, limit, data_dir, job
    )
    engine = EngineInfo("transformers", result.lm_eval_version, ())
    env = env_hash(asdict(build_env(env_sources, engine)))
    config = _hash(
        {
            "benchmark": benchmark,
            "limit": limit,
            "lmEval": result.lm_eval_version,
            "seed": SEED,
            "fewshot": FEWSHOT,
            "artifact": artifact.sha256,
        }
    )
    now = datetime.now(UTC)
    records = [
        r
        for task in result.tasks
        for r in _records(artifact, task, result, config, env, now)
    ]
    await store_records(session, owner_id, data_dir, records)
    await asyncio.to_thread(job.log, f"Stored {len(records)} records.")


async def compare_artifacts(
    session: AsyncSession,
    data_dir: Path,
    owner_id: UUID,
    left_id: UUID,
    right_id: UUID,
    dataset: str,
) -> EvaluationComparison:
    left = await find_artifact(session, owner_id, left_id)
    right = await find_artifact(session, owner_id, right_id)
    try:
        result = await compare_targets(
            session,
            owner_id,
            data_dir,
            Target(left.source_model, left.format, left.sha256),
            Target(right.source_model, right.format, right.sha256),
            dataset,
        )
    except DomainError as error:
        raise ConflictError(error.code, error.message) from None
    return EvaluationComparison(
        deltas=[
            KpiDeltaRead(
                kpi_id=d.kpi_id,
                unit=d.unit,
                left=d.left,
                right=d.right,
                difference=d.difference,
                relative=d.relative,
                intervals_overlap=d.intervals_overlap,
                warnings=list(d.warnings),
            )
            for d in result.deltas
        ],
        only_left=list(result.only_left),
        only_right=list(result.only_right),
    )

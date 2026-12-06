"""Run a benchmark on an artifact and compare the stored results of two artifacts."""

import asyncio
import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Protocol
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import (
    ConflictError,
    DomainError,
    NotFoundError,
    UnprocessableError,
)
from app.lab.artifacts.models import Artifact
from app.lab.downloads import service as downloads
from app.lab.downloads.store import DownloadStore
from app.lab.evaluation.api.schemas import (
    EvaluationComparison,
    KpiDeltaRead,
    Variant,
)
from app.lab.evaluation.repro.env import EngineInfo, EnvSources, build_env, env_hash
from app.lab.evaluation.results.compare import Target, compare_targets
from app.lab.evaluation.results.records import MeasureRecord
from app.lab.evaluation.results.service import query_for_owner, store_records
from app.lab.generation.service import resolve_model
from app.lab.training.runs import ADAPTER_FORMAT, adapter_base_model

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
        adapter: Path | None = None,
    ) -> "BenchmarkRun":
        """Prepare the data of `benchmark` and score the artifact on it.

        With `adapter`, `artifact` is the base model folder and the LoRA in
        `adapter` is scored on top of it.
        """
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
        adapter: Path | None = None,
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
        source = TransformersLogitsSource(artifact, adapter=adapter)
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


@dataclass(frozen=True)
class AdapterPair:
    """The base model folder an adapter was trained on, and the adapter folder."""

    base_model: str
    base: Path
    adapter: Path


def _is_link(path: Path) -> bool:
    return path.is_symlink() or path.is_junction()


def _not_downloaded() -> ConflictError:
    return ConflictError(
        "base_model_not_downloaded",
        "The base model of this adapter is not a finished download.",
    )


def _adapter_folder(data_dir: Path, rel: str) -> Path:
    raw = data_dir / rel
    if _is_link(raw):
        raise ConflictError("artifact_unsafe", "The adapter folder is a link.")
    resolved = raw.resolve()
    if not resolved.is_relative_to(data_dir.resolve()):
        raise ConflictError(
            "artifact_outside_data_dir", "The adapter is outside the data directory."
        )
    if not resolved.is_dir():
        raise ConflictError("evaluation_unsupported", "The adapter folder is missing.")
    return resolved


def _base_folder(data_dir: Path, owner_id: UUID, base_model: str) -> Path:
    """The owner's finished download of `base_model`, as training resolves it."""
    models_root = data_dir / "models"
    if _is_link(models_root.joinpath(*base_model.split("/"))):
        raise ConflictError("artifact_unsafe", "The base model folder is a link.")
    store = DownloadStore(data_dir)
    try:
        resolved = resolve_model(
            models_root,
            base_model,
            None,
            lambda model_id: downloads.finished_folder_size(store, owner_id, model_id),
        )
    except DomainError:
        raise _not_downloaded() from None
    return Path(resolved.ref)


async def adapter_pair(
    session: AsyncSession, data_dir: Path, owner_id: UUID, artifact: Artifact
) -> AdapterPair:
    """Base and adapter folders of an adapter artifact, both checked on disk."""
    base_model = await adapter_base_model(session, owner_id, artifact.id)
    if base_model is None:
        raise _not_downloaded()
    adapter = _adapter_folder(data_dir, artifact.path)
    return AdapterPair(
        base_model, _base_folder(data_dir, owner_id, base_model), adapter
    )


async def check_evaluation(
    session: AsyncSession,
    data_dir: Path,
    owner_id: UUID,
    artifact_id: UUID,
    include_base: bool,
) -> None:
    """Refuse, before any job starts, what the evaluation job could not run."""
    artifact = await find_artifact(session, owner_id, artifact_id)
    is_adapter = artifact.format == ADAPTER_FORMAT
    if include_base and not is_adapter:
        raise UnprocessableError(
            "include_base_unsupported", "Only an adapter has a base model to score."
        )
    if not artifact.is_folder:
        raise ConflictError(
            "evaluation_unsupported", "Only folder artifacts can be evaluated."
        )
    if is_adapter:
        await adapter_pair(session, data_dir, owner_id, artifact)


def _hash(data: object) -> str:
    text = json.dumps(data, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode()).hexdigest()


def _records(
    artifact: Artifact,
    quantization: str,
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
                quantization=quantization,
                dataset=task.name,
                artifact_sha256=artifact.sha256,
                dataset_revision=revision,
            )
        )
    return records


async def _score(
    session: AsyncSession,
    runner: BenchmarkRunner,
    env_sources: EnvSources,
    data_dir: Path,
    owner_id: UUID,
    artifact: Artifact,
    model: Path,
    adapter: Path | None,
    quantization: str,
    identity: dict[str, str],
    benchmark: str,
    limit: int | None,
    job: ProgressJob,
) -> None:
    """Run the benchmark on one model and store one record per measure."""
    try:  # the runner module needs the optional eval extra
        from app.lab.evaluation.benchmarks.runner import FEWSHOT, SEED
    except ImportError:
        raise DomainError(
            "eval_extra_missing", "The optional eval extra is not installed."
        ) from None
    result = await asyncio.to_thread(
        runner.run, model, benchmark, limit, data_dir, job, adapter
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
        | identity
    )
    now = datetime.now(UTC)
    records = [
        r
        for task in result.tasks
        for r in _records(artifact, quantization, task, result, config, env, now)
    ]
    await store_records(session, owner_id, data_dir, records)
    await asyncio.to_thread(job.log, f"Stored {len(records)} records.")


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
    include_base: bool = False,
) -> None:
    """Score the artifact (an adapter on its base model) and store the records.

    `include_base` first scores the adapter's base model alone, as variant `base`.
    """
    artifact = await find_artifact(session, owner_id, artifact_id)
    # job.log runs its own event loop, so it must leave this one
    if artifact.format != ADAPTER_FORMAT:
        await asyncio.to_thread(job.log, f"Evaluating on {benchmark}")
        await _score(
            session,
            runner,
            env_sources,
            data_dir,
            owner_id,
            artifact,
            data_dir / artifact.path,
            None,
            artifact.format,
            {},
            benchmark,
            limit,
            job,
        )
        return
    pair = await adapter_pair(session, data_dir, owner_id, artifact)
    if include_base:
        await asyncio.to_thread(job.log, f"Evaluating the base model on {benchmark}")
        identity = {"baseModel": pair.base_model, "variant": "base"}
        await _score(
            session,
            runner,
            env_sources,
            data_dir,
            owner_id,
            artifact,
            pair.base,
            None,
            "base",
            identity,
            benchmark,
            limit,
            job,
        )
        if await asyncio.to_thread(job.is_cancelled):
            return
    await asyncio.to_thread(job.log, f"Evaluating base model + adapter on {benchmark}")
    identity = {"baseModel": pair.base_model, "variant": ADAPTER_FORMAT}
    await _score(
        session, runner, env_sources, data_dir, owner_id, artifact,
        pair.base, pair.adapter, ADAPTER_FORMAT, identity, benchmark, limit, job,
    )  # fmt: skip


async def _target(
    session: AsyncSession,
    data_dir: Path,
    owner_id: UUID,
    artifact: Artifact,
    variant: Variant,
    dataset: str,
) -> Target:
    if variant == "artifact":
        return Target(artifact.source_model, artifact.format, artifact.sha256)
    target = Target(artifact.source_model, "base", artifact.sha256)
    if artifact.format != ADAPTER_FORMAT or not await query_for_owner(
        session,
        owner_id,
        data_dir,
        model_id=target.model_id,
        quantization=target.quantization,
        dataset=dataset,
        artifact_sha256=target.artifact_sha256,
    ):
        raise ConflictError(
            "variant_unavailable", "The base model of this artifact was never scored."
        )
    return target


async def compare_artifacts(
    session: AsyncSession,
    data_dir: Path,
    owner_id: UUID,
    left_id: UUID,
    right_id: UUID,
    dataset: str,
    left_variant: Variant = "artifact",
    right_variant: Variant = "artifact",
) -> EvaluationComparison:
    left = await find_artifact(session, owner_id, left_id)
    right = await find_artifact(session, owner_id, right_id)
    left_target = await _target(
        session, data_dir, owner_id, left, left_variant, dataset
    )
    right_target = await _target(
        session, data_dir, owner_id, right, right_variant, dataset
    )
    try:
        result = await compare_targets(
            session, owner_id, data_dir, left_target, right_target, dataset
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

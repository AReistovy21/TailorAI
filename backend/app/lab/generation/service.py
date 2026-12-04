"""Answer a prompt with an engine, as a job: tokens as log lines, measured speed."""

import json
import logging
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError, UnprocessableError
from app.core.jobs.models import Job, JobStatus
from app.core.jobs.runner import JobFailure, JobHandler, JobRunner
from app.lab.downloads.paths import UnsafePathError, safe_destination, safe_folder
from app.lab.engines.capabilities import EngineSpec
from app.lab.engines.contract import GenerationRequest, InferenceEngine
from app.lab.engines.errors import EngineNotInstalledError
from app.lab.engines.registry import EngineRegistry
from app.lab.generation.constraints import Constraint
from app.lab.generation.domain import Measurement, ResolvedModel
from app.lab.hardware.domain import Gpu
from app.lab.hardware.probe import HardwareProbe
from app.lab.hardware.profile import record_measurement
from app.lab.hardware.store import ProfileStore

KIND = "generation"
# Job kinds that hold the engine: one of them live per user (P7.2 verified runs).
LIVE_GENERATION_KINDS: tuple[str, ...] = (KIND, "verified_generation")
MAX_LIVE_GENERATIONS = 2
# Held from the live-jobs check to the job's submit, so parallel requests cannot pass
# the limits; per process (one app process), shared with the verification routes.
LIVE_JOBS_LOCK = threading.Lock()
# Reading the job status is a database call: ask every few tokens, not every token.
CANCEL_CHECK_EVERY_TOKENS = 8
MIN_PATH_PARTS = 3  # org/name/file
FOLDER_PATH_PARTS = 2  # org/name: a downloaded model folder
# Engines that talk to a server declare this format: they take a served name.
SERVER_FORMAT = "server-defined"
# Formats loaded from a model folder (weights, config, tokenizer), not one file.
FOLDER_FORMATS = frozenset({"safetensors", "awq", "gptq", "fp8"})
# Share of the model file that must appear as used VRAM to say it ran on the GPU.
MIN_VRAM_SHARE = 0.5

# The model ended its answer at once (often a raw prompt to an Instruct model).
EMPTY_ANSWER = "empty_answer"

logger = logging.getLogger(__name__)


class GenerationContext(Protocol):
    """What a generation needs of a job context (a fake in tests)."""

    def log(self, line: str) -> None: ...

    def set_progress(self, percent: int, message: str | None = None) -> None: ...

    def is_cancelled(self) -> bool: ...


def require_engine(registry: EngineRegistry, name: str) -> EngineSpec:
    specs = [spec for spec in registry.specs() if spec.name == name]
    if not specs:
        raise NotFoundError("engine_not_found", f"Unknown engine {name}.")
    if not registry.is_installed(name):
        raise EngineNotInstalledError(name)
    return specs[-1]


def constrain(
    spec: EngineSpec, request: GenerationRequest, constraint: Constraint
) -> GenerationRequest:
    """The request bound to the constraint's grammar; refused when the engine cannot."""
    grammar = constraint.gbnf()
    if not spec.capabilities.supports_grammar:
        raise UnprocessableError(
            "constraint_not_supported",
            f"The engine {spec.name} cannot constrain its output.",
        )
    return replace(request, grammar=grammar)


def _is_folder(model_file: str) -> bool:
    return len(model_file.split("/")) == FOLDER_PATH_PARTS


def check_model_kind(
    spec: EngineSpec, model_file: str | None, model_name: str | None
) -> None:
    """A server engine takes only a name, a file engine a file, a folder one a folder;
    an engine that serves its own model may take nothing.

    Otherwise a free name would reach `--model` as a host path, a host path would be
    sent to a server, or an engine would be started on weights it cannot read.
    """
    formats = spec.capabilities.weight_formats
    if model_file is None and model_name is None:
        allowed = spec.capabilities.serves_own_model
    elif model_file is None:
        allowed = SERVER_FORMAT in formats
    elif _is_folder(model_file):
        allowed = bool(formats & FOLDER_FORMATS)
    else:
        allowed = bool(formats - FOLDER_FORMATS - {SERVER_FORMAT})
    if not allowed:
        raise UnprocessableError(
            "invalid_model_kind", "This engine does not take that kind of model."
        )


async def require_no_live_generation(
    session: AsyncSession,
    runner: JobRunner,
    owner_id: uuid.UUID,
    kinds: tuple[str, ...] = LIVE_GENERATION_KINDS,
) -> None:
    """Refuse a new generation while `MAX_LIVE_GENERATIONS` jobs of `kinds` of the
    owner are live."""
    # Atomic only when the caller holds LIVE_JOBS_LOCK until the job is submitted.
    live = await session.scalars(
        select(Job.id).where(
            Job.owner_id == owner_id,
            Job.kind.in_(kinds),
            Job.status.in_((JobStatus.QUEUED, JobStatus.RUNNING)),
        )
    )
    if sum(1 for job_id in live if runner.is_active(job_id)) >= MAX_LIVE_GENERATIONS:
        raise ConflictError(
            "generation_running",
            f"{MAX_LIVE_GENERATIONS} generations of yours are still running.",
        )


def resolve_model(
    models_root: Path,
    model_file: str | None,
    model_name: str | None,
    finished_folder_size: Callable[[str], int | None] | None,
) -> ResolvedModel:
    """A downloaded file or folder under the models folder, or a served name;
    neither gives an empty ref (the engine serves its own model).

    `finished_folder_size(model_id)` gives the size of the user's finished download
    of that folder, None when there is none: a folder half downloaded never loads.
    Pass None where only files are taken: a folder is then an invalid model file.
    """
    if model_name is not None:
        return ResolvedModel(model_name, None)
    if model_file is None:
        return ResolvedModel("", None)
    if _is_folder(model_file):
        if finished_folder_size is None:
            raise _invalid_model_file()
        return _resolve_folder(models_root, model_file, finished_folder_size)
    parts = model_file.split("/")
    try:
        if len(parts) < MIN_PATH_PARTS:
            raise UnsafePathError("model file needs org/name/file")
        path = safe_destination(models_root, "/".join(parts[:2]), "/".join(parts[2:]))
    except UnsafePathError:
        raise _invalid_model_file() from None
    if not path.is_file():
        raise _not_downloaded()
    return ResolvedModel(str(path), path.stat().st_size)


def _resolve_folder(
    models_root: Path, model_id: str, finished_size: Callable[[str], int | None]
) -> ResolvedModel:
    try:
        path = safe_folder(models_root, model_id)
    except UnsafePathError:
        raise _invalid_model_file() from None
    size = finished_size(model_id)
    if size is None or not path.is_dir():
        raise _not_downloaded()
    return ResolvedModel(str(path), size)


def _invalid_model_file() -> UnprocessableError:
    return UnprocessableError("invalid_model_file", "The model file path is not valid.")


def _not_downloaded() -> NotFoundError:
    return NotFoundError("model_file_not_found", "The model file is not downloaded.")


def stream_reply(
    ctx: GenerationContext,
    engine: InferenceEngine,
    request: GenerationRequest,
    clock: Callable[[], float],
) -> Measurement:
    count, first, last, percent = 0, None, 0.0, -1
    stream = engine.stream(request)
    try:
        for event in stream:
            if count % CANCEL_CHECK_EVERY_TOKENS == 0 and ctx.is_cancelled():
                break
            last = clock()
            first = last if first is None else first
            ctx.log(json.dumps({"text": event.text}))
            count += 1
            new_percent = min(99, count * 100 // request.max_tokens)
            if new_percent != percent:
                percent = new_percent
                ctx.set_progress(percent)
    finally:
        stream.close()
    speed = None
    if first is not None and count >= 2 and last > first:
        speed = (count - 1) / (last - first)
    return Measurement(count, speed)


def run_generation(
    ctx: GenerationContext,
    make_engine: Callable[[], InferenceEngine],
    request: GenerationRequest,
    model: ResolvedModel,
    probe: HardwareProbe,
    store: ProfileStore,
    clock: Callable[[], float] = time.monotonic,
) -> None:
    before = _biggest_gpu(probe)
    try:
        engine = make_engine()
    except EngineNotInstalledError as error:
        raise JobFailure(error.code, error.message) from None
    except Exception as error:  # noqa: BLE001  # the text may hold paths: never stored
        logger.warning("engine start failed: %s", type(error).__name__)
        raise JobFailure("engine_start_failed", "The engine could not start.") from None
    try:
        measurement = stream_reply(ctx, engine, request, clock)
        calibrated = _calibrate(probe, store, model, measurement, before)
        done: dict[str, object] = {
            "tokens": measurement.tokens,
            "tokensPerSecond": measurement.tokens_per_second,
            "calibrated": calibrated,
        }
        if measurement.tokens == 0:
            done["warning"] = EMPTY_ANSWER
        ctx.log(json.dumps({"done": done}))
    except Exception as error:  # noqa: BLE001  # the text may hold paths: never stored
        logger.warning("generation failed: %s", type(error).__name__)
        raise JobFailure(
            "generation_failed", "The engine failed while answering."
        ) from None
    finally:
        engine.close()


def _biggest_gpu(probe: HardwareProbe) -> Gpu | None:
    try:
        return max(probe.read().gpus, key=lambda g: g.vram_total_mb, default=None)
    except OSError:
        return None


def _calibrate(
    probe: HardwareProbe,
    store: ProfileStore,
    model: ResolvedModel,
    measurement: Measurement,
    before: Gpu | None,
) -> bool:
    """Recalibrate only when the weights really sit in VRAM (engine still loaded)."""
    speed, size = measurement.tokens_per_second, model.size_bytes
    if speed is None or size is None or before is None:
        return False
    if size > before.vram_total_mb * 1024**2:
        return False
    try:
        after = next((g for g in probe.read().gpus if g.name == before.name), None)
        if after is None:
            return False
        used = (before.vram_free_mb - after.vram_free_mb) * 1024**2
        if used < size * MIN_VRAM_SHARE:
            return False  # the model ran on the CPU or mostly off the GPU
        record_measurement(store, before.name, speed, size)
    except OSError:
        return False  # a reply that streamed fine must not fail on the calibration
    return True


def make_handler(
    registry: EngineRegistry,
    engine: str,
    context: int,
    request: GenerationRequest,
    model: ResolvedModel,
    probe: HardwareProbe,
    store: ProfileStore,
) -> JobHandler:
    def handler(ctx: GenerationContext) -> None:
        run_generation(
            ctx,
            lambda: registry.create(engine, model.ref, context),
            request,
            model,
            probe,
            store,
        )

    return handler

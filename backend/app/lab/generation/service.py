"""Answer a prompt with an engine, as a job: tokens as log lines, measured speed."""

import json
import time
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError, UnprocessableError
from app.core.jobs.models import Job, JobStatus
from app.core.jobs.runner import JobFailure, JobHandler, JobRunner
from app.lab.downloads.paths import UnsafePathError, safe_destination
from app.lab.engines.capabilities import EngineSpec
from app.lab.engines.contract import GenerationRequest, InferenceEngine
from app.lab.engines.errors import EngineNotInstalledError
from app.lab.engines.registry import EngineRegistry
from app.lab.generation.domain import Measurement, ResolvedModel
from app.lab.hardware.domain import Gpu
from app.lab.hardware.probe import HardwareProbe
from app.lab.hardware.profile import record_measurement
from app.lab.hardware.store import ProfileStore

KIND = "generation"
# Reading the job status is a database call: ask every few tokens, not every token.
CANCEL_CHECK_EVERY_TOKENS = 8
MIN_PATH_PARTS = 3  # org/name/file
# Engines that talk to a server declare this format: they take a served name.
SERVER_FORMAT = "server-defined"
# Share of the model file that must appear as used VRAM to say it ran on the GPU.
MIN_VRAM_SHARE = 0.5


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


def check_model_kind(
    spec: EngineSpec, model_file: str | None, model_name: str | None
) -> None:
    """A file engine takes only a downloaded file; a server engine only a name.

    Otherwise a free name would reach `--model` as a host path, or a host path
    would be sent to a server.
    """
    takes_name = SERVER_FORMAT in spec.capabilities.weight_formats
    if takes_name != (model_name is not None):
        raise UnprocessableError(
            "invalid_model_kind", "This engine does not take that kind of model."
        )


async def require_no_live_generation(
    session: AsyncSession, runner: JobRunner, owner_id: uuid.UUID
) -> None:
    # shortcut: check then create is not atomic, two simultaneous requests can both
    # pass; upgrade with a claim like ActiveDownloads if that matters.
    live = await session.scalars(
        select(Job.id).where(
            Job.owner_id == owner_id,
            Job.kind == KIND,
            Job.status.in_((JobStatus.QUEUED, JobStatus.RUNNING)),
        )
    )
    if any(runner.is_active(job_id) for job_id in live):
        raise ConflictError(
            "generation_running", "A generation of yours is still running."
        )


def resolve_model(
    models_root: Path, model_file: str | None, model_name: str | None
) -> ResolvedModel:
    """A downloaded file under the models folder, or the name a local server serves."""
    if model_name is not None:
        return ResolvedModel(model_name, None)
    parts = (model_file or "").split("/")
    try:
        if len(parts) < MIN_PATH_PARTS:
            raise UnsafePathError("model file needs org/name/file")
        path = safe_destination(models_root, "/".join(parts[:2]), "/".join(parts[2:]))
    except UnsafePathError:
        raise UnprocessableError(
            "invalid_model_file", "The model file path is not valid."
        ) from None
    if not path.is_file():
        raise NotFoundError("model_file_not_found", "The model file is not downloaded.")
    return ResolvedModel(str(path), path.stat().st_size)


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
    except Exception:  # noqa: BLE001  # the text may hold paths: never stored
        raise JobFailure("engine_start_failed", "The engine could not start.") from None
    try:
        measurement = stream_reply(ctx, engine, request, clock)
        calibrated = _calibrate(probe, store, model, measurement, before)
        done = {
            "tokens": measurement.tokens,
            "tokensPerSecond": measurement.tokens_per_second,
            "calibrated": calibrated,
        }
        ctx.log(json.dumps({"done": done}))
    except Exception:  # noqa: BLE001  # the text may hold paths: never stored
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

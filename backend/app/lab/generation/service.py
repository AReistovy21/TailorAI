"""Answer a prompt with an engine, as a job: tokens as log lines, measured speed."""

import json
import time
from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from app.core.errors import NotFoundError, UnprocessableError
from app.core.jobs.runner import JobFailure, JobHandler
from app.lab.downloads.paths import UnsafePathError, safe_destination
from app.lab.engines.contract import GenerationRequest, InferenceEngine
from app.lab.engines.errors import EngineNotInstalledError
from app.lab.engines.registry import EngineRegistry
from app.lab.generation.domain import Measurement, ResolvedModel
from app.lab.hardware.probe import HardwareProbe
from app.lab.hardware.profile import record_measurement
from app.lab.hardware.store import ProfileStore

KIND = "generation"
# Reading the job status is a database call: ask every few tokens, not every token.
CANCEL_CHECK_EVERY_TOKENS = 8
MIN_PATH_PARTS = 3  # org/name/file


class GenerationContext(Protocol):
    """What a generation needs of a job context (a fake in tests)."""

    def log(self, line: str) -> None: ...

    def set_progress(self, percent: int, message: str | None = None) -> None: ...

    def is_cancelled(self) -> bool: ...


def require_engine(registry: EngineRegistry, name: str) -> None:
    if not any(spec.name == name for spec in registry.specs()):
        raise NotFoundError("engine_not_found", f"Unknown engine {name}.")
    if not registry.is_installed(name):
        raise EngineNotInstalledError(name)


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
    try:
        engine = make_engine()
    except EngineNotInstalledError as error:
        raise JobFailure(error.code, error.message) from None
    except Exception:  # noqa: BLE001  # the text may hold paths: never stored
        raise JobFailure("engine_start_failed", "The engine could not start.") from None
    try:
        measurement = stream_reply(ctx, engine, request, clock)
        calibrated = _calibrate(probe, store, model, measurement)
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


def _calibrate(
    probe: HardwareProbe,
    store: ProfileStore,
    model: ResolvedModel,
    measurement: Measurement,
) -> bool:
    speed, size = measurement.tokens_per_second, model.size_bytes
    if speed is None or size is None:
        return False
    # shortcut: assumes the whole model ran on the biggest GPU when it fits in its
    # VRAM; upgrade when the engine reports how many layers it offloaded.
    gpu = max(probe.read().gpus, key=lambda g: g.vram_total_mb, default=None)
    if gpu is None or size > gpu.vram_total_mb * 1024**2:
        return False
    record_measurement(store, gpu.name, speed, size)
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

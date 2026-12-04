"""Run verification gates over code, and the generate-verify-retry loop, as jobs."""

import json
import logging
import re
import shutil
import time
import uuid
from collections.abc import Callable, Iterable
from dataclasses import asdict, replace
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, ServiceUnavailableError, UnprocessableError
from app.core.jobs.models import Job, JobStatus
from app.core.jobs.runner import JobFailure, JobHandler, JobRunner
from app.lab.downloads.paths import UnsafePathError
from app.lab.engines.contract import GenerationRequest, InferenceEngine
from app.lab.engines.errors import EngineNotInstalledError
from app.lab.engines.registry import EngineRegistry
from app.lab.generation.domain import ResolvedModel
from app.lab.generation.service import GenerationContext, stream_reply
from app.lab.sandbox.service import Sandbox
from app.lab.verification.gates import (
    CODE_FILE,
    GATE_ORDER,
    GATES,
    SANDBOX_GATES,
    CancellableSandbox,
    GateContext,
    GateName,
    GateResult,
    Language,
)

KIND_VERIFICATION = "verification"
KIND_VERIFIED_GENERATION = "verified_generation"
MESSAGE_MAX_CHARS = 4000
DONE_CODE_MAX = 12000
# The job runner cuts log lines at 16000 characters; JSON escapes can grow the code.
DONE_LINE_MAX = 15000
MAX_TEMPERATURE = 1.0
MAX_LIVE_VERIFICATIONS = 2
# Fresh per-run workdirs live here, under the data directory.
WORKDIRS = "verifications"

_FENCE = re.compile(r"```[^\n`]*\n(.*?)```", re.DOTALL)

type ShouldCancel = Callable[[], bool]
# Runs the gates over one piece of code; the job's cancel check stops a sandbox run.
type Check = Callable[[str, ShouldCancel], list[GateResult]]

logger = logging.getLogger(__name__)


def require_gates_supported(language: Language, gates: Iterable[GateName]) -> None:
    """Lint and execute exist for Python only."""
    if language != "python" and SANDBOX_GATES & set(gates):
        raise UnprocessableError(
            "gate_not_supported", "Lint and execute are available for Python only."
        )


def require_sandbox(sandbox: Sandbox, gates: Iterable[GateName]) -> None:
    """Refuse before queueing a sandbox gate when the sandbox is not ready."""
    if not SANDBOX_GATES & set(gates):
        return
    status = sandbox.status()
    if not status.available:
        raise ConflictError(
            "sandbox_unavailable", status.reason or "The sandbox is not available."
        )


async def require_free_verification_slot(
    session: AsyncSession, runner: JobRunner, owner_id: uuid.UUID
) -> None:
    """Refuse a verification while `MAX_LIVE_VERIFICATIONS` of the owner are live."""
    # shortcut: check then create is not atomic (as the generation check), two
    # simultaneous requests can both pass; upgrade with a claim if that matters.
    live = await session.scalars(
        select(Job.id).where(
            Job.owner_id == owner_id,
            Job.kind == KIND_VERIFICATION,
            Job.status.in_((JobStatus.QUEUED, JobStatus.RUNNING)),
        )
    )
    if sum(1 for job_id in live if runner.is_active(job_id)) >= MAX_LIVE_VERIFICATIONS:
        raise ConflictError(
            "verification_running",
            f"{MAX_LIVE_VERIFICATIONS} verifications of yours are still running.",
        )


def run_gates(
    sandbox: CancellableSandbox,
    data_dir: Path,
    language: Language,
    code: str,
    gates: Iterable[GateName],
    timeout_seconds: int,
    should_cancel: ShouldCancel | None = None,
) -> list[GateResult]:
    """Run the asked gates in the fixed order, stopping at the first failure.

    The code is written to a fresh workdir under `data_dir`, deleted afterwards.
    Nothing is read back from it: the sandbox can plant links there.
    """
    asked = set(gates)
    workdir = data_dir / WORKDIRS / uuid.uuid4().hex
    workdir.mkdir(parents=True)
    try:
        # "x": create only, so the write never goes through an existing link
        with (workdir / CODE_FILE).open("x", encoding="utf-8", errors="replace") as f:
            f.write(code)
        ctx = GateContext(
            language, code, workdir, sandbox, timeout_seconds, should_cancel
        )
        results: list[GateResult] = []
        for name in (gate for gate in GATE_ORDER if gate in asked):
            result = GATES[name].check(ctx)
            results.append(replace(result, message=result.message[:MESSAGE_MAX_CHARS]))
            if not result.passed:
                break
        return results
    except (ServiceUnavailableError, UnsafePathError) as error:
        logger.warning("sandbox run refused: %s", type(error).__name__)
        raise JobFailure(
            "sandbox_unavailable", "The sandbox could not run the code."
        ) from None
    finally:
        shutil.rmtree(workdir)  # removes links, never follows them


def make_check(
    sandbox: CancellableSandbox,
    data_dir: Path,
    language: Language,
    gates: Iterable[GateName],
    timeout_seconds: int,
) -> Check:
    """`run_gates` bound to one request's sandbox, language, gates and timeout."""
    asked = tuple(gates)

    def check(code: str, should_cancel: ShouldCancel) -> list[GateResult]:
        return run_gates(
            sandbox, data_dir, language, code, asked, timeout_seconds, should_cancel
        )

    return check


def make_verification_handler(check: Check, code: str) -> JobHandler:
    """A job that logs one line per gate, then `done`; nothing after a cancel."""

    def handler(ctx: GenerationContext) -> None:
        results = check(code, ctx.is_cancelled)
        if ctx.is_cancelled():
            return
        for result in results:
            ctx.log(json.dumps(asdict(result)))
        failed = next((r.gate for r in results if not r.passed), None)
        ctx.log(json.dumps({"done": {"passed": failed is None, "failedGate": failed}}))

    return handler


def extract_code(answer: str) -> str:
    """The first fenced block of the answer, else the whole answer."""
    match = _FENCE.search(answer)
    return answer if match is None else match.group(1)


def attempt_temperature(start: float, step: float, retries: int) -> float:
    """Temperature after `retries` failed attempts, never above 1.0."""
    return round(min(MAX_TEMPERATURE, start + retries * step), 6)


class _Collector:
    """A generation context that keeps the tokens instead of logging them."""

    def __init__(self, ctx: GenerationContext) -> None:
        self._ctx = ctx
        self.parts: list[str] = []

    def log(self, line: str) -> None:
        self.parts.append(json.loads(line)["text"])

    def set_progress(self, percent: int, message: str | None = None) -> None:
        return

    def is_cancelled(self) -> bool:
        return self._ctx.is_cancelled()


def _answer(
    ctx: GenerationContext,
    engine: InferenceEngine,
    request: GenerationRequest,
    clock: Callable[[], float],
) -> str:
    collector = _Collector(ctx)
    try:
        stream_reply(collector, engine, request, clock)
    except Exception as error:  # noqa: BLE001  # the text may hold paths: never stored
        logger.warning("generation failed: %s", type(error).__name__)
        raise JobFailure(
            "generation_failed", "The engine failed while answering."
        ) from None
    return "".join(collector.parts)


def _start(make_engine: Callable[[], InferenceEngine]) -> InferenceEngine:
    try:
        return make_engine()
    except EngineNotInstalledError as error:
        raise JobFailure(error.code, error.message) from None
    except Exception as error:  # noqa: BLE001  # the text may hold paths: never stored
        logger.warning("engine start failed: %s", type(error).__name__)
        raise JobFailure("engine_start_failed", "The engine could not start.") from None


def run_verified_generation(
    ctx: GenerationContext,
    make_engine: Callable[[], InferenceEngine],
    request: GenerationRequest,
    check: Check,
    max_attempts: int,
    temperature_start: float,
    temperature_step: float,
    clock: Callable[[], float] = time.monotonic,
) -> None:
    """Generate and verify up to `max_attempts` times, warmer after each failure."""
    engine = _start(make_engine)
    try:
        passed, code, attempt = False, "", 0
        for attempt in range(1, max_attempts + 1):
            if ctx.is_cancelled():
                return
            temperature = attempt_temperature(
                temperature_start, temperature_step, attempt - 1
            )
            answer = _answer(
                ctx, engine, replace(request, temperature=temperature), clock
            )
            if ctx.is_cancelled():
                return
            code = extract_code(answer)
            results = check(code, ctx.is_cancelled)
            if ctx.is_cancelled():
                return
            passed = all(r.passed for r in results)
            ctx.log(
                json.dumps(
                    {
                        "attempt": attempt,
                        "temperature": temperature,
                        "gates": [asdict(r) for r in results],
                    }
                )
            )
            ctx.set_progress(min(99, attempt * 100 // max_attempts))
            if passed:
                break
        ctx.log(done_line(passed, attempt, code))
    finally:
        engine.close()


def done_line(passed: bool, attempts: int, code: str) -> str:
    """The closing log line, with `code` cut so the line stays valid JSON."""
    cut = code[:DONE_CODE_MAX]
    while True:
        done = {
            "passed": passed,
            "attempts": attempts,
            "code": cut,
            "codeTruncated": len(cut) < len(code),
        }
        line = json.dumps({"done": done}, ensure_ascii=False)
        if len(line) <= DONE_LINE_MAX:
            return line
        cut = cut[: len(cut) * DONE_LINE_MAX // len(line) - 1]


def make_verified_generation_handler(
    registry: EngineRegistry,
    engine: str,
    context: int,
    model: ResolvedModel,
    request: GenerationRequest,
    check: Check,
    max_attempts: int,
    temperature_start: float,
    temperature_step: float,
) -> JobHandler:
    """A job running `run_verified_generation` with an engine from the registry."""

    def handler(ctx: GenerationContext) -> None:
        run_verified_generation(
            ctx,
            lambda: registry.create(engine, model.ref, context),
            request,
            check,
            max_attempts,
            temperature_start,
            temperature_step,
        )

    return handler

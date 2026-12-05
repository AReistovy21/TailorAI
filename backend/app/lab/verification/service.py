"""Run verification gates over code, and the generate-verify-retry loop, as jobs."""

import json
import logging
import os
import re
import shutil
import stat
import threading
import time
import uuid
from collections.abc import Callable, Iterable
from dataclasses import replace
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, ServiceUnavailableError, UnprocessableError
from app.core.jobs import service as jobs_service
from app.core.jobs.models import Job, JobStatus
from app.core.jobs.runner import JobFailure, JobHandler, JobRunner
from app.lab.downloads.paths import UnsafePathError
from app.lab.engines.contract import GenerationRequest, InferenceEngine
from app.lab.engines.errors import EngineNotInstalledError
from app.lab.engines.registry import EngineRegistry
from app.lab.generation.domain import ResolvedModel
from app.lab.generation.service import (
    LIVE_JOBS_LOCK,
    GenerationContext,
    require_no_live_generation,
    stream_reply,
)
from app.lab.machines.target import resolve_machine_target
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
# The job runner cuts log lines at 16000 characters; JSON escapes can grow a text.
LOG_LINE_MAX = 15000
MAX_TEMPERATURE = 1.0
MAX_LIVE_VERIFICATIONS = 2
# Live jobs of all users that use the sandbox (lint or execute), in this process.
MAX_LIVE_SANDBOX_JOBS = 4
# Fresh per-run workdirs live here, under the data directory.
WORKDIRS = "verifications"
# A workdir older than this is a leftover of a crashed process.
STALE_WORKDIR_S = 3600
_WORKDIR_NAME = re.compile(r"^[0-9a-f]{32}$")
_LIVE = (JobStatus.QUEUED, JobStatus.RUNNING)
_SANDBOX_KINDS = (KIND_VERIFICATION, KIND_VERIFIED_GENERATION)
# Ids of the jobs queued with a sandbox gate: the jobs table does not store gates.
_SANDBOX_JOBS: set[uuid.UUID] = set()
_SWEEP_ONCE = threading.Lock()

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
    live = await session.scalars(
        select(Job.id).where(
            Job.owner_id == owner_id,
            Job.kind == KIND_VERIFICATION,
            Job.status.in_(_LIVE),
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
            ctx.log(gate_line(result))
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
    if ctx.is_cancelled():
        return  # cancelled while queued: never start the engine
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
            ctx.log(attempt_line(attempt, temperature, results))
            ctx.set_progress(min(99, attempt * 100 // max_attempts))
            if passed:
                break
        ctx.log(done_line(passed, attempt, code))
    finally:
        engine.close()


def fit_line(build: Callable[[list[str]], object], texts: list[str]) -> str:
    """JSON of `build(texts)` in at most `LOG_LINE_MAX` characters.

    Shortens the longest text until the line fits; texts are cut before encoding,
    so a JSON string is never cut in the middle.
    """
    # lone surrogates cannot be stored or streamed as UTF-8: they become "?"
    texts = [t.encode("utf-8", "replace").decode("utf-8") for t in texts]
    while True:
        line = json.dumps(build(texts), ensure_ascii=False)
        excess = len(line) - LOG_LINE_MAX
        longest = max(range(len(texts)), key=lambda i: len(texts[i]), default=None)
        if excess <= 0 or longest is None or not texts[longest]:
            return line  # nothing left to cut: the fixed part alone is small
        # each character removed takes at least one character off the line
        texts[longest] = texts[longest][: max(0, len(texts[longest]) - excess)]


def gate_line(result: GateResult) -> str:
    """The log line of one gate."""
    return fit_line(
        lambda t: {"gate": result.gate, "passed": result.passed, "message": t[0]},
        [result.message],
    )


def attempt_line(attempt: int, temperature: float, results: list[GateResult]) -> str:
    """The log line of one attempt of a verified generation."""
    return fit_line(
        lambda t: {
            "attempt": attempt,
            "temperature": temperature,
            "gates": [
                {"gate": r.gate, "passed": r.passed, "message": m}
                for r, m in zip(results, t, strict=True)
            ],
        },
        [r.message for r in results],
    )


def done_line(passed: bool, attempts: int, code: str) -> str:
    """The closing log line, with `code` cut so the line stays valid JSON."""
    return fit_line(
        lambda t: {
            "done": {
                "passed": passed,
                "attempts": attempts,
                "code": t[0],
                "codeTruncated": len(t[0]) < len(code),
            }
        },
        [code[:DONE_CODE_MAX]],
    )


async def _require_sandbox_capacity(session: AsyncSession, runner: JobRunner) -> None:
    live = await session.scalars(
        select(Job.id).where(Job.kind.in_(_SANDBOX_KINDS), Job.status.in_(_LIVE))
    )
    _SANDBOX_JOBS.intersection_update(j for j in _SANDBOX_JOBS if runner.is_active(j))
    if sum(1 for job_id in live if job_id in _SANDBOX_JOBS) >= MAX_LIVE_SANDBOX_JOBS:
        raise ConflictError(
            "sandbox_busy",
            f"{MAX_LIVE_SANDBOX_JOBS} sandbox jobs are already running: retry later.",
        )


async def _queue(
    session: AsyncSession,
    runner: JobRunner,
    owner_id: uuid.UUID,
    kind: str,
    machine_id: uuid.UUID | None,
    handler: JobHandler,
    uses_sandbox: bool,
) -> Job:
    job, handler = await jobs_service.create_job(
        session, owner_id, kind, machine_id, {kind: handler}, resolve_machine_target
    )
    # submitted under the lock: a job not yet active would not count as live
    runner.submit(handler, job.id, job.machine_id)
    if uses_sandbox:
        _SANDBOX_JOBS.add(job.id)
    return job


async def queue_verification(
    session: AsyncSession,
    runner: JobRunner,
    owner_id: uuid.UUID,
    machine_id: uuid.UUID | None,
    handler: JobHandler,
    uses_sandbox: bool,
) -> Job:
    """Check the owner's and the sandbox limits, then create and start the job.

    The checks and the creation hold `LIVE_JOBS_LOCK`, a per-process lock: with
    more than one app process the limits hold per process only.
    """
    with LIVE_JOBS_LOCK:
        await require_free_verification_slot(session, runner, owner_id)
        if uses_sandbox:
            await _require_sandbox_capacity(session, runner)
        return await _queue(
            session,
            runner,
            owner_id,
            KIND_VERIFICATION,
            machine_id,
            handler,
            uses_sandbox,
        )


async def queue_verified_generation(
    session: AsyncSession,
    runner: JobRunner,
    owner_id: uuid.UUID,
    machine_id: uuid.UUID | None,
    handler: JobHandler,
    uses_sandbox: bool,
) -> Job:
    """As `queue_verification`, with the owner's generation slots."""
    with LIVE_JOBS_LOCK:
        await require_no_live_generation(session, runner, owner_id)
        if uses_sandbox:
            await _require_sandbox_capacity(session, runner)
        return await _queue(
            session,
            runner,
            owner_id,
            KIND_VERIFIED_GENERATION,
            machine_id,
            handler,
            uses_sandbox,
        )


def needs_sandbox(gates: Iterable[GateName]) -> bool:
    """Whether any of the gates runs in the sandbox."""
    return bool(SANDBOX_GATES & set(gates))


def sweep_stale_workdirs(data_dir: Path, now: float) -> None:
    """Delete workdirs older than `STALE_WORKDIR_S`, left by a crashed process.

    Only real directories named as a run (32 hex characters); links are skipped.
    An entry another request removes meanwhile is skipped, never an error.
    """
    root = data_dir / WORKDIRS
    try:
        if not _is_real_dir(root.lstat(), root):
            return
        entries = list(root.iterdir())
    except OSError:
        return  # no workdirs yet
    for entry in entries:
        if not _WORKDIR_NAME.fullmatch(entry.name):
            continue
        try:
            info = entry.lstat()
            if _is_real_dir(info, entry) and info.st_mtime < now - STALE_WORKDIR_S:
                shutil.rmtree(entry)  # removes links inside, never follows them
        except OSError as error:
            logger.warning("stale workdir not removed: %s", type(error).__name__)


def _is_real_dir(info: os.stat_result, path: Path) -> bool:
    return stat.S_ISDIR(info.st_mode) and not path.is_junction()


def sweep_stale_workdirs_once(
    data_dir: Path, clock: Callable[[], float] = time.time
) -> None:
    """`sweep_stale_workdirs` at the first call of the process only."""
    if not _SWEEP_ONCE.acquire(blocking=False):
        return  # never released: the sweep runs once per process
    sweep_stale_workdirs(data_dir, clock())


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

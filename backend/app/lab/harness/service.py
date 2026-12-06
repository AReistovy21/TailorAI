"""Harness runs: status check, start as a job, list, get and events (P8.2)."""

import asyncio
import json
import logging
import re
import shutil
import threading
import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol, cast

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.errors import ConflictError, NotFoundError
from app.core.jobs import service as jobs_service
from app.core.jobs.models import Job, JobStatus
from app.core.jobs.runner import JobContext, JobFailure, JobHandler, JobRunner
from app.lab.downloads.paths import UnsafePathError
from app.lab.engines.adapters.openai_compatible.endpoint import (
    EndpointNotLocalError,
    validate_local_base_url,
)
from app.lab.engines.adapters.openai_compatible.engine import served_model
from app.lab.engines.manager.domain import EngineSession
from app.lab.harness.events import Event, EventParser, final_reason, log_line
from app.lab.harness.models import HarnessRun
from app.lab.harness.pi import (
    EXTENSION_PATH,
    PINNED_PI_VERSION,
    build_argv,
    build_env,
    build_models_json,
    shim_argv,
    write_models_json,
)
from app.lab.harness.process import HarnessRunner, drive
from app.lab.harness.schemas import (
    HarnessEventList,
    HarnessEventRead,
    HarnessReason,
    HarnessRunCreate,
    HarnessRunList,
    HarnessRunRead,
    HarnessRunStatus,
    HarnessStatusRead,
)
from app.lab.machines.target import resolve_machine_target
from app.lab.sandbox.service import SandboxStatus, validate_workdir

KIND = "harness"
HARNESS_FOLDER = "harness"
MINUTE_S = 60.0
# Events file of one run; `final` and `error` are still stored past it.
MAX_EVENTS_BYTES = 20 * 1024 * 1024
FALLBACK_MODEL = "default"
_ALWAYS_STORED = ("final", "error")
_LIVE = (JobStatus.QUEUED, JobStatus.RUNNING)
_REASON_MESSAGES: dict[HarnessReason, str] = {
    "harness_not_installed": "The harness (pi) is not installed.",
    "harness_version_mismatch": f"The harness must be pi {PINNED_PI_VERSION}.",
    "sandbox_unavailable": "The sandbox is not available: nothing runs without it.",
    "engine_not_running": "No engine is serving an OpenAI-compatible endpoint.",
}
# Job kinds that hold a user's one harness slot: a qualification (P8.5) runs its
# harness runs inside its own job.
SLOT_KINDS = (KIND, "qualification")
# Seed files of a run started by the backend (never by the public POST).
MAX_SEED_FILES = 16
MAX_SEED_BYTES = 64 * 1024
_SEED_NAME = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}$")
# shortcut: per process only (one app process), like training; upgrade to a
# database advisory lock if the app runs with several processes.
START_LOCK = threading.Lock()

logger = logging.getLogger(__name__)


class SandboxStatusSource(Protocol):
    def status(self) -> SandboxStatus: ...


class EngineSessions(Protocol):
    def list_sessions(self) -> list[EngineSession]: ...


@dataclass(frozen=True)
class Engine:
    """The OpenAI-compatible endpoint pi talks to: local session or remote engine."""

    base_url: str
    model: str | None = None  # None: asked from the engine
    # None: the local engine checks no key; never in a repr or a log
    api_key: str | None = field(default=None, repr=False)


@dataclass(frozen=True)
class RunPaths:
    """Folders and files of one run, all under `<data dir>/harness/<run id>`."""

    root: Path
    work: Path
    home: Path
    agent: Path
    events: Path


def local_engine(manager: EngineSessions) -> Engine | None:
    url = running_engine_url(manager)
    return None if url is None else Engine(url)


def running_engine_url(manager: EngineSessions) -> str | None:
    """Base URL of the engine the manager runs (as `/generate` uses), loopback only."""
    sessions = manager.list_sessions()
    if not sessions:
        return None
    try:
        return validate_local_base_url(sessions[-1].base_url)
    except EndpointNotLocalError:
        return None


def harness_status(
    harness: HarnessRunner, sandbox: SandboxStatusSource, engine: Engine | None
) -> HarnessStatusRead:
    """The reasons a run cannot start, in a fixed order; none means available."""
    version = harness.version()
    reasons: list[HarnessReason] = []
    if version is None:
        reasons.append("harness_not_installed")
    elif version != PINNED_PI_VERSION:
        reasons.append("harness_version_mismatch")
    sandbox_status = sandbox.status()
    if not sandbox_status.available:
        reasons.append("sandbox_unavailable")
    if engine is None:
        reasons.append("engine_not_running")
    return HarnessStatusRead(
        available=not reasons,
        reasons=reasons,
        harness_version=version,
        pinned_version=PINNED_PI_VERSION,
        sandbox_rootless=sandbox_status.rootless,
    )


async def require_no_live_run(
    core_session: AsyncSession,
    jobs: JobRunner,
    owner_id: uuid.UUID,
    kinds: Sequence[str] = SLOT_KINDS,
) -> None:
    """One live harness run (or qualification) per user."""
    live = await core_session.scalars(
        select(Job.id).where(
            Job.owner_id == owner_id, Job.kind.in_(kinds), Job.status.in_(_LIVE)
        )
    )
    if any(jobs.is_active(job_id) for job_id in live):
        raise ConflictError("harness_busy", "A harness run of yours is still running.")


def _check_seed_files(seed_files: Mapping[str, bytes]) -> None:
    """Plain file names only (no folder, drive or `..`), bounded in count and size."""
    if len(seed_files) > MAX_SEED_FILES:
        raise UnsafePathError("too many seed files")
    for name, data in seed_files.items():
        if not _SEED_NAME.fullmatch(name):
            raise UnsafePathError("unsafe seed file name")
        if len(data) > MAX_SEED_BYTES:
            raise UnsafePathError("seed file too large")


def write_seed_files(work: Path, seed_files: Mapping[str, bytes]) -> None:
    """Write checked seeds into `work`; create-only, so never through a link."""
    _check_seed_files(seed_files)
    for name, data in seed_files.items():
        with (work / name).open("xb") as f:
            f.write(data)


def _make_run_paths(
    data_dir: Path, run_id: uuid.UUID, seed_files: Mapping[str, bytes]
) -> RunPaths:
    """Create the confined folders of a new run, the work folder holding the seeds."""
    work = validate_workdir(data_dir, data_dir / HARNESS_FOLDER / str(run_id) / "work")
    root = work.parent
    root.mkdir(parents=True, exist_ok=False)  # a fresh folder, never reused
    work.mkdir()
    write_seed_files(work, seed_files)
    home = root / "home"
    home.mkdir()
    agent = root / "agent"
    agent.mkdir()
    events = root / "events.ndjson"
    events.touch(exist_ok=False)
    return RunPaths(root, work, home, agent, events)


def _now() -> datetime:
    return datetime.now(UTC)


async def _update_run(
    lab_maker: async_sessionmaker[AsyncSession], run_id: uuid.UUID, **values: object
) -> None:
    async with lab_maker() as session:
        await session.execute(
            update(HarnessRun).where(HarnessRun.id == run_id).values(**values)
        )
        await session.commit()


@dataclass
class _EventSink:
    """Appends normalized events to the run's file and one line each to the job log."""

    path: Path
    log: Callable[[str], None]
    parser: EventParser
    stored: int = 0
    written: int = 0
    final_reason: str | None = None
    kept_past_cap: set[str] = field(default_factory=set)
    capped: bool = False

    def __call__(self, line: bytes | None) -> None:
        event = self.parser.parse(line, _now())
        if event is None:
            return
        event["index"] = self.stored  # contiguous even when events are capped
        encoded = (json.dumps(event) + "\n").encode("utf-8")
        # sticky: once one event did not fit, later small ones do not sneak in
        self.capped = self.capped or self.written + len(encoded) > MAX_EVENTS_BYTES
        if self.capped:
            kind = str(event["type"])
            if kind not in _ALWAYS_STORED or kind in self.kept_past_cap:
                return  # past the cap: at most one `final` and one `error`
            self.kept_past_cap.add(kind)
        with self.path.open("ab") as f:
            f.write(encoded)
        self.written += len(encoded)
        self.stored += 1
        if event["type"] == "final":  # only a stored final decides the outcome
            self.final_reason = final_reason(event)
        self.log(log_line(event))


def _outcome(
    is_cancelled: bool, timed_out: bool, reason: str | None
) -> tuple[HarnessRunStatus, str | None]:
    """Status and error code; only a `final` with reason `completed` succeeds."""
    if is_cancelled:
        return "cancelled", None
    if timed_out:
        return "failed", "harness_timeout"
    if reason == "completed":
        return "succeeded", None
    return "failed", "harness_failed"


_FAILURE_MESSAGES: dict[str, str] = {
    "harness_timeout": "The harness run went past its time limit.",
    "harness_failed": "The harness did not complete the task.",
    "harness_start_failed": "The harness could not start.",
    "harness_error": "The harness run failed.",
}


def _make_handler(
    lab_maker: async_sessionmaker[AsyncSession],
    harness: HarnessRunner,
    run_id: uuid.UUID,
    paths: RunPaths,
    data_dir: Path,
    image: str,
    engine: Engine,
    host_env: Mapping[str, str],
    data: HarnessRunCreate,
) -> JobHandler:
    def run(ctx: JobContext, sink: _EventSink) -> tuple[HarnessRunStatus, str | None]:
        # the id can be a host path (llama-server): it only goes to the server
        model = engine.model or served_model(engine.base_url) or FALLBACK_MODEL
        models = build_models_json(engine.base_url, model, engine.api_key)
        write_models_json(paths.agent / "models.json", models)
        sandbox = shim_argv(data_dir, paths.work, image)
        env = build_env(paths.agent, paths.home, sandbox, host_env)
        argv = build_argv(EXTENSION_PATH, model, data.task)
        try:
            # cwd is the run folder: pi reads project resources from its cwd,
            # and the model can write the work folder
            process = harness.start(argv, env, paths.root)
        except OSError:
            return "failed", "harness_start_failed"
        result = drive(process, sink, data.max_minutes * MINUTE_S, ctx.is_cancelled)
        is_cancelled = result.cancelled or ctx.is_cancelled()
        return _outcome(is_cancelled, result.timed_out, sink.final_reason)

    def handler(ctx: JobContext) -> None:
        asyncio.run(_update_run(lab_maker, run_id, status="running"))
        sink = _EventSink(paths.events, ctx.log, EventParser())
        status: HarnessRunStatus
        code: str | None
        try:
            status, code = run(ctx, sink)
        except Exception as exc:  # noqa: BLE001  # the text may hold paths: never stored
            logger.warning("harness run failed: %s", type(exc).__name__)
            status, code = "failed", "harness_error"
        finally:
            shutil.rmtree(paths.home, ignore_errors=True)  # throwaway HOME
            # models.json holds the model id and the remote engine's key
            shutil.rmtree(paths.agent, ignore_errors=True)
        ctx.log(
            json.dumps(
                {
                    "done": {
                        "status": status,
                        "finalReason": sink.final_reason,
                        "events": sink.stored,
                        "malformedLines": sink.parser.malformed,
                        "unknownEvents": sink.parser.unknown,
                    }
                }
            )
        )
        # last write: a terminal row means the run wrote everything it will write
        asyncio.run(
            _update_run(
                lab_maker,
                run_id,
                status=status,
                final_reason=sink.final_reason,
                error_code=code,
                event_count=sink.stored,
                finished_at=_now(),
            )
        )
        if code is not None:
            raise JobFailure(code, _FAILURE_MESSAGES[code])

    return handler


async def start_run(
    core_session: AsyncSession,
    lab_maker: async_sessionmaker[AsyncSession],
    jobs: JobRunner,
    harness: HarnessRunner,
    sandbox: SandboxStatusSource,
    engine: Engine | None,
    data_dir: Path,
    image: str,
    host_env: Mapping[str, str],
    owner_id: uuid.UUID,
    data: HarnessRunCreate,
) -> HarnessRunRead:
    """Check every prerequisite, then create the run folders, the row and the job.

    Nothing starts without the sandbox, the pinned pi and a running engine.
    """
    return await _start(
        core_session,
        lab_maker,
        jobs,
        harness,
        sandbox,
        engine,
        data_dir,
        image,
        host_env,
        owner_id,
        data,
        {},
        SLOT_KINDS,
    )


async def start_seeded_run(
    core_session: AsyncSession,
    lab_maker: async_sessionmaker[AsyncSession],
    jobs: JobRunner,
    harness: HarnessRunner,
    sandbox: SandboxStatusSource,
    engine: Engine | None,
    data_dir: Path,
    image: str,
    host_env: Mapping[str, str],
    owner_id: uuid.UUID,
    data: HarnessRunCreate,
    seed_files: Mapping[str, bytes],
) -> HarnessRunRead:
    """As `start_run`, with `seed_files` written into the work folder before dsh.

    For a qualification (P8.5): its live job already holds the user's slot, so only
    another live harness run blocks this one. Unsafe seeds raise `UnsafePathError`
    before anything is created.
    """
    _check_seed_files(seed_files)
    return await _start(
        core_session,
        lab_maker,
        jobs,
        harness,
        sandbox,
        engine,
        data_dir,
        image,
        host_env,
        owner_id,
        data,
        seed_files,
        (KIND,),
    )


async def _start(
    core_session: AsyncSession,
    lab_maker: async_sessionmaker[AsyncSession],
    jobs: JobRunner,
    harness: HarnessRunner,
    sandbox: SandboxStatusSource,
    engine: Engine | None,
    data_dir: Path,
    image: str,
    host_env: Mapping[str, str],
    owner_id: uuid.UUID,
    data: HarnessRunCreate,
    seed_files: Mapping[str, bytes],
    slot_kinds: Sequence[str],
) -> HarnessRunRead:
    status = harness_status(harness, sandbox, engine)
    if status.reasons or engine is None:
        reason = status.reasons[0]
        raise ConflictError(reason, _REASON_MESSAGES[reason])
    target = resolve_machine_target(None)
    run_id = uuid.uuid4()
    with START_LOCK:
        await require_no_live_run(core_session, jobs, owner_id, slot_kinds)
        paths = _make_run_paths(data_dir, run_id, seed_files)
        handler = _make_handler(
            lab_maker,
            harness,
            run_id,
            paths,
            data_dir,
            image,
            engine,
            host_env,
            data,
        )
        try:
            job, bound = await jobs_service.create_job(
                core_session,
                owner_id,
                KIND,
                target.id,
                {KIND: handler},
                resolve_machine_target,
            )
        except Exception:
            shutil.rmtree(paths.root, ignore_errors=True)
            raise
        try:
            async with lab_maker() as session:
                row = HarnessRun(
                    id=run_id,
                    owner_id=owner_id,
                    job_id=job.id,
                    task=data.task,
                    status="queued",
                    events_path=paths.events.relative_to(data_dir.resolve()).as_posix(),
                )
                session.add(row)
                await session.commit()
                await session.refresh(row)
        except Exception:
            await jobs_service.cancel_job(core_session, owner_id, job.id)
            shutil.rmtree(paths.root, ignore_errors=True)
            raise
        jobs.submit(bound, job.id, job.machine_id)
    return HarnessRunRead.model_validate(row)


async def list_runs(
    session: AsyncSession, owner_id: uuid.UUID, limit: int, offset: int
) -> HarnessRunList:
    """The owner's runs, newest first."""
    total = await session.scalar(
        select(func.count())
        .select_from(HarnessRun)
        .where(HarnessRun.owner_id == owner_id)
    )
    rows = await session.scalars(
        select(HarnessRun)
        .where(HarnessRun.owner_id == owner_id)
        .order_by(HarnessRun.created_at.desc(), HarnessRun.id)
        .limit(limit)
        .offset(offset)
    )
    return HarnessRunList(
        items=[HarnessRunRead.model_validate(r) for r in rows], total=total or 0
    )


async def _get_row(
    session: AsyncSession, owner_id: uuid.UUID, run_id: uuid.UUID
) -> HarnessRun:
    row = await session.scalar(
        select(HarnessRun).where(
            HarnessRun.id == run_id, HarnessRun.owner_id == owner_id
        )
    )
    if row is None:
        raise NotFoundError("harness_run_not_found", "Harness run not found.")
    return row


async def get_run(
    session: AsyncSession, owner_id: uuid.UUID, run_id: uuid.UUID
) -> HarnessRunRead:
    """One run of the owner, or 404 (also for another user's run)."""
    return HarnessRunRead.model_validate(await _get_row(session, owner_id, run_id))


def _events_file(data_dir: Path, events_path: str) -> Path | None:
    """The run's events file if it resolves inside `<data dir>/harness`, else None."""
    root = (data_dir / HARNESS_FOLDER).resolve()
    raw = data_dir / events_path
    if raw.is_symlink():
        return None
    resolved = raw.resolve()
    if not resolved.is_relative_to(root) or not resolved.is_file():
        return None
    return resolved


def _parse_stored(lines: Sequence[bytes]) -> list[HarnessEventRead]:
    return [
        HarnessEventRead.model_validate(cast(Event, json.loads(line))) for line in lines
    ]


async def list_events(
    session: AsyncSession,
    data_dir: Path,
    owner_id: uuid.UUID,
    run_id: uuid.UUID,
    limit: int,
    offset: int,
) -> HarnessEventList:
    """The run's stored events in order, sliced by `offset` and `limit`."""
    row = await _get_row(session, owner_id, run_id)
    path = _events_file(data_dir, row.events_path)
    if path is None:
        return HarnessEventList(items=[], total=0)
    # bounded by MAX_EVENTS_BYTES; written only by the backend
    lines = path.read_bytes().splitlines()
    return HarnessEventList(
        items=_parse_stored(lines[offset : offset + limit]), total=len(lines)
    )

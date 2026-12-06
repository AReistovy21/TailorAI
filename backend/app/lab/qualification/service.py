"""Qualification of a setup: a suite run through the harness, scored by gates (P8.5).

One qualification is one job. Its handler runs the tasks one after the other:
each starts a harness run (P8.2) on a seeded work folder, waits for it, then runs
the deterministic gates on what the run left. The job holds the user's one
harness slot for its whole duration (`harness.service.SLOT_KINDS`).
"""

import asyncio
import json
import logging
import time
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Protocol

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.errors import ConflictError, NotFoundError, ServiceUnavailableError
from app.core.jobs import service as jobs_service
from app.core.jobs.models import Job, JobStatus
from app.core.jobs.runner import JobContext, JobFailure, JobHandler, JobRunner
from app.lab.downloads.paths import UnsafePathError
from app.lab.engines.adapters.openai_compatible.engine import served_model
from app.lab.engines.manager.domain import EngineSession
from app.lab.harness import service as harness_service
from app.lab.harness.process import HarnessRunner
from app.lab.harness.schemas import HarnessRunCreate, HarnessRunRead
from app.lab.machines.target import resolve_machine_target
from app.lab.qualification.gates import (
    GateOutcome,
    GateSandbox,
    failed_gates,
    qualification_score,
    run_task_gates,
    task_score,
)
from app.lab.qualification.models import Qualification, QualificationTask
from app.lab.qualification.schemas import (
    GateOutcomeRead,
    QualificationCreate,
    QualificationList,
    QualificationRead,
    QualificationSuiteList,
    QualificationSuiteRead,
    QualificationTaskInfo,
    SetupRead,
    TaskOutcomeRead,
    TaskStatus,
)
from app.lab.qualification.suites import SUITES, Suite, Task, get_suite
from app.lab.sandbox.service import validate_workdir

KIND = "qualification"
POLL_S = 0.2
# Past the harness's own time limit, how long to wait before cancelling the run.
WAIT_GRACE_S = 60.0
# How long a cancelled harness run may take to stop.
STOP_WAIT_S = 30.0
_LIVE = (JobStatus.QUEUED, JobStatus.RUNNING)
_RUN_TERMINAL = ("succeeded", "failed", "cancelled")
_OPEN_TASKS = ("pending", "running")
_FAILURE_MESSAGES: dict[str, str] = {
    "sandbox_unavailable": "The sandbox could not run the gates.",
    "harness_timeout": "A harness run did not stop.",
    "setup_changed": "The served model changed during the qualification.",
    "qualification_error": "The qualification failed.",
}

logger = logging.getLogger(__name__)


class _Snapshot:
    """The sessions read once, so every check of one request sees the same engine."""

    def __init__(self, sessions: list[EngineSession]) -> None:
        self._sessions = sessions

    def list_sessions(self) -> list[EngineSession]:
        return self._sessions


class QualificationSandbox(GateSandbox, harness_service.SandboxStatusSource, Protocol):
    """The sandbox as the qualification uses it: status, and runs of the gates."""


@dataclass(frozen=True)
class QualificationDeps:
    """What a qualification needs, given by the route from the app."""

    core_maker: async_sessionmaker[AsyncSession]
    lab_maker: async_sessionmaker[AsyncSession]
    jobs: JobRunner
    harness: HarnessRunner
    sandbox: QualificationSandbox
    engine_manager: harness_service.EngineSessions
    data_dir: Path
    image: str
    host_env: Mapping[str, str]


def list_suites() -> QualificationSuiteList:
    items = [
        QualificationSuiteRead(
            id=s.id,
            version=s.version,
            title=s.title,
            tasks=[QualificationTaskInfo(id=t.id, title=t.title) for t in s.tasks],
        )
        for s in SUITES.values()
    ]
    return QualificationSuiteList(items=items, total=len(items))


def setup_model(served: str) -> str:
    """The served model id without a host folder (llama-server reports a path)."""
    windows = PureWindowsPath(served)
    if PurePosixPath(served).is_absolute() or windows.is_absolute() or windows.drive:
        return windows.name  # a Windows path splits on both separators
    return served


def _current_model(engine_url: str) -> str:
    # the id can be a host path (llama-server): only its file name is kept
    return setup_model(served_model(engine_url) or harness_service.FALLBACK_MODEL)


def _now() -> datetime:
    return datetime.now(UTC)


async def _require_no_live_qualification(
    core_session: AsyncSession, jobs: JobRunner, owner_id: uuid.UUID
) -> None:
    live = await core_session.scalars(
        select(Job.id).where(
            Job.owner_id == owner_id, Job.kind == KIND, Job.status.in_(_LIVE)
        )
    )
    if any(jobs.is_active(job_id) for job_id in live):
        raise ConflictError(
            "qualification_busy", "A qualification of yours is still running."
        )


async def start_qualification(
    core_session: AsyncSession,
    deps: QualificationDeps,
    owner_id: uuid.UUID,
    data: QualificationCreate,
) -> QualificationRead:
    """Check the suite and every harness prerequisite, then create rows and the job."""
    suite = get_suite(data.suite_id)
    if suite is None:
        raise NotFoundError("qualification_suite_not_found", "Suite not found.")
    sessions = deps.engine_manager.list_sessions()  # one read: it can change
    engine_url = harness_service.running_engine_url(_Snapshot(sessions))
    engine = None if engine_url is None else harness_service.Engine(engine_url)
    status = harness_service.harness_status(deps.harness, deps.sandbox, engine)
    if status.reasons or engine_url is None or status.harness_version is None:
        reason = status.reasons[0]
        raise ConflictError(reason, f"The harness cannot run: {reason}.")
    model = _current_model(engine_url)[:255]
    target = resolve_machine_target(None)
    qualification_id = uuid.uuid4()
    with harness_service.START_LOCK:
        # first: a live qualification also has a live harness run
        await _require_no_live_qualification(core_session, deps.jobs, owner_id)
        await harness_service.require_no_live_run(
            core_session, deps.jobs, owner_id, (harness_service.KIND,)
        )
        handler = _make_handler(
            deps,
            qualification_id,
            owner_id,
            suite,
            engine_url,
            model,
            data.max_minutes_per_task,
        )
        job, bound = await jobs_service.create_job(
            core_session,
            owner_id,
            KIND,
            target.id,
            {KIND: handler},
            resolve_machine_target,
        )
        try:
            row = Qualification(
                id=qualification_id,
                owner_id=owner_id,
                job_id=job.id,
                suite_id=suite.id,
                suite_version=suite.version,
                status="queued",
                model=model,
                engine=sessions[-1].engine_id[:100],
                harness_version=status.harness_version[:50],
            )
            tasks = [
                QualificationTask(
                    qualification_id=qualification_id,
                    task_id=task.id,
                    position=position,
                    status="pending",
                    gates=[],
                )
                for position, task in enumerate(suite.tasks)
            ]
            async with deps.lab_maker() as session:
                session.add(row)
                await session.flush()
                session.add_all(tasks)
                await session.commit()
                await session.refresh(row)
                for task_row in tasks:
                    await session.refresh(task_row)
        except Exception:
            await jobs_service.cancel_job(core_session, owner_id, job.id)
            raise
        deps.jobs.submit(bound, job.id, job.machine_id)
    return _read(row, tasks)


def _read(row: Qualification, tasks: Sequence[QualificationTask]) -> QualificationRead:
    return QualificationRead(
        id=row.id,
        job_id=row.job_id,
        suite_id=row.suite_id,
        status=row.status,  # type: ignore[arg-type]  # written only by this service
        score=row.score,
        setup=SetupRead(
            model=row.model,
            engine=row.engine,
            harness_version=row.harness_version,
            suite_version=row.suite_version,
        ),
        tasks=[
            TaskOutcomeRead(
                task_id=t.task_id,
                status=t.status,  # type: ignore[arg-type]
                score=t.score,
                gates=[GateOutcomeRead.model_validate(g) for g in t.gates],
                harness_run_id=t.harness_run_id,
            )
            for t in sorted(tasks, key=lambda t: t.position)
        ],
        error_code=row.error_code,
        created_at=row.created_at,
        finished_at=row.finished_at,
    )


async def _tasks_of(
    session: AsyncSession, ids: Sequence[uuid.UUID]
) -> dict[uuid.UUID, list[QualificationTask]]:
    rows = await session.scalars(
        select(QualificationTask).where(QualificationTask.qualification_id.in_(ids))
    )
    grouped: dict[uuid.UUID, list[QualificationTask]] = {i: [] for i in ids}
    for task in rows:
        grouped[task.qualification_id].append(task)
    return grouped


async def list_qualifications(
    session: AsyncSession, owner_id: uuid.UUID, limit: int, offset: int
) -> QualificationList:
    """The owner's qualifications, newest first."""
    total = await session.scalar(
        select(func.count())
        .select_from(Qualification)
        .where(Qualification.owner_id == owner_id)
    )
    rows = list(
        await session.scalars(
            select(Qualification)
            .where(Qualification.owner_id == owner_id)
            .order_by(Qualification.created_at.desc(), Qualification.id)
            .limit(limit)
            .offset(offset)
        )
    )
    tasks = await _tasks_of(session, [r.id for r in rows])
    return QualificationList(
        items=[_read(r, tasks[r.id]) for r in rows], total=total or 0
    )


async def get_qualification(
    session: AsyncSession, owner_id: uuid.UUID, qualification_id: uuid.UUID
) -> QualificationRead:
    """One qualification of the owner, or 404 (also for another user's)."""
    row = await session.scalar(
        select(Qualification).where(
            Qualification.id == qualification_id, Qualification.owner_id == owner_id
        )
    )
    if row is None:
        raise NotFoundError("qualification_not_found", "Qualification not found.")
    tasks = await _tasks_of(session, [row.id])
    return _read(row, tasks[row.id])


# --- the job ----------------------------------------------------------------------


@dataclass(frozen=True)
class _Run:
    """What the handler of one qualification works with."""

    deps: QualificationDeps
    ctx: JobContext
    qualification_id: uuid.UUID
    owner_id: uuid.UUID
    engine_url: str
    model: str
    max_minutes: int


async def _update_qualification(run: _Run, **values: object) -> None:
    async with run.deps.lab_maker() as session:
        await session.execute(
            update(Qualification)
            .where(Qualification.id == run.qualification_id)
            .values(**values)
        )
        await session.commit()


async def _update_task(run: _Run, task_id: str, **values: object) -> None:
    async with run.deps.lab_maker() as session:
        await session.execute(
            update(QualificationTask)
            .where(
                QualificationTask.qualification_id == run.qualification_id,
                QualificationTask.task_id == task_id,
            )
            .values(**values)
        )
        await session.commit()


async def _cancel_open_tasks(run: _Run) -> None:
    async with run.deps.lab_maker() as session:
        await session.execute(
            update(QualificationTask)
            .where(
                QualificationTask.qualification_id == run.qualification_id,
                QualificationTask.status.in_(_OPEN_TASKS),
            )
            .values(status="cancelled")
        )
        await session.commit()


async def _start_harness_run(run: _Run, task: Task) -> HarnessRunRead:
    deps = run.deps
    async with deps.core_maker() as core_session:
        return await harness_service.start_seeded_run(
            core_session,
            deps.lab_maker,
            deps.jobs,
            deps.harness,
            deps.sandbox,
            harness_service.Engine(run.engine_url),
            deps.data_dir,
            deps.image,
            deps.host_env,
            run.owner_id,
            HarnessRunCreate(task=task.prompt, max_minutes=run.max_minutes),
            task.seed_files,
        )


async def _read_harness_run(run: _Run, run_id: uuid.UUID) -> HarnessRunRead:
    async with run.deps.lab_maker() as session:
        return await harness_service.get_run(session, run.owner_id, run_id)


async def _cancel_job(run: _Run, job_id: uuid.UUID) -> None:
    async with run.deps.core_maker() as core_session:
        try:
            await jobs_service.cancel_job(core_session, run.owner_id, job_id)
        except ConflictError:
            pass  # it finished meanwhile


def _wait_idle(jobs: JobRunner, job_id: uuid.UUID, timeout_s: float) -> None:
    """Until the job's handler returned: only then is the user's slot free."""
    deadline = time.monotonic() + timeout_s
    while jobs.is_active(job_id) and time.monotonic() < deadline:
        time.sleep(POLL_S / 4)


def _wait_harness_run(run: _Run, started: HarnessRunRead) -> HarnessRunRead | None:
    """The run once it is terminal; None when the qualification is cancelled.

    The harness enforces `max_minutes` itself; past it plus `WAIT_GRACE_S` the run
    is cancelled, and past that plus `STOP_WAIT_S` the qualification fails.
    """
    limit = run.max_minutes * harness_service.MINUTE_S + WAIT_GRACE_S
    deadline = time.monotonic() + limit
    stopped = False
    while True:
        current = asyncio.run(_read_harness_run(run, started.id))
        if current.status in _RUN_TERMINAL:
            return current
        if run.ctx.is_cancelled():
            return None
        if time.monotonic() > deadline + STOP_WAIT_S:
            raise JobFailure("harness_timeout", _FAILURE_MESSAGES["harness_timeout"])
        if time.monotonic() > deadline and not stopped:
            asyncio.run(_cancel_job(run, started.job_id))
            stopped = True
        time.sleep(POLL_S)


def _stop_harness_run(run: _Run, started: HarnessRunRead) -> None:
    asyncio.run(_cancel_job(run, started.job_id))
    _wait_idle(run.deps.jobs, started.job_id, STOP_WAIT_S)


def _gates_json(gates: Sequence[GateOutcome]) -> list[dict[str, object]]:
    return [{"name": g.name, "passed": g.passed} for g in gates]


def _run_task(run: _Run, task: Task) -> float | None:
    """Score one task; None when the qualification was cancelled meanwhile."""
    if _current_model(run.engine_url)[:255] != run.model:
        raise JobFailure("setup_changed", _FAILURE_MESSAGES["setup_changed"])
    started = asyncio.run(_start_harness_run(run, task))
    try:
        return _score_started_run(run, task, started)
    except Exception:
        _stop_harness_run(run, started)  # no run is left behind a failed job
        raise


def _score_started_run(run: _Run, task: Task, started: HarnessRunRead) -> float | None:
    asyncio.run(_update_task(run, task.id, status="running", harness_run_id=started.id))
    finished = _wait_harness_run(run, started)
    if finished is None:
        _stop_harness_run(run, started)
        return None
    _wait_idle(run.deps.jobs, started.job_id, STOP_WAIT_S)
    completed = finished.status == "succeeded" and finished.final_reason == "completed"
    status: TaskStatus = "harness_failed"
    gates = failed_gates()
    if completed:
        work = validate_workdir(
            run.deps.data_dir,
            run.deps.data_dir
            / harness_service.HARNESS_FOLDER
            / str(started.id)
            / "work",
        )
        gates = run_task_gates(
            run.deps.sandbox, run.deps.data_dir, work, task, run.ctx.is_cancelled
        )
        if run.ctx.is_cancelled():
            return None  # a cancel cut the gates short: their outcome means nothing
        status = "scored"
    score = task_score(gates, completed)
    asyncio.run(
        _update_task(run, task.id, status=status, score=score, gates=_gates_json(gates))
    )
    run.ctx.log(
        json.dumps(
            {
                "task": task.id,
                "status": status,
                "score": score,
                "gates": _gates_json(gates),
            }
        )
    )
    return score


def _run_suite(run: _Run, suite: Suite) -> list[float] | None:
    """Every task's score in order; None when the qualification was cancelled."""
    scores: list[float] = []
    for position, task in enumerate(suite.tasks):
        if run.ctx.is_cancelled():
            return None
        run.ctx.set_progress(
            position * 100 // len(suite.tasks),
            f"Task {position + 1} of {len(suite.tasks)}: {task.title}",
        )
        score = _run_task(run, task)
        if score is None:
            return None
        scores.append(score)
    return scores


def _finish(run: _Run, status: str, score: float | None, code: str | None) -> None:
    if status != "succeeded":
        asyncio.run(_cancel_open_tasks(run))
    run.ctx.log(json.dumps({"done": {"status": status, "score": score}}))
    asyncio.run(
        _update_qualification(
            run, status=status, score=score, error_code=code, finished_at=_now()
        )
    )


def _make_handler(
    deps: QualificationDeps,
    qualification_id: uuid.UUID,
    owner_id: uuid.UUID,
    suite: Suite,
    engine_url: str,
    model: str,
    max_minutes: int,
) -> JobHandler:
    def handler(ctx: JobContext) -> None:
        run = _Run(
            deps, ctx, qualification_id, owner_id, engine_url, model, max_minutes
        )
        asyncio.run(_update_qualification(run, status="running"))
        try:
            scores = _run_suite(run, suite)
        except ConflictError as error:  # a task could not start (engine gone, ...)
            _finish(run, "failed", None, error.code)
            raise JobFailure(error.code, error.message) from None
        except JobFailure as failure:
            _finish(run, "failed", None, failure.code)
            raise
        except (ServiceUnavailableError, UnsafePathError) as error:
            logger.warning("qualification gates refused: %s", type(error).__name__)
            _finish(run, "failed", None, "sandbox_unavailable")
            raise JobFailure(
                "sandbox_unavailable", _FAILURE_MESSAGES["sandbox_unavailable"]
            ) from None
        except Exception as exc:  # noqa: BLE001  # the text may hold paths: never stored
            logger.warning("qualification failed: %s", type(exc).__name__)
            _finish(run, "failed", None, "qualification_error")
            raise JobFailure(
                "qualification_error", _FAILURE_MESSAGES["qualification_error"]
            ) from None
        if scores is None:
            _finish(run, "cancelled", None, None)
            return
        _finish(run, "succeeded", qualification_score(scores), None)

    return handler

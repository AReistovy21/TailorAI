"""Workflow runs: start as a job, resume, cancel, read and follow their events."""

import asyncio
import json
import logging
import queue
import threading
import time
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.errors import ConflictError, DomainError, NotFoundError
from app.core.jobs import service as jobs_service
from app.core.jobs.runner import JobContext, JobFailure, JobHandler, JobRunner
from app.lab.harness_projects import folders
from app.lab.harness_projects.service import get_project
from app.lab.harness_remote_engine.service import load_engine
from app.lab.harness_workflows import changes
from app.lab.harness_workflows.agent_runner import AgentScope
from app.lab.harness_workflows.model_binding import project_model
from app.lab.harness_workflows.models import LIVE_STATUSES, HarnessWorkflowRun
from app.lab.harness_workflows.plugin_access import RunPlugins, StoredPlugins
from app.lab.harness_workflows.runners import RunnerDeps, build_runners
from app.lab.harness_workflows.schemas import (
    WorkflowResume,
    WorkflowRunCreate,
    WorkflowRunList,
    WorkflowRunRead,
)
from app.lab.harness_workflows.service import get_workflow, require_no_live_run
from app.lab.inference_profiles.service import get_profile
from app.lab.machines.target import resolve_machine_target
from app.lab.workflows.engine import (
    RunState,
    WorkflowEngine,
    WorkflowError,
)
from app.lab.workflows.schema import Workflow

KIND = "harness_workflow"
RUNS_FOLDER = "runs"
POLL_SECONDS = 0.3
WAIT_SECONDS = 1.0

_RUN_STATUS = {
    "running": "running",
    "waiting_input": "waiting_input",
    "success": "succeeded",
    "error": "failed",
    "cancelled": "cancelled",
}
_NODE_STATUS = {
    "idle": "pending",
    "running": "running",
    "waiting_input": "waiting_input",
    "success": "succeeded",
    "error": "failed",
    "skipped": "skipped",
}

logger = logging.getLogger(__name__)

type Command = tuple[str, str, dict[str, Any]]  # ("resume", node id, data) | wake-ups


@dataclass
class _Live:
    engine: WorkflowEngine
    plugins: RunPlugins | None = None  # stopped when the run ends
    cancelled: threading.Event = field(default_factory=threading.Event)
    commands: queue.Queue[Command] = field(default_factory=queue.Queue)
    ctx: JobContext | None = None  # set by the job thread

    def is_cancelled(self) -> bool:
        """Cancelled by the run API or by the generic jobs API."""
        if self.cancelled.is_set():
            return True
        if self.ctx is None or not self.ctx.is_cancelled():
            return False
        self.engine.cancel()  # first: the node the kill ends is then seen as cancelled
        self.cancelled.set()
        return True


class RunRegistry:
    """The live engine of each run of this process, so resume and cancel reach it."""

    # shortcut: process-local, so a live run cannot be resumed after a restart
    # (those runs are marked failed at start); upgrade with stored engine state.

    def __init__(self) -> None:
        self._live: dict[uuid.UUID, _Live] = {}
        self._lock = threading.Lock()

    def add(self, run_id: uuid.UUID, live: _Live) -> None:
        with self._lock:
            self._live[run_id] = live

    def get(self, run_id: uuid.UUID) -> _Live | None:
        with self._lock:
            return self._live.get(run_id)

    def remove(self, run_id: uuid.UUID) -> None:
        with self._lock:
            self._live.pop(run_id, None)


def _now() -> datetime:
    return datetime.now(UTC)


def _snapshot(state: RunState) -> dict[str, Any]:
    """Row values for the engine state; a cancelled run cancels its open nodes."""
    status = _RUN_STATUS[state.status]
    cancelled = status == "cancelled"
    nodes = [
        {
            "node_id": node_id,
            "status": "cancelled"
            if cancelled and s.status in ("running", "waiting_input")
            else _NODE_STATUS[s.status],
            "iter": s.iteration or None,
        }
        for node_id, s in state.nodes.items()
    ]
    values: dict[str, Any] = {"status": status, "node_states": nodes}
    if state.error is not None:
        values["error"] = state.error.code
    if status in ("succeeded", "failed", "cancelled"):
        values["finished_at"] = _now()
    return values


async def _update_run(
    maker: async_sessionmaker[AsyncSession], run_id: uuid.UUID, **values: Any
) -> None:
    async with maker() as session:
        await session.execute(
            update(HarnessWorkflowRun)
            .where(HarnessWorkflowRun.id == run_id)
            .values(**values)
        )
        await session.commit()


class _Sink:
    """Appends each engine event to the run's file, then stores the new state."""

    def __init__(
        self,
        path: Path,
        maker: async_sessionmaker[AsyncSession],
        run_id: uuid.UUID,
        redact: Callable[[object], object],
    ) -> None:
        self.path = path
        self._redact = redact
        self._maker = maker
        self._run_id = run_id
        self.engine: WorkflowEngine | None = None

    def __call__(self, event: dict[str, object]) -> None:
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(self._redact(event)) + "\n")
        self.sync()

    def sync(self) -> None:
        if self.engine is not None:
            asyncio.run(
                _update_run(self._maker, self._run_id, **_snapshot(self.engine.state))
            )


def _next_command(live: _Live, ctx: JobContext) -> Command | None:
    try:
        return live.commands.get(timeout=WAIT_SECONDS)
    except queue.Empty:
        return ("cancel", "", {}) if ctx.is_cancelled() else None


def _drive(
    live: _Live,
    ctx: JobContext,
    sink: _Sink,
    workflow: Workflow,
    data: dict[str, Any],
) -> None:
    """Run the engine, then serve resume and cancel while a human node waits."""
    engine = live.engine
    engine.run(workflow, data)
    sink.sync()  # a waiting node emits no event: store its state here
    while engine.state.status == "waiting_input":
        command = _next_command(live, ctx)
        if command is None:
            continue
        kind, node_id, answer = command
        if kind == "cancel":
            engine.cancel()
        elif kind == "resume":
            try:
                engine.resume(node_id, answer)
            except WorkflowError:  # answered twice or cancelled meanwhile
                logger.info("workflow resume ignored")
        sink.sync()


def _make_handler(
    maker: async_sessionmaker[AsyncSession],
    registry: RunRegistry,
    run_id: uuid.UUID,
    live: _Live,
    sink: _Sink,
    workflow: Workflow,
    data: dict[str, Any],
) -> JobHandler:
    def handler(ctx: JobContext) -> None:
        live.ctx = ctx
        try:
            if ctx.is_cancelled():  # cancelled between the POST and this thread
                asyncio.run(
                    _update_run(maker, run_id, status="cancelled", finished_at=_now())
                )
                return
            try:
                _drive(live, ctx, sink, workflow, data)
            except Exception as exc:  # noqa: BLE001  # the text may hold paths: never stored
                logger.warning("workflow run failed: %s", type(exc).__name__)
                asyncio.run(
                    _update_run(
                        maker,
                        run_id,
                        status="failed",
                        error="engine_failed",
                        finished_at=_now(),
                    )
                )
                raise JobFailure("engine_failed", "The workflow run failed.") from exc
            error = live.engine.state.error
            if error is not None:
                raise JobFailure(error.code, "The workflow run failed.")
        finally:
            if live.plugins is not None:
                live.plugins.close()
            registry.remove(run_id)

    return handler


def _events_path(data_dir: Path, project_id: uuid.UUID, run_id: uuid.UUID) -> Path:
    return folders.project_dir(data_dir, project_id) / RUNS_FOLDER / f"{run_id}.jsonl"


def _snapshot_path(events: Path) -> Path:
    return events.with_suffix(".snapshot.json")


async def run_changes(
    session: AsyncSession,
    data_dir: Path,
    owner_id: uuid.UUID,
    project_id: uuid.UUID,
    run_id: uuid.UUID,
) -> list[changes.Change]:
    """Files of `work/` that differ from their content at run start."""
    row = await _get_row(session, owner_id, project_id, run_id)
    events = events_file(data_dir, project_id, row.events_path)
    if events is None:
        return []
    work = folders.area_dir(data_dir, project_id, "work")
    return await asyncio.to_thread(changes.compute, work, _snapshot_path(events))


async def start_run(
    core_session: AsyncSession,
    lab_session: AsyncSession,
    lab_maker: async_sessionmaker[AsyncSession],
    jobs: JobRunner,
    registry: RunRegistry,
    deps: RunnerDeps,
    data_dir: Path,
    owner_id: uuid.UUID,
    project_id: uuid.UUID,
    workflow_id: uuid.UUID,
    data: WorkflowRunCreate,
) -> WorkflowRunRead:
    """Store the run and submit its job; one live run per workflow."""
    # first: a saved engine that cannot be read refuses the run before anything
    remote = await load_engine(core_session, deps.cipher, owner_id)
    row = await get_workflow(lab_session, owner_id, project_id, workflow_id)
    await require_no_live_run(lab_session, row.id)
    workflow = Workflow.model_validate(row.graph)
    project = await get_project(lab_session, owner_id, project_id)
    enabled = frozenset(
        str(ref["pluginId"]) for ref in project.plugins if ref.get("enabled") is True
    )
    tool_modes = {
        str(ref["pluginId"]): dict(ref.get("tools") or {})
        for ref in project.plugins
        if ref.get("enabled") is True
    }
    context_size = await _context_size(lab_session, owner_id, project_id)
    model = await project_model(core_session, lab_session, data_dir, owner_id, project)
    plugins = RunPlugins(
        deps.registry,
        StoredPlugins(lab_maker, deps.cipher, owner_id, enabled),
        deps.launcher,
        enabled=enabled,
        workdir=folders.area_dir(data_dir, project_id, "work"),
        tool_modes=tool_modes,
    )
    plugin_ids = {
        str(n.config.get("pluginId"))
        for n in workflow.nodes
        if n.type in ("tool", "plugin") and isinstance(n.config.get("pluginId"), str)
    }
    await asyncio.to_thread(plugins.preload, plugin_ids)  # sync source: own loop
    run_id = uuid.uuid4()
    path = _events_path(data_dir, project_id, run_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch(exist_ok=False)
    await asyncio.to_thread(
        changes.take_snapshot,
        folders.area_dir(data_dir, project_id, "work"),
        _snapshot_path(path),
    )
    sink = _Sink(path, lab_maker, run_id, plugins.redact_value)
    scope = AgentScope(
        data_dir=data_dir,
        project_id=project_id,
        run_dir=path.parent / str(run_id),
        context_size=context_size,
        cancelled=lambda: live.is_cancelled(),
        model=model,
        remote=remote,
    )
    engine = WorkflowEngine(build_runners(deps.harness, scope, plugins), sink, _now)
    sink.engine = engine
    live = _Live(engine, plugins)
    handler = _make_handler(
        lab_maker, registry, run_id, live, sink, workflow, data.input
    )
    try:
        target = resolve_machine_target(None)
        job, bound = await jobs_service.create_job(
            core_session,
            owner_id,
            KIND,
            target.id,
            {KIND: handler},
            resolve_machine_target,
        )
    except Exception:
        path.unlink(missing_ok=True)
        raise
    run = HarnessWorkflowRun(
        id=run_id,
        owner_id=owner_id,
        project_id=project_id,
        workflow_id=workflow_id,
        job_id=job.id,
        status="queued",
        input=cast("dict[str, Any]", plugins.redact_value(data.input)),
        node_states=[],
        events_path=path.relative_to(data_dir).as_posix(),
    )
    lab_session.add(run)
    try:
        await lab_session.commit()
    except IntegrityError as error:  # a second start won the race
        await lab_session.rollback()
        await _drop_job(core_session, owner_id, job.id)
        path.unlink(missing_ok=True)
        raise ConflictError(
            "workflow_run_active", "A run of this workflow is still live."
        ) from error
    await lab_session.refresh(run)
    registry.add(run_id, live)
    jobs.submit(bound, job.id, job.machine_id)
    return WorkflowRunRead.model_validate(run)


async def _context_size(
    session: AsyncSession, owner_id: uuid.UUID, project_id: uuid.UUID
) -> int | None:
    """The context size of the project's inference profile, if it sets one."""
    project = await get_project(session, owner_id, project_id)
    if project.inference_profile_id is None:
        return None
    try:
        profile = await get_profile(session, owner_id, project.inference_profile_id)
    except NotFoundError:  # the profile was deleted: pi keeps its default
        return None
    return profile.context_size


async def _drop_job(
    core_session: AsyncSession, owner_id: uuid.UUID, job_id: uuid.UUID
) -> None:
    try:
        await jobs_service.cancel_job(core_session, owner_id, job_id)
    except DomainError:
        logger.info("job already gone")


async def _get_row(
    session: AsyncSession, owner_id: uuid.UUID, project_id: uuid.UUID, run_id: uuid.UUID
) -> HarnessWorkflowRun:
    await get_project(session, owner_id, project_id)
    row = await session.scalar(
        select(HarnessWorkflowRun).where(
            HarnessWorkflowRun.id == run_id,
            HarnessWorkflowRun.project_id == project_id,
            HarnessWorkflowRun.owner_id == owner_id,
        )
    )
    if row is None:
        raise NotFoundError("run_not_found", "Run not found.")
    return row


async def get_run(
    session: AsyncSession, owner_id: uuid.UUID, project_id: uuid.UUID, run_id: uuid.UUID
) -> WorkflowRunRead:
    row = await _get_row(session, owner_id, project_id, run_id)
    return WorkflowRunRead.model_validate(row)


async def list_runs(
    session: AsyncSession,
    owner_id: uuid.UUID,
    project_id: uuid.UUID,
    workflow_id: uuid.UUID | None,
    limit: int,
    offset: int,
) -> WorkflowRunList:
    await get_project(session, owner_id, project_id)
    where = [
        HarnessWorkflowRun.owner_id == owner_id,
        HarnessWorkflowRun.project_id == project_id,
    ]
    if workflow_id is not None:
        where.append(HarnessWorkflowRun.workflow_id == workflow_id)
    total = await session.scalar(
        select(func.count()).select_from(HarnessWorkflowRun).where(*where)
    )
    rows = await session.scalars(
        select(HarnessWorkflowRun)
        .where(*where)
        .order_by(HarnessWorkflowRun.started_at.desc(), HarnessWorkflowRun.id)
        .limit(limit)
        .offset(offset)
    )
    return WorkflowRunList(
        items=[WorkflowRunRead.model_validate(r) for r in rows], total=total or 0
    )


async def resume_run(
    session: AsyncSession,
    registry: RunRegistry,
    owner_id: uuid.UUID,
    project_id: uuid.UUID,
    run_id: uuid.UUID,
    data: WorkflowResume,
) -> WorkflowRunRead:
    """Hand the answer to the waiting node; the run continues in its job thread."""
    row = await _get_row(session, owner_id, project_id, run_id)
    live = registry.get(run_id)
    waiting = live is not None and (
        (node := live.engine.state.nodes.get(data.node_id)) is not None
        and node.status == "waiting_input"
    )
    claimed = False
    if waiting and live is not None:
        # only one caller moves the row out of waiting_input
        result = await session.execute(
            update(HarnessWorkflowRun)
            .where(
                HarnessWorkflowRun.id == run_id,
                HarnessWorkflowRun.status == "waiting_input",
            )
            .values(status="running")
        )
        await session.commit()
        claimed = result.rowcount == 1  # type: ignore[attr-defined]
    if not claimed or live is None:
        raise ConflictError("run_not_waiting", "The run is not waiting for this node.")
    live.commands.put(("resume", data.node_id, data.data))
    await session.refresh(row)
    return WorkflowRunRead.model_validate(row)


async def cancel_run(
    core_session: AsyncSession,
    session: AsyncSession,
    registry: RunRegistry,
    owner_id: uuid.UUID,
    project_id: uuid.UUID,
    run_id: uuid.UUID,
) -> WorkflowRunRead:
    """Cancel a live run: a waiting one ends now, a running one after its node."""
    row = await _get_row(session, owner_id, project_id, run_id)
    if row.status not in LIVE_STATUSES:
        raise ConflictError("run_not_live", "The run is not live.")
    await _drop_job(core_session, owner_id, row.job_id)
    unstarted = await session.execute(  # its job never began: nobody else will end it
        update(HarnessWorkflowRun)
        .where(HarnessWorkflowRun.id == run_id, HarnessWorkflowRun.status == "queued")
        .values(status="cancelled", finished_at=_now())
    )
    await session.commit()
    live = registry.get(run_id)
    if unstarted.rowcount == 1:  # type: ignore[attr-defined]
        registry.remove(run_id)
    elif live is not None:
        if live.engine.state.status == "waiting_input":
            # the job thread is blocked on its queue: end the run here, then wake it
            await asyncio.to_thread(live.engine.cancel)
            live.commands.put(("wake", "", {}))
        else:
            live.engine.cancel()
        # after engine.cancel: the node the kill ends is then seen as cancelled
        live.cancelled.set()  # a running agent node kills its process tree
    await session.refresh(row)
    return WorkflowRunRead.model_validate(row)


async def recover_interrupted(maker: async_sessionmaker[AsyncSession]) -> None:
    """At start: runs that were live belong to a dead process, so they failed."""
    # shortcut: a live run is not resumable across restarts; upgrade by storing
    # the engine state and restoring it with `WorkflowEngine.restore`.
    async with maker() as session:
        await session.execute(
            update(HarnessWorkflowRun)
            .where(HarnessWorkflowRun.status.in_(LIVE_STATUSES))
            .values(status="failed", error="interrupted", finished_at=_now())
        )
        await session.commit()


def events_file(data_dir: Path, project_id: uuid.UUID, relative: str) -> Path | None:
    """The run's events file if it is a regular file in the project's runs folder."""
    root = (folders.project_dir(data_dir, project_id) / RUNS_FOLDER).resolve()
    raw = data_dir / relative
    if raw.is_symlink():
        return None
    resolved = raw.resolve()
    if not resolved.is_relative_to(root) or not resolved.is_file():
        return None
    return resolved


async def stream_target(
    session: AsyncSession,
    data_dir: Path,
    owner_id: uuid.UUID,
    project_id: uuid.UUID,
    run_id: uuid.UUID,
) -> Path | None:
    """404 unless the run is the owner's; the events file to follow, if any."""
    row = await _get_row(session, owner_id, project_id, run_id)
    return events_file(data_dir, project_id, row.events_path)


async def _status(
    maker: async_sessionmaker[AsyncSession], run_id: uuid.UUID
) -> str | None:
    async with maker() as session:
        return await session.scalar(
            select(HarnessWorkflowRun.status).where(HarnessWorkflowRun.id == run_id)
        )


def _read_from(path: Path, offset: int) -> bytes:
    with path.open("rb") as f:
        f.seek(offset)
        return f.read()


def _sse(line: str) -> str | None:
    try:
        kind = json.loads(line)["type"]
    except (ValueError, KeyError, TypeError):
        return None
    return f"event: {kind}\ndata: {line}\n\n"


def follow(
    maker: async_sessionmaker[AsyncSession], run_id: uuid.UUID, path: Path | None
) -> Iterator[str]:
    """Replay the stored events, then follow the file until the run is over."""
    # shortcut: polls the file and the row every POLL_SECONDS; upgrade to a push
    # from the engine sink when many streams are open at once.
    offset = 0
    pending = b""
    while True:
        # the status is read first: a run seen over has already written everything
        status = asyncio.run(_status(maker, run_id))
        if path is not None:
            chunk = _read_from(path, offset)
            offset += len(chunk)
            *lines, pending = (pending + chunk).split(b"\n")
            for line in lines:
                event = _sse(line.decode("utf-8", errors="replace"))
                if event is not None:
                    yield event
        if status is None or status not in LIVE_STATUSES:
            return
        time.sleep(POLL_SECONDS)

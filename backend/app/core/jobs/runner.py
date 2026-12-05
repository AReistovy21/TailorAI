"""Runs job handlers in worker threads and records their progress and logs."""

import asyncio
import uuid
from collections.abc import Callable, Coroutine
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.jobs.models import Job, JobLog, JobStatus

_LIVE = (JobStatus.QUEUED, JobStatus.RUNNING)
_LINE_MAX = 16000
_MESSAGE_MAX = 500

type Sessions = async_sessionmaker[AsyncSession]


class JobFailure(Exception):
    """An expected failure of a handler; its code and message reach the user."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class JobContext:
    """What a handler may do: log, report progress, and see a cancel request."""

    job_id: uuid.UUID
    machine_id: uuid.UUID
    _sessions: Sessions = field(repr=False)
    _next_seq: int = field(default=0, repr=False)

    def log(self, line: str) -> None:
        seq, self._next_seq = self._next_seq, self._next_seq + 1
        _write(
            self._sessions,
            lambda s: _add_log(s, self.job_id, seq, line[:_LINE_MAX]),
        )

    def set_progress(
        self,
        percent: int,
        message: str | None = None,
        bytes_per_second: int | None = None,
        eta_seconds: int | None = None,
    ) -> None:
        values: dict[str, object] = {
            "progress": max(0, min(100, percent)),
            "bytes_per_second": bytes_per_second,
            "eta_seconds": eta_seconds,
        }
        if message is not None:
            values["message"] = message[:_MESSAGE_MAX]
        _write(self._sessions, lambda s: _update_live(s, self.job_id, **values))

    def is_cancelled(self) -> bool:
        async def _read(session: AsyncSession) -> bool:
            status = await session.scalar(
                select(Job.status).where(Job.id == self.job_id)
            )
            return status == JobStatus.CANCELLED

        return _write(self._sessions, _read)


type JobHandler = Callable[[JobContext], None]


class JobRunner:
    """One thread pool per app; tracks which jobs still have a live handler."""

    def __init__(self, sessions: Sessions) -> None:
        self._sessions = sessions
        self._pool = ThreadPoolExecutor(thread_name_prefix="job")
        self._active: set[uuid.UUID] = set()

    def is_active(self, job_id: uuid.UUID) -> bool:
        return job_id in self._active

    def submit(
        self, handler: JobHandler, job_id: uuid.UUID, machine_id: uuid.UUID
    ) -> None:
        self._active.add(job_id)
        self._pool.submit(self._execute, handler, job_id, machine_id)

    def _execute(
        self, handler: JobHandler, job_id: uuid.UUID, machine_id: uuid.UUID
    ) -> None:
        sessions = self._sessions
        try:
            if not _write(sessions, lambda s: _start(s, job_id)):
                return  # cancelled before it began
            ctx = JobContext(job_id, machine_id, sessions)
            try:
                handler(ctx)
            except JobFailure as failure:
                _finish(
                    sessions,
                    job_id,
                    JobStatus.FAILED,
                    message=failure.message[:_MESSAGE_MAX],
                    error_code=failure.code,
                )
            except Exception:  # noqa: BLE001  # the text may hold paths: never stored
                _finish(
                    sessions,
                    job_id,
                    JobStatus.FAILED,
                    message="The job failed",
                    error_code="job_failed",
                )
            else:
                _finish(sessions, job_id, JobStatus.SUCCEEDED, progress=100)
        finally:
            self._active.discard(job_id)


def _write[T](
    sessions: Sessions, work: Callable[[AsyncSession], Coroutine[object, object, T]]
) -> T:
    """Run one unit of work in its own session and event loop (worker thread)."""

    async def _run() -> T:
        async with sessions() as session:
            result = await work(session)
            await session.commit()
            return result

    return asyncio.run(_run())


async def _start(session: AsyncSession, job_id: uuid.UUID) -> bool:
    result = await session.execute(
        update(Job)
        .where(Job.id == job_id, Job.status == JobStatus.QUEUED)
        .values(status=JobStatus.RUNNING)
    )
    return bool(result.rowcount == 1)  # type: ignore[attr-defined]


async def _update_live(
    session: AsyncSession, job_id: uuid.UUID, **values: object
) -> None:
    # Never touches a job that already has a final status (e.g. cancelled).
    await session.execute(
        update(Job).where(Job.id == job_id, Job.status.in_(_LIVE)).values(**values)
    )


async def _add_log(
    session: AsyncSession, job_id: uuid.UUID, seq: int, line: str
) -> None:
    session.add(JobLog(job_id=job_id, seq=seq, line=line))


def _finish(
    sessions: Sessions, job_id: uuid.UUID, status: JobStatus, **values: object
) -> None:
    values = {"bytes_per_second": None, "eta_seconds": None, **values}
    _write(sessions, lambda s: _update_live(s, job_id, status=status, **values))

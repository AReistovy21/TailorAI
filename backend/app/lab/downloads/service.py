"""Download a Hub weight file as a job, checked against the Hub's SHA-256."""

import hashlib
import hmac
import re
import shutil
import threading
import time
import uuid
from collections.abc import Callable
from contextlib import closing
from pathlib import Path
from typing import Protocol

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.core.jobs import service as jobs_service
from app.core.jobs.models import JobStatus
from app.core.jobs.runner import JobFailure, JobHandler
from app.lab.catalog.errors import HubAccessDeniedError, HubUnavailableError
from app.lab.downloads.domain import DownloadPlan, DownloadRecord
from app.lab.downloads.errors import HashUnavailableError, WeightFileNotFoundError
from app.lab.downloads.paths import UnsafePathError, safe_destination
from app.lab.downloads.store import DownloadStore
from app.lab.hf_connector.client import HubClient, HubFileSource, JsonObject
from app.lab.hf_connector.errors import HubAccessError, HubError, ModelNotFoundError
from app.lab.hf_connector.service import WEIGHT_EXTENSIONS

KIND = "model_download"
CHUNK_BYTES = 1024 * 1024
CHECK_INTERVAL_SECONDS = 1.0
_SHA256 = re.compile(r"^[0-9a-f]{64}$")


class DownloadContext(Protocol):
    """What the download needs of a job context (a fake in tests)."""

    @property
    def job_id(self) -> uuid.UUID: ...

    def log(self, line: str) -> None: ...

    def set_progress(self, percent: int, message: str | None = None) -> None: ...

    def is_cancelled(self) -> bool: ...


type Key = tuple[uuid.UUID, str, str]


class ActiveDownloads:
    """Which (user, model, file) downloads run now; liveness comes from the runner."""

    def __init__(self, is_live: Callable[[uuid.UUID], bool]) -> None:
        self._is_live = is_live
        self._jobs: dict[Key, uuid.UUID | None] = {}  # None: job not submitted yet
        self._lock = threading.Lock()

    def claim(self, key: Key) -> bool:
        with self._lock:
            if key in self._jobs:
                job_id = self._jobs[key]
                if job_id is None or self._is_live(job_id):
                    return False
            self._jobs[key] = None  # a finished or cancelled job leaves a stale entry
            return True

    def attach(self, key: Key, job_id: uuid.UUID) -> None:
        with self._lock:
            self._jobs[key] = job_id

    def release(self, key: Key) -> None:
        with self._lock:
            self._jobs.pop(key, None)


def _dict(value: object) -> JsonObject:
    return value if isinstance(value, dict) else {}


def plan_download(
    client: HubClient, models_root: Path, model_id: str, file_name: str
) -> DownloadPlan:
    """Check the request against the Hub; the Hub's size and hash are the truth."""
    try:
        info = client.model_info(model_id)
    except ModelNotFoundError:
        raise NotFoundError("model_not_found", "Model not found on the Hub") from None
    except HubAccessError:
        raise HubAccessDeniedError() from None
    except HubError:
        raise HubUnavailableError() from None
    siblings = info.get("siblings")
    sibling = next(
        (
            _dict(s)
            for s in (siblings if isinstance(siblings, list) else [])
            if _dict(s).get("rfilename") == file_name
        ),
        None,
    )
    if sibling is None or not file_name.endswith(WEIGHT_EXTENSIONS):
        raise WeightFileNotFoundError()
    lfs = _dict(sibling.get("lfs"))
    sha, size = lfs.get("sha256"), lfs.get("size", sibling.get("size"))
    if not isinstance(sha, str) or not _SHA256.match(sha):
        raise HashUnavailableError()
    if not isinstance(size, int) or isinstance(size, bool) or size < 0:
        raise WeightFileNotFoundError()
    try:
        destination = safe_destination(models_root, model_id, file_name)
    except UnsafePathError:
        raise WeightFileNotFoundError() from None
    return DownloadPlan(model_id, file_name, size, sha, destination, models_root)


def run_download(
    ctx: DownloadContext,
    plan: DownloadPlan,
    source: HubFileSource,
    *,
    chunk_size: int = CHUNK_BYTES,
    check_interval_s: float = CHECK_INTERVAL_SECONDS,
    disk_free: Callable[[Path], int] = lambda path: shutil.disk_usage(path).free,
) -> None:
    """Stream into a `.part`, verify size and SHA-256, then move it into place."""
    plan.destination.parent.mkdir(parents=True, exist_ok=True)
    root = plan.models_root
    if root is not None and not plan.destination.parent.resolve().is_relative_to(
        root.resolve()
    ):
        raise JobFailure(
            "unsafe_path", "The file would be written outside the models folder."
        )
    if disk_free(plan.destination.parent) < plan.size_bytes:
        raise JobFailure("disk_full", "Not enough free disk space for this file.")
    part = plan.destination.with_name(f"{plan.destination.name}.{ctx.job_id}.part")
    ctx.log(f"Downloading {plan.file_name} ({plan.size_bytes} bytes)")
    try:
        if not _stream_to(ctx, plan, source, part, chunk_size, check_interval_s):
            ctx.log("Cancelled; partial file removed")
            return
        if ctx.is_cancelled():  # a cancel that came after the last check
            ctx.log("Cancelled; file not installed")
            return
        part.replace(plan.destination)
    finally:
        part.unlink(missing_ok=True)
    ctx.log("SHA-256 verified")


def _stream_to(
    ctx: DownloadContext,
    plan: DownloadPlan,
    source: HubFileSource,
    part: Path,
    chunk_size: int,
    check_interval_s: float,
) -> bool:
    """False when cancelled. Raises JobFailure on a bad size, hash or connection."""
    digest, written, last_check = hashlib.sha256(), 0, time.monotonic()
    try:
        with closing(source.open_file(plan.model_id, plan.file_name)) as stream:
            with part.open("wb") as out:
                while chunk := stream.read(chunk_size):
                    written += len(chunk)
                    if written > plan.size_bytes:
                        raise JobFailure(
                            "size_mismatch", "The file is larger than the Hub says."
                        )
                    out.write(chunk)
                    digest.update(chunk)
                    if time.monotonic() - last_check >= check_interval_s:
                        last_check = time.monotonic()
                        if ctx.is_cancelled():
                            return False
                        ctx.set_progress(_percent(written, plan.size_bytes))
    except (HubError, OSError):
        raise JobFailure(
            "download_interrupted", "The download was interrupted."
        ) from None
    if written != plan.size_bytes:
        raise JobFailure("size_mismatch", "The file is smaller than the Hub says.")
    if not hmac.compare_digest(digest.hexdigest(), plan.sha256):
        raise JobFailure(
            "sha256_mismatch", "The file does not match the Hub's SHA-256."
        )
    ctx.set_progress(100)
    return True


def _percent(written: int, size: int) -> int:
    return 100 if size == 0 else min(99, written * 100 // size)


def make_handler(
    plan: DownloadPlan,
    source: HubFileSource,
    store: DownloadStore,
    owner_id: uuid.UUID,
) -> JobHandler:
    """The job handler of one checked download; writes the record on success."""

    def handler(ctx: DownloadContext) -> None:
        run_download(ctx, plan, source)
        if not ctx.is_cancelled():
            store.write(_record(ctx.job_id, owner_id, plan, done=True))

    return handler


def start_record(
    job_id: uuid.UUID, owner_id: uuid.UUID, plan: DownloadPlan
) -> DownloadRecord:
    return _record(job_id, owner_id, plan, done=False)


def _record(
    job_id: uuid.UUID, owner_id: uuid.UUID, plan: DownloadPlan, *, done: bool
) -> DownloadRecord:
    return DownloadRecord(
        job_id=str(job_id),
        owner_id=str(owner_id),
        model_id=plan.model_id,
        file_name=plan.file_name,
        size_bytes=plan.size_bytes,
        sha256=plan.sha256 if done else None,
    )


async def list_finished(
    session: AsyncSession,
    store: DownloadStore,
    owner_id: uuid.UUID,
    limit: int,
    offset: int,
) -> tuple[list[tuple[uuid.UUID, DownloadRecord]], int]:
    """The owner's succeeded downloads, newest first, and how many jobs there are.

    A job whose record file is gone is left out of the page but still counted.
    """
    jobs, total = await jobs_service.list_jobs(
        session, owner_id, KIND, JobStatus.SUCCEEDED, limit, offset
    )
    page = [(job.id, record) for job in jobs if (record := store.read(job.id))]
    return page, total

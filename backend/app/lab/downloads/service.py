"""Download a Hub weight file or a whole model folder as a job, checked by hash."""

import hashlib
import hmac
import re
import shutil
import threading
import time
import uuid
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.core.jobs import service as jobs_service
from app.core.jobs.models import JobStatus
from app.core.jobs.runner import JobFailure, JobHandler
from app.lab.catalog.errors import HubAccessDeniedError, HubUnavailableError
from app.lab.downloads.domain import DownloadPlan, DownloadRecord, FolderPlan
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
_GIT_SHA1 = re.compile(r"^[0-9a-f]{40}$")
# What Transformers and vLLM read from the top level of a repo; other weight
# formats, docs and sub-folders (onnx/, original/) are left out.
_FOLDER_SUFFIXES = (".safetensors", ".json", ".tiktoken", ".jinja")
_FOLDER_NAMES = frozenset({"tokenizer.model", "merges.txt", "vocab.txt"})
# The file name of a folder in keys and records: a real file name is never empty.
FOLDER_FILE_NAME = ""
# More files than any real model folder: a hostile repo cannot flood the disk
# with tiny files or the job with requests.
MAX_FOLDER_FILES = 1000
# shortcut: one process runs the jobs, so a thread lock serialises folder installs;
# a file lock if jobs ever run in several processes.
_INSTALL_LOCK = threading.Lock()


class DownloadContext(Protocol):
    """What the download needs of a job context (a fake in tests)."""

    @property
    def job_id(self) -> uuid.UUID: ...

    def log(self, line: str) -> None: ...

    def set_progress(
        self,
        percent: int,
        message: str | None = None,
        bytes_per_second: int | None = None,
        eta_seconds: int | None = None,
    ) -> None: ...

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


def _model_info(client: HubClient, model_id: str) -> JsonObject:
    try:
        return client.model_info(model_id)
    except ModelNotFoundError:
        raise NotFoundError("model_not_found", "Model not found on the Hub") from None
    except HubAccessError:
        raise HubAccessDeniedError() from None
    except HubError:
        raise HubUnavailableError() from None


def _siblings(info: JsonObject) -> list[JsonObject]:
    siblings = info.get("siblings")
    return [_dict(s) for s in (siblings if isinstance(siblings, list) else [])]


def _file_plan(
    sibling: JsonObject, models_root: Path, model_id: str, *, git_ok: bool
) -> DownloadPlan:
    """The Hub's size and hash of one file: SHA-256 for LFS, else (if allowed) git's."""
    file_name = str(sibling.get("rfilename"))
    lfs = _dict(sibling.get("lfs"))
    sha, size = lfs.get("sha256"), lfs.get("size", sibling.get("size"))
    # The blobId of an LFS file hashes its pointer, not its bytes: never use it,
    # even when the `lfs` field is empty.
    blob = sibling.get("blobId") if git_ok and "lfs" not in sibling else None
    if isinstance(sha, str) and _SHA256.match(sha):
        sha256, git_sha1 = sha, None
    elif isinstance(blob, str) and _GIT_SHA1.match(blob):
        sha256, git_sha1 = None, blob
    else:
        raise HashUnavailableError()
    if not isinstance(size, int) or isinstance(size, bool) or size < 0:
        raise WeightFileNotFoundError()
    try:
        destination = safe_destination(models_root, model_id, file_name)
    except UnsafePathError:
        raise WeightFileNotFoundError() from None
    return DownloadPlan(
        model_id, file_name, size, sha256, destination, models_root, git_sha1
    )


def plan_download(
    client: HubClient, models_root: Path, model_id: str, file_name: str
) -> DownloadPlan:
    """Check the request against the Hub; the Hub's size and hash are the truth."""
    info = _model_info(client, model_id)
    sibling = next(
        (s for s in _siblings(info) if s.get("rfilename") == file_name), None
    )
    if sibling is None or not file_name.endswith(WEIGHT_EXTENSIONS):
        raise WeightFileNotFoundError()
    return _file_plan(sibling, models_root, model_id, git_ok=False)


def _in_folder(name: object) -> bool:
    if not isinstance(name, str) or "/" in name:
        return False
    return name.endswith(_FOLDER_SUFFIXES) or name in _FOLDER_NAMES


def plan_folder(client: HubClient, models_root: Path, model_id: str) -> FolderPlan:
    """The top-level files a safetensors (AWQ, GPTQ, FP8) model folder needs.

    One unsafe or unhashed file refuses the whole folder: nothing half-checked runs.
    So do too many files, and two names that are one file on a case-insensitive disk
    (`Config.json`, `config.json`): the second would silently replace the first.
    """
    info = _model_info(client, model_id)
    wanted = [s for s in _siblings(info) if _in_folder(s.get("rfilename"))]
    names = [str(s.get("rfilename")) for s in wanted]
    has_weights = any(n.endswith(".safetensors") for n in names)
    if "config.json" not in names or not has_weights:
        raise WeightFileNotFoundError()
    if len(names) > MAX_FOLDER_FILES:
        raise WeightFileNotFoundError()
    if len({n.casefold() for n in names}) != len(names):
        raise WeightFileNotFoundError()
    files = tuple(_file_plan(s, models_root, model_id, git_ok=True) for s in wanted)
    return FolderPlan(model_id, files, models_root)


def _require_inside(root: Path | None, folder: Path) -> None:
    if root is not None and not folder.resolve().is_relative_to(root.resolve()):
        raise JobFailure(
            "unsafe_path", "The file would be written outside the models folder."
        )


def _make_folder(root: Path | None, folder: Path) -> None:
    """Check before creating (no folder outside), and after (a symlink swapped in)."""
    _require_inside(root, folder)
    folder.mkdir(parents=True, exist_ok=True)
    _require_inside(root, folder)


def _part(plan: DownloadPlan, job_id: uuid.UUID) -> Path:
    return plan.destination.with_name(f"{plan.destination.name}.{job_id}.part")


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
    _make_folder(plan.models_root, plan.destination.parent)
    if disk_free(plan.destination.parent) < plan.size_bytes:
        raise JobFailure("disk_full", "Not enough free disk space for this file.")
    part = _part(plan, ctx.job_id)
    ctx.log(f"Downloading {plan.file_name} ({plan.size_bytes} bytes)")
    try:
        streamed = _stream_to(
            ctx, plan, source, part, chunk_size, check_interval_s, 0, plan.size_bytes
        )
        if streamed is None:
            ctx.log("Cancelled; partial file removed")
            return
        ctx.set_progress(100)
        if ctx.is_cancelled():  # a cancel that came after the last check
            ctx.log("Cancelled; file not installed")
            return
        part.replace(plan.destination)
    finally:
        part.unlink(missing_ok=True)
    ctx.log("SHA-256 verified")


def run_folder_download(
    ctx: DownloadContext,
    plan: FolderPlan,
    source: HubFileSource,
    store: DownloadStore,
    *,
    chunk_size: int = CHUNK_BYTES,
    check_interval_s: float = CHECK_INTERVAL_SECONDS,
    disk_free: Callable[[Path], int] = lambda path: shutil.disk_usage(path).free,
) -> str | None:
    """Stream every file into a `.part` and verify it; install them only if all match.

    Returns the SHA-256 of the folder's manifest, or None when cancelled. A failure or
    a cancel removes every part and leaves the files already there untouched. If
    moving the verified files into place fails half way, the folder keeps its install
    marker, so no finished record accepts it until a later install succeeds.
    """
    folders = {file.destination.parent for file in plan.files}
    for folder in folders:
        _make_folder(plan.models_root, folder)
    if any(disk_free(folder) < plan.size_bytes for folder in folders):
        raise JobFailure("disk_full", "Not enough free disk space for this folder.")
    parts = [_part(file, ctx.job_id) for file in plan.files]
    total, done, hashes = plan.size_bytes, 0, []
    ctx.log(f"Downloading {len(plan.files)} files of {plan.model_id} ({total} bytes)")
    try:
        for file, part in zip(plan.files, parts, strict=True):
            ctx.log(f"Downloading {file.file_name} ({file.size_bytes} bytes)")
            sha = _stream_to(
                ctx, file, source, part, chunk_size, check_interval_s, done, total
            )
            if sha is None:
                ctx.log("Cancelled; partial files removed")
                return None
            hashes.append(sha)
            done += file.size_bytes
        ctx.set_progress(100)
        if ctx.is_cancelled():  # a cancel that came after the last check
            ctx.log("Cancelled; folder not installed")
            return None
        _install(plan, parts, store)
    finally:
        for part in parts:
            part.unlink(missing_ok=True)
    ctx.log("Every file verified against the Hub")
    return _manifest([file.file_name for file in plan.files], hashes)


def _install(plan: FolderPlan, parts: list[Path], store: DownloadStore) -> None:
    """Move every verified part into place; the marker stays if one move fails."""
    with _INSTALL_LOCK:
        store.mark_installing(plan.model_id)
        try:
            for file, part in zip(plan.files, parts, strict=True):
                part.replace(file.destination)
        except OSError:  # the text holds paths: never stored
            raise JobFailure(
                "install_failed",
                "The verified files could not be put in place; download again.",
            ) from None
        store.clear_installing(plan.model_id)


def _manifest(names: list[str], hashes: list[str]) -> str:
    """SHA-256 of `<sha256>  <name>` lines sorted by name (the `sha256sum` format)."""
    lines = "".join(
        f"{sha}  {name}\n" for name, sha in sorted(zip(names, hashes, strict=True))
    )
    return hashlib.sha256(lines.encode()).hexdigest()


def _stream_to(
    ctx: DownloadContext,
    plan: DownloadPlan,
    source: HubFileSource,
    part: Path,
    chunk_size: int,
    check_interval_s: float,
    done_before: int,
    total: int,
) -> str | None:
    """The file's SHA-256; None when cancelled. JobFailure on bad size, hash or link.

    Progress is `done_before + written` out of `total` (a folder spans several files).
    """
    digest, written, last_check = hashlib.sha256(), 0, time.monotonic()
    last_written = 0
    git = hashlib.sha1(b"blob %d\0" % plan.size_bytes, usedforsecurity=False)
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
                    if plan.git_sha1 is not None:
                        git.update(chunk)
                    now = time.monotonic()
                    if now - last_check >= check_interval_s:
                        if ctx.is_cancelled():
                            return None
                        speed = int(
                            (written - last_written) / max(now - last_check, 1e-9)
                        )
                        left = total - done_before - written
                        ctx.set_progress(
                            _percent(done_before + written, total),
                            bytes_per_second=speed,
                            eta_seconds=-(-left // speed) if speed > 0 else None,
                        )
                        last_check, last_written = now, written
    except (HubError, OSError):
        raise JobFailure(
            "download_interrupted", "The download was interrupted."
        ) from None
    if written != plan.size_bytes:
        raise JobFailure("size_mismatch", "The file is smaller than the Hub says.")
    sha256 = digest.hexdigest()
    expected, actual = (
        (plan.sha256, sha256) if plan.sha256 else (plan.git_sha1, git.hexdigest())
    )
    if expected is None or not hmac.compare_digest(actual, expected):
        raise JobFailure(
            "sha256_mismatch", "The file does not match the Hub's SHA-256."
        )
    return sha256


def _percent(written: int, size: int) -> int:
    return 100 if size == 0 else min(99, written * 100 // size)


@dataclass(frozen=True)
class PreparedDownload:
    """A checked download, ready to become a job."""

    key: Key
    handler: JobHandler
    start_record: Callable[[uuid.UUID], DownloadRecord]


def prepare_download(
    client: HubClient,
    source: HubFileSource,
    store: DownloadStore,
    models_root: Path,
    owner_id: uuid.UUID,
    model_id: str,
    file_name: str | None,
) -> PreparedDownload:
    """One weight file when `file_name` is given, else the whole model folder."""
    if file_name is None:
        folder = plan_folder(client, models_root, model_id)
        return PreparedDownload(
            (owner_id, folder.model_id, FOLDER_FILE_NAME),
            _folder_handler(folder, source, store, owner_id),
            lambda job_id: _folder_record(job_id, owner_id, folder, None),
        )
    plan = plan_download(client, models_root, model_id, file_name)
    return PreparedDownload(
        (owner_id, plan.model_id, plan.file_name),
        make_handler(plan, source, store, owner_id),
        lambda job_id: start_record(job_id, owner_id, plan),
    )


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


def _folder_handler(
    plan: FolderPlan,
    source: HubFileSource,
    store: DownloadStore,
    owner_id: uuid.UUID,
) -> JobHandler:
    def handler(ctx: DownloadContext) -> None:
        manifest = run_folder_download(ctx, plan, source, store)
        if manifest is not None and not ctx.is_cancelled():
            store.write(_folder_record(ctx.job_id, owner_id, plan, manifest))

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


def _folder_record(
    job_id: uuid.UUID, owner_id: uuid.UUID, plan: FolderPlan, manifest: str | None
) -> DownloadRecord:
    return DownloadRecord(
        job_id=str(job_id),
        owner_id=str(owner_id),
        model_id=plan.model_id,
        file_name=FOLDER_FILE_NAME,
        size_bytes=plan.size_bytes,
        sha256=manifest,
        kind="folder",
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


def finished_folder_size(
    store: DownloadStore, owner_id: uuid.UUID, model_id: str
) -> int | None:
    """Size of the owner's finished download of this model folder; None if none."""
    if store.is_installing(model_id):
        return None  # being installed, or the last install failed half way
    # shortcut: reads every record; index them if downloads reach the thousands.
    for record in store.records():
        if (
            record.kind == "folder"
            and record.owner_id == str(owner_id)
            and record.model_id == model_id
            and record.sha256 is not None  # written only once every file matched
        ):
            return record.size_bytes
    return None


async def download_exists(
    session: AsyncSession, store: DownloadStore, owner_id: uuid.UUID, job_id: uuid.UUID
) -> bool:
    """True when `job_id` is a download job of the owner with a record."""
    job = await jobs_service.get_job(session, owner_id, job_id)
    return job is not None and job.kind == KIND and store.read(job_id) is not None

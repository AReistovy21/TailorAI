"""Colab LoRA / QLoRA training runner on top of `ColabDetachedRunner` (P11.10c).

Uploads the local JSONL dataset before launch, runs the detached training worker
on a temporary Colab runtime, polls progress and elapsed time, downloads and
SHA-256-verifies every adapter file into `dest_dir`, and always deletes the
runtime in `finally`.

Trust boundary: local SHA-256 verification proves the adapter transfer from
Colab arrived intact (the expected hashes originate from the same untrusted
Colab runtime), not that the adapter weights are benign.
"""

import contextlib
import hmac
import logging
import shutil
import uuid
from collections.abc import Callable
from pathlib import Path

from app.lab.machines.colab.errors import ColabError, ColabUnavailableError
from app.lab.machines.colab.protocol import ColabApi, ColabRuntime
from app.lab.machines.colab.runner.base import (
    _BASE_SCRIPT_LEAK_MARKERS,
    DEFAULT_MAX_FAILED_POLLS,
    DEFAULT_MAX_TOTAL_LOG_CHARS,
    DEFAULT_TIMEOUT_S,
    MAX_LOG_LINE_CHARS,
    ColabCancelledError,
    ColabDetachedRunner,
    ColabExecutionError,
    ColabIntegrityError,
    ColabJobConfig,
    ColabTimeoutError,
    _collect_host_paths,
    _ensure_runtime_eligible,
    _hash_file_bounded,
    _map_colab_error,
    _proxy_path,
)
from app.lab.machines.colab.runner.base import (
    DEFAULT_POLL_INTERVAL_S as _BASE_DEFAULT_POLL_INTERVAL_S,
)
from app.lab.machines.colab.train.script import (
    MAX_ADAPTER_FILE_BYTES,
    REMOTE_ERROR_PATH,
    REMOTE_RESULT_PATH,
    ProgressEvent,
    build_kill_script,
    build_launcher_script,
    build_poll_script,
    parse_progress_line,
    parse_result_json,
)
from app.lab.machines.colab.train.spec import (
    REMOTE_WORK_DIR,
    TrainResult,
    TrainSpec,
    adapter_dirname_for_spec,
)

DEFAULT_POLL_INTERVAL_S: float = _BASE_DEFAULT_POLL_INTERVAL_S

_TRAIN_SCRIPT_LEAK_MARKERS: tuple[str, ...] = (
    "PIP_PACKAGES =",
    "SFTTrainer(",
    "AutoModelForCausalLM.from_pretrained(",
    "def _collect_adapter_files(",
)

logger = logging.getLogger(__name__)

__all__ = [
    "DEFAULT_MAX_FAILED_POLLS",
    "DEFAULT_MAX_TOTAL_LOG_CHARS",
    "DEFAULT_POLL_INTERVAL_S",
    "DEFAULT_TIMEOUT_S",
    "MAX_LOG_LINE_CHARS",
    "ColabCancelledError",
    "ColabExecutionError",
    "ColabIntegrityError",
    "ColabTimeoutError",
    "ColabTrainRunner",
]


class ColabTrainRunner:
    """Execute one public-model LoRA / QLoRA job on Google Colab and verify output."""

    def __init__(
        self,
        api: ColabApi,
        log: Callable[[str], None],
        is_cancelled: Callable[[], bool],
        dest_dir: Path,
        *,
        timeout_s: float = DEFAULT_TIMEOUT_S,
        clock: Callable[[], float] | None = None,
        sleep: Callable[[float], None] | None = None,
        poll_interval_s: float | None = None,
        max_failed_polls: int = DEFAULT_MAX_FAILED_POLLS,
        max_total_log_chars: int = DEFAULT_MAX_TOTAL_LOG_CHARS,
        on_progress: Callable[[ProgressEvent], None] | None = None,
        on_elapsed: Callable[[float], None] | None = None,
    ) -> None:
        self._api = api
        self._log = log
        self._dest_dir = dest_dir
        self._on_progress = on_progress
        effective_poll = (
            DEFAULT_POLL_INTERVAL_S if poll_interval_s is None else poll_interval_s
        )
        self._runner = ColabDetachedRunner(
            api,
            self._handle_log,
            is_cancelled,
            dest_dir,
            timeout_s=timeout_s,
            clock=clock,
            sleep=sleep,
            poll_interval_s=effective_poll,
            max_failed_polls=max_failed_polls,
            max_total_log_chars=max_total_log_chars,
            on_elapsed=on_elapsed,
        )

    def _handle_log(self, line: str) -> None:
        if self._on_progress is not None:
            event = parse_progress_line(line)
            if event is not None:
                self._on_progress(event)
        self._log(line)

    def run(self, spec: TrainSpec, dataset_path: Path) -> TrainResult:
        """Provision a Colab runtime, upload dataset, train, and download adapter."""
        if dataset_path.name != spec.dataset_filename:
            raise ValueError("dataset_path filename must match spec.dataset_filename")
        self._runner._check_cancelled()
        started_at = self._runner._clock()
        deadline = started_at + self._runner._timeout_s

        adapter_dirname = adapter_dirname_for_spec(spec)
        expected_remote_dir = f"{REMOTE_WORK_DIR}/{adapter_dirname}"
        launcher_script = build_launcher_script(spec)
        job = ColabJobConfig(
            launcher_script=launcher_script,
            expected_remote_path=expected_remote_dir,
            expected_filename=adapter_dirname,
            max_bytes=MAX_ADAPTER_FILE_BYTES,
            accelerator=spec.accelerator,
            high_ram=False,
            upload_files=(dataset_path,),
            remote_upload_dir=REMOTE_WORK_DIR,
            remote_result_path=REMOTE_RESULT_PATH,
            remote_error_path=REMOTE_ERROR_PATH,
            session_prefix="train",
            script_leak_markers=_TRAIN_SCRIPT_LEAK_MARKERS,
            poll_script_builder=build_poll_script,
            kill_script_builder=build_kill_script,
        )

        host_paths = _collect_host_paths(self._dest_dir, job.upload_files)
        secrets: set[str] = set()
        leak_markers = _BASE_SCRIPT_LEAK_MARKERS + job.script_leak_markers

        runtime_specs = self._runner._list_runtime_specs(
            secrets, host_paths, job.launcher_script, leak_markers
        )
        _ensure_runtime_eligible(job.accelerator, job.high_ram, runtime_specs)

        runtime = self._runner._create_runtime(
            job.accelerator,
            job.high_ram,
            secrets,
            host_paths,
            job.launcher_script,
            leak_markers,
        )
        try:
            if runtime.connection_info is not None and runtime.connection_info.token:
                secrets.add(runtime.connection_info.token)

            self._runner._emit_log(
                f"Colab runtime ready (accelerator: {runtime.accelerator}, "
                f"shape: {runtime.shape})",
                secrets,
            )

            self._runner._upload_files(
                runtime,
                job.upload_files,
                remote_upload_dir=job.remote_upload_dir,
                deadline=deadline,
                secrets=secrets,
                host_paths=host_paths,
                script_body=job.launcher_script,
                leak_markers=leak_markers,
            )

            session = f"{job.session_prefix}-{uuid.uuid4().hex[:16]}"
            self._runner._launch_worker(
                runtime,
                session,
                job.launcher_script,
                kill_script_builder=job.kill_script_builder,
                secrets=secrets,
                host_paths=host_paths,
                leak_markers=leak_markers,
            )
            self._runner._poll_until_finished(
                runtime,
                session,
                job=job,
                started_at=started_at,
                deadline=deadline,
                secrets=secrets,
                host_paths=host_paths,
                leak_markers=leak_markers,
            )
            self._runner._check_cancelled()
            self._runner._check_deadline(deadline)

            result = self._fetch_train_result(
                runtime,
                adapter_dirname=adapter_dirname,
                job=job,
                secrets=secrets,
                host_paths=host_paths,
                leak_markers=leak_markers,
            )
            self._download_adapter_files(
                runtime,
                result,
                adapter_dirname=adapter_dirname,
                deadline=deadline,
                secrets=secrets,
                host_paths=host_paths,
                script=job.launcher_script,
                leak_markers=leak_markers,
            )
            return result
        finally:
            self._runner._cleanup_runtime(runtime.runtime_id, secrets)

    def _fetch_train_result(
        self,
        runtime: ColabRuntime,
        *,
        adapter_dirname: str,
        job: ColabJobConfig,
        secrets: set[str],
        host_paths: tuple[str, ...],
        leak_markers: tuple[str, ...],
    ) -> TrainResult:
        try:
            raw_bytes = self._api.download(
                runtime.runtime_id, _proxy_path(job.remote_result_path)
            )
        except ColabError as err:
            raise _map_colab_error(
                err,
                secrets=secrets,
                host_paths=host_paths,
                script_body=job.launcher_script,
                leak_markers=leak_markers,
            ) from None
        except Exception as err:  # noqa: BLE001
            logger.warning("Could not download result.json (%s)", type(err).__name__)
            raise ColabUnavailableError(
                "Could not read training result metadata from Google Colab."
            ) from None

        try:
            raw_json = raw_bytes.decode("utf-8").strip()
            return parse_result_json(raw_json, adapter_dirname)
        except (UnicodeDecodeError, ValueError):
            raise ColabExecutionError(
                "Colab training returned malformed RESULT JSON."
            ) from None

    def _download_adapter_files(
        self,
        runtime: ColabRuntime,
        result: TrainResult,
        *,
        adapter_dirname: str,
        deadline: float,
        secrets: set[str],
        host_paths: tuple[str, ...],
        script: str,
        leak_markers: tuple[str, ...],
    ) -> None:
        if self._dest_dir.is_symlink() or self._dest_dir.is_junction():
            raise ColabIntegrityError("Refused to write adapter into a symbolic link.")

        created_dest_dir = not self._dest_dir.exists()
        try:
            self._dest_dir.mkdir(parents=True, exist_ok=True)
            dest_root = self._dest_dir.resolve()
        except OSError:
            raise ColabError(
                "colab_io_error",
                "Could not prepare the local adapter folder.",
            ) from None

        expected_prefix = f"{REMOTE_WORK_DIR}/{adapter_dirname}/"
        staged: list[tuple[Path, Path]] = []
        seen_rel: set[str] = set()

        try:
            for entry in result.files:
                self._runner._check_cancelled()
                self._runner._check_deadline(deadline)

                if not entry.path.startswith(expected_prefix):
                    raise ColabExecutionError(
                        "Colab training returned an unexpected adapter file path."
                    )
                rel_str = entry.path[len(expected_prefix) :]
                if not rel_str or rel_str in seen_rel:
                    raise ColabExecutionError(
                        "Colab training returned a duplicate or empty adapter path."
                    )
                seen_rel.add(rel_str)

                candidate = dest_root.joinpath(*rel_str.split("/"))
                _ensure_no_symlink_components(dest_root, candidate)
                try:
                    candidate.parent.mkdir(parents=True, exist_ok=True)
                except OSError:
                    raise ColabError(
                        "colab_io_error",
                        "Could not prepare the local adapter subfolder.",
                    ) from None

                if candidate.is_symlink() or candidate.is_junction():
                    raise ColabIntegrityError("Refused to overwrite a symbolic link.")
                dest_path = candidate.resolve()
                if not dest_path.is_relative_to(dest_root) or dest_path == dest_root:
                    raise ColabIntegrityError(
                        "Adapter output path leaves the destination folder."
                    )

                tmp_path = (
                    dest_path.parent / f".{dest_path.name}.{uuid.uuid4().hex[:12]}.part"
                )
                staged.append((tmp_path, dest_path))

                self._runner._emit_log(f"Downloading {rel_str} from Colab...", secrets)
                try:
                    downloaded_size, _reported_sha = self._api.download_to(
                        runtime.runtime_id,
                        _proxy_path(entry.path),
                        tmp_path,
                        MAX_ADAPTER_FILE_BYTES,
                    )
                except ColabError as err:
                    raise _map_colab_error(
                        err,
                        secrets=secrets,
                        host_paths=host_paths,
                        script_body=script,
                        leak_markers=leak_markers,
                    ) from None
                except OSError:
                    raise ColabError(
                        "colab_io_error",
                        "Could not write the downloaded adapter file locally.",
                    ) from None
                except Exception as err:  # noqa: BLE001
                    logger.warning(
                        "Colab adapter download_to failed (%s)", type(err).__name__
                    )
                    raise ColabUnavailableError(
                        "Failed to download adapter files from Google Colab."
                    ) from None

                self._runner._check_cancelled()

                try:
                    local_size, local_sha256 = _hash_file_bounded(
                        tmp_path, MAX_ADAPTER_FILE_BYTES
                    )
                except OSError:
                    raise ColabError(
                        "colab_io_error",
                        "Could not read downloaded adapter file for verification.",
                    ) from None

                if (
                    local_size > MAX_ADAPTER_FILE_BYTES
                    or local_size != entry.size
                    or downloaded_size != local_size
                ):
                    raise ColabIntegrityError(
                        "Downloaded adapter file size did not match expected output."
                    )
                if not hmac.compare_digest(local_sha256, entry.sha256):
                    raise ColabIntegrityError(
                        "Downloaded adapter file SHA-256 did not match checksum."
                    )

            for tmp_path, dest_path in staged:
                try:
                    tmp_path.replace(dest_path)
                except OSError:
                    raise ColabError(
                        "colab_io_error",
                        "Could not move verified adapter file into place.",
                    ) from None
        except BaseException:
            for tmp_path, dest_path in staged:
                with contextlib.suppress(OSError):
                    tmp_path.unlink(missing_ok=True)
                with contextlib.suppress(OSError):
                    dest_path.unlink(missing_ok=True)
            if created_dest_dir:
                shutil.rmtree(self._dest_dir, ignore_errors=True)
            raise


def _ensure_no_symlink_components(dest_root: Path, candidate: Path) -> None:
    rel_parts = candidate.relative_to(dest_root).parts
    current = dest_root
    for part in rel_parts[:-1]:
        current = current / part
        if current.is_symlink() or current.is_junction():
            raise ColabIntegrityError("Refused to follow a symbolic link in output.")

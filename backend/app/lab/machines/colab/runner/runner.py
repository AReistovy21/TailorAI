"""Colab quantization job runner (P11.8k part 3, detached worker + short polls).

Runs one public Hugging Face -> GGUF quantization as a detached process on a
temporary Colab runtime, polling log byte offsets with short `execute_code`
calls (avoiding Colab's ~5-minute stream cutoff and KeyboardInterrupt on
re-attach), downloading the GGUF into a fresh per-job subfolder, and always
deleting the runtime in `finally`.

Trust boundary: local SHA-256 verification only proves the file transfer from
Colab arrived intact (because the expected hash originates from the same
untrusted Colab runtime), not that the GGUF matches the original Hugging Face
weights.
"""

import contextlib
import hashlib
import hmac
import json
import logging
import re
import time
import uuid
from collections import deque
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from app.lab.machines.colab.errors import (
    ColabAuthError,
    ColabError,
    ColabNotFoundError,
    ColabQuotaError,
    ColabUnavailableError,
)
from app.lab.machines.colab.protocol import (
    ColabApi,
    ColabRuntime,
    ExecutionResult,
    RuntimeShape,
    RuntimeSpec,
    RuntimeVariant,
)
from app.lab.machines.colab.runner.script import (
    EXPECTED_REMOTE_CWD,
    LAUNCHED_MARKER,
    POLL_MARKER,
    REMOTE_BASE,
    REMOTE_ERROR_PATH,
    REMOTE_RESULT_PATH,
    REMOTE_WORK_DIR,
    build_kill_script,
    build_launcher_script,
    build_poll_script,
)
from app.lab.machines.colab.runner.spec import (
    QuantizeSpec,
    RunResult,
    output_filename_for_spec,
)

DEFAULT_TIMEOUT_S: float = 3 * 60 * 60  # 3 hours overall run limit
DEFAULT_POLL_INTERVAL_S: float = 10.0
DEFAULT_MAX_FAILED_POLLS: int = 30
MAX_LOG_LINE_CHARS: int = 8 * 1024
DEFAULT_MAX_TOTAL_LOG_CHARS: int = 5 * 1024 * 1024
_HASH_CHUNK_BYTES: int = 1024 * 1024
_MAX_USER_MESSAGE_LEN: int = 300
_TAIL_LINES_CAP: int = 20
_LINE_BREAK_RE: re.Pattern[str] = re.compile(r"\r\n|\r|\n")
_SHA256_RE: re.Pattern[str] = re.compile(r"\A[0-9a-f]{64}\Z")
_SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?i)(Bearer\s+)[^\s\"',;]+"),
    re.compile(r"(?i)(X-Colab-Runtime-Proxy-Token\s*:\s*)[^\s\"',;]+"),
    re.compile(
        r"(?i)((?:access_token|refresh_token|hf_token|token)\s*[=:]\s*)[^\s\"',;]+"
    ),
    re.compile(r"\bya29\.[A-Za-z0-9._-]{6,}"),
    re.compile(r"\b1//[A-Za-z0-9._-]{6,}"),
    re.compile(r"\bhf_[A-Za-z0-9]{6,}"),
)
_HOST_PATH_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"[A-Za-z]:[\\/][^\s\"'`<>|]+"),
    re.compile(r"\\\\[^\s\"'`<>|]+"),
    re.compile(r"(?<![A-Za-z0-9_])/(?:[A-Za-z0-9._-]+/)+[A-Za-z0-9._-]*"),
)
_SCRIPT_LEAK_MARKERS: tuple[str, ...] = (
    "LLAMA_CPP_REPO =",
    "LLAMA_CPP_TAG =",
    "snapshot_download(",
    "def _find_quantize_binary(",
    "WORKER_SOURCE =",
)

logger = logging.getLogger(__name__)


class ColabTimeoutError(ColabError):
    """Colab quantization exceeded the overall execution deadline."""

    status = 504

    def __init__(self, message: str = "Google Colab quantization timed out.") -> None:
        super().__init__("colab_timeout", message)


class ColabCancelledError(ColabError):
    """Colab quantization was cancelled by the caller."""

    status = 409

    def __init__(
        self, message: str = "Google Colab quantization was cancelled."
    ) -> None:
        super().__init__("colab_cancelled", message)


class ColabExecutionError(ColabError):
    """Remote Python execution on the Colab kernel failed or returned bad output."""

    status = 502

    def __init__(
        self, message: str = "Google Colab quantization script failed."
    ) -> None:
        super().__init__("colab_execution_error", message)


class ColabIntegrityError(ColabError):
    """Downloaded GGUF artifact failed size or SHA-256 verification."""

    status = 502

    def __init__(
        self, message: str = "Downloaded GGUF artifact failed integrity verification."
    ) -> None:
        super().__init__("colab_integrity_error", message)


@dataclass(frozen=True)
class _PollStatus:
    offset: int
    alive: bool
    has_result: bool
    has_error: bool
    log: str


@dataclass(frozen=True)
class _ParsedResult:
    remote_path: str
    filename: str
    size: int
    sha256: str


class ColabQuantizeRunner:
    """Execute one public-model quantization job on Google Colab and verify transfer.

    The pipeline runs in a detached OS process on the runtime and is monitored
    via short offset-based poll calls. SHA-256 verification only proves the
    downloaded GGUF arrived intact (the expected hash comes from the same
    untrusted Colab runtime), not that the GGUF matches the original Hugging
    Face weights.
    """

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
        poll_interval_s: float = DEFAULT_POLL_INTERVAL_S,
        max_failed_polls: int = DEFAULT_MAX_FAILED_POLLS,
        max_total_log_chars: int = DEFAULT_MAX_TOTAL_LOG_CHARS,
    ) -> None:
        if timeout_s <= 0:
            raise ValueError("timeout_s must be positive")
        if poll_interval_s < 0:
            raise ValueError("poll_interval_s must be non-negative")
        if max_failed_polls < 1:
            raise ValueError("max_failed_polls must be at least 1")
        if max_total_log_chars <= 0:
            raise ValueError("max_total_log_chars must be positive")
        self._api = api
        self._log = log
        self._is_cancelled = is_cancelled
        self._dest_dir = dest_dir
        self._timeout_s = timeout_s
        self._max_total_log_chars = max_total_log_chars
        self._clock: Callable[[], float] = (
            clock if clock is not None else time.monotonic
        )
        self._sleep: Callable[[float], None] = (
            sleep if sleep is not None else time.sleep
        )
        self._poll_interval_s = poll_interval_s
        self._max_failed_polls = max_failed_polls

    def run(self, spec: QuantizeSpec) -> RunResult:
        """Provision a Colab runtime, run detached quantization, download GGUF."""
        self._check_cancelled()
        deadline = self._clock() + self._timeout_s
        expected_filename = output_filename_for_spec(spec)
        expected_remote_path = f"{REMOTE_WORK_DIR}/{expected_filename}"
        launcher_script = build_launcher_script(spec)
        host_paths = _collect_host_paths(self._dest_dir)
        secrets: set[str] = set()

        runtime_specs = self._list_runtime_specs(secrets, host_paths, launcher_script)
        _ensure_spec_eligible(spec, runtime_specs)

        runtime = self._create_runtime(spec, secrets, host_paths, launcher_script)
        try:
            if runtime.connection_info is not None and runtime.connection_info.token:
                secrets.add(runtime.connection_info.token)

            self._emit_log(
                f"Colab runtime ready (accelerator: {runtime.accelerator}, "
                f"shape: {runtime.shape})",
                secrets,
            )

            session = f"quant-{uuid.uuid4().hex[:16]}"
            self._launch_worker(
                runtime,
                session,
                launcher_script,
                secrets=secrets,
                host_paths=host_paths,
            )
            self._poll_until_finished(
                runtime,
                session,
                deadline=deadline,
                secrets=secrets,
                host_paths=host_paths,
                script_body=launcher_script,
            )
            self._check_cancelled()
            self._check_deadline(deadline)

            parsed = self._fetch_result_metadata(
                runtime,
                expected_remote_path=expected_remote_path,
                expected_filename=expected_filename,
                max_bytes=spec.max_bytes,
                secrets=secrets,
                host_paths=host_paths,
                script=launcher_script,
            )
            return self._download_and_verify(
                runtime,
                parsed,
                max_bytes=spec.max_bytes,
                deadline=deadline,
                secrets=secrets,
                host_paths=host_paths,
                script=launcher_script,
            )
        finally:
            self._cleanup_runtime(runtime.runtime_id, secrets)

    def _list_runtime_specs(
        self,
        secrets: set[str],
        host_paths: tuple[str, ...],
        script: str,
    ) -> list[RuntimeSpec]:
        try:
            return self._api.list_runtime_specs()
        except ColabError as err:
            raise _map_colab_error(
                err, secrets=secrets, host_paths=host_paths, script_body=script
            ) from None
        except Exception as err:  # noqa: BLE001
            logger.warning("Colab list_runtime_specs failed (%s)", type(err).__name__)
            raise ColabUnavailableError(
                "Could not check Google Colab runtime availability right now."
            ) from None

    def _create_runtime(
        self,
        spec: QuantizeSpec,
        secrets: set[str],
        host_paths: tuple[str, ...],
        script: str,
    ) -> ColabRuntime:
        try:
            return self._api.create_runtime(
                accelerator=spec.accelerator,
                high_ram=spec.high_ram,
            )
        except ColabQuotaError as err:
            reason = _sanitize_user_message(
                err.message,
                fallback="Google Colab quota or capacity limit reached.",
                extra_secrets=secrets,
                host_paths=host_paths,
                script_body=script,
            )
            if "choose another gpu" not in reason.lower():
                reason = f"{reason.rstrip('.')}. Choose another GPU or retry later."
            raise ColabUnavailableError(reason) from None
        except ColabError as err:
            raise _map_colab_error(
                err, secrets=secrets, host_paths=host_paths, script_body=script
            ) from None
        except Exception as err:  # noqa: BLE001  # never leak raw transport exceptions
            logger.warning("Colab create_runtime failed (%s)", type(err).__name__)
            raise ColabUnavailableError(
                "Could not provision a Google Colab runtime right now."
            ) from None

    def _launch_worker(
        self,
        runtime: ColabRuntime,
        session: str,
        launcher_script: str,
        *,
        secrets: set[str],
        host_paths: tuple[str, ...],
    ) -> None:
        self._check_cancelled()
        try:
            res: ExecutionResult = self._api.execute_code(
                runtime.runtime_id,
                session,
                launcher_script,
                str(uuid.uuid4()),
            )
        except ColabError as err:
            raise _map_colab_error(
                err,
                secrets=secrets,
                host_paths=host_paths,
                script_body=launcher_script,
            ) from None
        except Exception as err:  # noqa: BLE001
            logger.warning("Colab launcher failed (%s)", type(err).__name__)
            raise ColabUnavailableError(
                "Could not start quantization worker on Google Colab."
            ) from None

        if res.execution_error is not None:
            raw_detail = (
                f"{res.execution_error.name}: {res.execution_error.value}".strip(": ")
            )
            safe_detail = _sanitize_user_message(
                raw_detail,
                fallback="Failed to launch remote quantization worker.",
                extra_secrets=secrets,
                host_paths=host_paths,
                script_body=launcher_script,
            )
            raise ColabExecutionError(f"Colab launcher failed: {safe_detail}")
        if not res.finished:
            raise ColabExecutionError("Colab launcher did not complete.")
        reported_cwd = _parse_launched_cwd(res.stdout)
        if reported_cwd != EXPECTED_REMOTE_CWD:
            self._kill_worker(runtime.runtime_id, session)
            raise ColabExecutionError(
                f"Colab runtime working directory must be {EXPECTED_REMOTE_CWD} "
                "for file downloads."
            )

    def _poll_until_finished(
        self,
        runtime: ColabRuntime,
        session: str,
        *,
        deadline: float,
        secrets: set[str],
        host_paths: tuple[str, ...],
        script_body: str,
    ) -> None:
        offset = 0
        partial_line = ""
        tail_lines: deque[str] = deque(maxlen=_TAIL_LINES_CAP)
        consecutive_failed_polls = 0
        total_forwarded_chars = 0
        log_truncated = False

        def _forward_worker_line(line: str) -> None:
            nonlocal total_forwarded_chars, log_truncated
            for start in range(0, max(1, len(line)), MAX_LOG_LINE_CHARS):
                segment = line[start : start + MAX_LOG_LINE_CHARS]
                tail_lines.append(segment)
                if log_truncated:
                    continue
                if total_forwarded_chars + len(segment) > self._max_total_log_chars:
                    self._emit_log(
                        "Colab job log truncated (size limit reached); "
                        "continuing to poll...",
                        secrets,
                    )
                    log_truncated = True
                    continue
                total_forwarded_chars += len(segment)
                self._emit_log(segment, secrets)

        def _flush_partial() -> None:
            nonlocal partial_line
            if partial_line:
                line = partial_line
                partial_line = ""
                _forward_worker_line(line)

        while True:
            if self._is_cancelled():
                self._kill_worker(runtime.runtime_id, session)
                raise ColabCancelledError()
            if self._clock() >= deadline:
                self._kill_worker(runtime.runtime_id, session)
                raise ColabTimeoutError()

            poll_script = build_poll_script(offset)
            try:
                res: ExecutionResult = self._api.execute_code(
                    runtime.runtime_id,
                    session,
                    poll_script,
                    str(uuid.uuid4()),
                )
            except (ColabAuthError, ColabNotFoundError, ColabQuotaError) as err:
                raise _map_colab_error(
                    err,
                    secrets=secrets,
                    host_paths=host_paths,
                    script_body=script_body,
                ) from None
            except (ColabError, Exception) as err:  # noqa: BLE001
                logger.warning("Colab poll call failed (%s)", type(err).__name__)
                consecutive_failed_polls += 1
                if consecutive_failed_polls >= self._max_failed_polls:
                    raise ColabUnavailableError(
                        "Lost contact with Google Colab after repeated failed polls."
                    ) from None
                self._sleep_before_next_poll(runtime.runtime_id, session, deadline)
                continue

            if res.execution_error is not None:
                logger.warning(
                    "Colab poll returned kernel error (%s)", res.execution_error.name
                )
                consecutive_failed_polls += 1
                if consecutive_failed_polls >= self._max_failed_polls:
                    raw_detail = (
                        f"{res.execution_error.name}: "
                        f"{res.execution_error.value}".strip(": ")
                    )
                    safe_detail = _sanitize_user_message(
                        raw_detail,
                        fallback="Colab poll script failed.",
                        extra_secrets=secrets,
                        host_paths=host_paths,
                        script_body=script_body,
                    )
                    raise ColabExecutionError(f"Colab poll failed: {safe_detail}")
                self._sleep_before_next_poll(runtime.runtime_id, session, deadline)
                continue

            status = _parse_poll_status(res.stdout) if res.finished else None
            if status is None:
                consecutive_failed_polls += 1
                if consecutive_failed_polls >= self._max_failed_polls:
                    raise ColabUnavailableError(
                        "Lost contact with Google Colab after repeated failed polls."
                    )
                self._sleep_before_next_poll(runtime.runtime_id, session, deadline)
                continue

            consecutive_failed_polls = 0
            offset = max(offset, status.offset)

            if status.log:
                chunk = partial_line + status.log
                parts = _LINE_BREAK_RE.split(chunk)
                partial_line = parts.pop()
                for line in parts:
                    _forward_worker_line(line)
                while len(partial_line) >= MAX_LOG_LINE_CHARS:
                    _forward_worker_line(partial_line[:MAX_LOG_LINE_CHARS])
                    partial_line = partial_line[MAX_LOG_LINE_CHARS:]

            if status.has_result:
                _flush_partial()
                return

            if status.has_error:
                _flush_partial()
                error_msg = self._read_worker_error(
                    runtime,
                    secrets=secrets,
                    host_paths=host_paths,
                    script=script_body,
                )
                raise ColabExecutionError(f"Colab quantization failed: {error_msg}")

            if not status.alive:
                _flush_partial()
                tail_text = " | ".join(line for line in tail_lines if line.strip())
                safe_tail = _sanitize_user_message(
                    tail_text,
                    fallback="Remote worker exited unexpectedly without output.",
                    extra_secrets=secrets,
                    host_paths=host_paths,
                    script_body=script_body,
                )
                raise ColabExecutionError(
                    f"Colab worker exited without writing result: {safe_tail}"
                )

            self._sleep_before_next_poll(runtime.runtime_id, session, deadline)

    def _sleep_before_next_poll(
        self, runtime_id: str, session: str, deadline: float
    ) -> None:
        if self._is_cancelled():
            self._kill_worker(runtime_id, session)
            raise ColabCancelledError()
        remaining = deadline - self._clock()
        if remaining <= 0:
            self._kill_worker(runtime_id, session)
            raise ColabTimeoutError()
        if self._poll_interval_s > 0:
            self._sleep(min(self._poll_interval_s, remaining))

    def _kill_worker(self, runtime_id: str, session: str) -> None:
        try:
            self._api.execute_code(
                runtime_id,
                session,
                build_kill_script(),
                str(uuid.uuid4()),
            )
        except Exception as err:  # noqa: BLE001  # best-effort before delete_runtime
            logger.warning(
                "Best-effort worker kill failed on runtime %s (%s)",
                runtime_id,
                type(err).__name__,
            )

    def _read_worker_error(
        self,
        runtime: ColabRuntime,
        *,
        secrets: set[str],
        host_paths: tuple[str, ...],
        script: str,
    ) -> str:
        fallback = "Remote quantization script raised an error."
        try:
            raw = self._api.download(runtime.runtime_id, _proxy_path(REMOTE_ERROR_PATH))
        except Exception as err:  # noqa: BLE001
            logger.warning("Could not download error.json (%s)", type(err).__name__)
            return fallback
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            return fallback
        if not isinstance(parsed, dict):
            return fallback
        data = cast(dict[str, object], parsed)
        name = data.get("name")
        message = data.get("message")
        pieces = [p for p in (name, message) if isinstance(p, str) and p.strip()]
        raw_detail = ": ".join(pieces)
        return _sanitize_user_message(
            raw_detail,
            fallback=fallback,
            extra_secrets=secrets,
            host_paths=host_paths,
            script_body=script,
        )

    def _fetch_result_metadata(
        self,
        runtime: ColabRuntime,
        *,
        expected_remote_path: str,
        expected_filename: str,
        max_bytes: int,
        secrets: set[str],
        host_paths: tuple[str, ...],
        script: str,
    ) -> _ParsedResult:
        try:
            raw_result_file = self._api.download(
                runtime.runtime_id, _proxy_path(REMOTE_RESULT_PATH)
            )
        except ColabError as err:
            raise _map_colab_error(
                err, secrets=secrets, host_paths=host_paths, script_body=script
            ) from None
        except Exception as err:  # noqa: BLE001
            logger.warning("Could not download result.json (%s)", type(err).__name__)
            raise ColabUnavailableError(
                "Could not read quantization result metadata from Google Colab."
            ) from None

        try:
            raw_json = raw_result_file.decode("utf-8").strip()
        except UnicodeDecodeError:
            raise ColabExecutionError(
                "Colab quantization returned malformed RESULT JSON."
            ) from None
        return _parse_result_json(
            raw_json,
            expected_remote_path=expected_remote_path,
            expected_filename=expected_filename,
            max_bytes=max_bytes,
        )

    def _download_and_verify(
        self,
        runtime: ColabRuntime,
        parsed: _ParsedResult,
        *,
        max_bytes: int,
        deadline: float,
        secrets: set[str],
        host_paths: tuple[str, ...],
        script: str,
    ) -> RunResult:
        try:
            self._dest_dir.mkdir(parents=True, exist_ok=True)
            dest_root = self._dest_dir.resolve()
            # Fresh per-job subfolder guarantees we never overwrite an existing file.
            job_dir = dest_root / f"colab-{uuid.uuid4().hex[:12]}"
            job_dir.mkdir(exist_ok=False)
        except OSError:
            raise ColabError(
                "colab_io_error",
                "Could not prepare the local destination folder.",
            ) from None

        candidate = job_dir / parsed.filename
        if candidate.is_symlink() or candidate.is_junction():
            with contextlib.suppress(OSError):
                job_dir.rmdir()
            raise ColabIntegrityError("Refused to overwrite a symbolic link.")
        dest_path = candidate.resolve()
        if dest_path.parent != job_dir or not dest_path.is_relative_to(dest_root):
            with contextlib.suppress(OSError):
                job_dir.rmdir()
            raise ColabIntegrityError("Output path leaves the destination folder.")

        tmp_path = job_dir / f".{parsed.filename}.{uuid.uuid4().hex[:12]}.part"

        try:
            self._check_cancelled()
            self._check_deadline(deadline)
            self._emit_log(f"Downloading {parsed.filename} from Colab...", secrets)

            try:
                downloaded_size, _reported_sha = self._api.download_to(
                    runtime.runtime_id,
                    _proxy_path(parsed.remote_path),
                    tmp_path,
                    max_bytes,
                )
            except ColabError as err:
                raise _map_colab_error(
                    err, secrets=secrets, host_paths=host_paths, script_body=script
                ) from None
            except OSError:
                raise ColabError(
                    "colab_io_error",
                    "Could not write the downloaded GGUF file locally.",
                ) from None
            except Exception as err:  # noqa: BLE001
                logger.warning("Colab download_to failed (%s)", type(err).__name__)
                raise ColabUnavailableError(
                    "Failed to download the quantized GGUF from Google Colab."
                ) from None

            self._check_cancelled()

            try:
                local_size, local_sha256 = _hash_file_bounded(tmp_path, max_bytes)
            except OSError:
                raise ColabError(
                    "colab_io_error",
                    "Could not read the downloaded GGUF file for verification.",
                ) from None

            if (
                local_size > max_bytes
                or local_size != parsed.size
                or downloaded_size != local_size
            ):
                raise ColabIntegrityError(
                    "Downloaded GGUF size did not match expected output."
                )
            if not hmac.compare_digest(local_sha256, parsed.sha256):
                raise ColabIntegrityError(
                    "Downloaded GGUF SHA-256 did not match expected checksum."
                )
            try:
                tmp_path.replace(dest_path)
            except OSError:
                raise ColabError(
                    "colab_io_error",
                    "Could not move the verified GGUF file into place.",
                ) from None
            return RunResult(path=dest_path, size=local_size, sha256=local_sha256)
        except BaseException:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                logger.warning(
                    "Failed to remove unverified output file %s", parsed.filename
                )
            with contextlib.suppress(OSError):
                job_dir.rmdir()
            raise

    def _cleanup_runtime(self, runtime_id: str, secrets: set[str]) -> None:
        try:
            self._api.delete_runtime(runtime_id)
        except Exception:  # noqa: BLE001  # cleanup failure must not hide real error
            logger.warning("Failed to delete Colab runtime %s", runtime_id)
            try:
                self._emit_log(
                    "Warning: failed to delete Colab runtime during cleanup.",
                    secrets,
                )
            except Exception:  # noqa: BLE001  # broken log sink must not hide real error
                logger.warning("Failed to emit cleanup log for runtime %s", runtime_id)

    def _check_cancelled(self) -> None:
        if self._is_cancelled():
            raise ColabCancelledError()

    def _check_deadline(self, deadline: float) -> None:
        if self._clock() >= deadline:
            raise ColabTimeoutError()

    def _emit_log(self, line: str, secrets: Iterable[str]) -> None:
        self._log(_redact_secrets(line, secrets))


def _ensure_spec_eligible(spec: QuantizeSpec, runtime_specs: list[RuntimeSpec]) -> None:
    """Fail fast with `colab_unavailable` if the requested runtime is not eligible."""
    requested_accel = "NONE" if spec.accelerator is None else spec.accelerator
    requested_variant: RuntimeVariant = (
        "VARIANT_CPU" if requested_accel == "NONE" else "VARIANT_GPU"
    )
    requested_shape: RuntimeShape = (
        "SHAPE_HIGHMEM" if spec.high_ram else "SHAPE_STANDARD"
    )
    for item in runtime_specs:
        if (
            item.variant == requested_variant
            and item.accelerator == requested_accel
            and item.shape == requested_shape
        ):
            if item.is_eligible:
                return
            raise ColabUnavailableError(
                f"Your Google Colab account is not eligible for {requested_accel} "
                f"({requested_shape}). Choose another GPU or retry later."
            )
    raise ColabUnavailableError(
        f"Google Colab does not offer {requested_accel} ({requested_shape}) "
        "for this account. Choose another GPU or retry later."
    )


def _proxy_path(rel_path: str) -> str:
    """Prefix a cwd-relative path with `REMOTE_BASE` ('content/') for the proxy."""
    return f"{REMOTE_BASE}{rel_path.lstrip('/')}"


def _parse_launched_cwd(stdout: str) -> str | None:
    for line in reversed(stdout.splitlines()):
        stripped = line.strip()
        if not stripped.startswith(LAUNCHED_MARKER):
            continue
        raw_json = stripped[len(LAUNCHED_MARKER) :]
        try:
            parsed = json.loads(raw_json)
        except ValueError:
            return None
        if not isinstance(parsed, dict):
            return None
        cwd = cast(dict[str, object], parsed).get("cwd")
        return cwd if isinstance(cwd, str) else None
    return None


def _parse_poll_status(stdout: str) -> _PollStatus | None:
    for line in reversed(stdout.splitlines()):
        stripped = line.strip()
        if not stripped.startswith(POLL_MARKER):
            continue
        raw_json = stripped[len(POLL_MARKER) :]
        try:
            parsed = json.loads(raw_json)
        except ValueError:
            return None
        if not isinstance(parsed, dict):
            return None
        data = cast(dict[str, object], parsed)
        offset = data.get("offset")
        alive = data.get("alive")
        has_result = data.get("has_result")
        has_error = data.get("has_error")
        log = data.get("log")
        if (
            type(offset) is not int
            or offset < 0
            or not isinstance(alive, bool)
            or not isinstance(has_result, bool)
            or not isinstance(has_error, bool)
            or not isinstance(log, str)
        ):
            return None
        return _PollStatus(
            offset=offset,
            alive=alive,
            has_result=has_result,
            has_error=has_error,
            log=log,
        )
    return None


def _parse_result_json(
    raw_json: str,
    *,
    expected_remote_path: str,
    expected_filename: str,
    max_bytes: int,
) -> _ParsedResult:
    try:
        parsed = json.loads(raw_json)
    except ValueError:
        raise ColabExecutionError(
            "Colab quantization returned malformed RESULT JSON."
        ) from None
    if not isinstance(parsed, dict):
        raise ColabExecutionError("Colab quantization returned malformed RESULT JSON.")
    data = cast(dict[str, object], parsed)

    remote_file = data.get("file")
    size = data.get("size")
    sha256_raw = data.get("sha256")

    # Never accept an arbitrary path from the runtime: it must match what we asked for.
    if not isinstance(remote_file, str) or remote_file != expected_remote_path:
        raise ColabExecutionError(
            "Colab quantization returned an unexpected output file path."
        )

    if type(size) is not int or size <= 0:
        raise ColabExecutionError("Colab quantization returned an invalid file size.")
    if size > max_bytes:
        raise ColabIntegrityError(
            "Quantized GGUF exceeds the configured maximum file size."
        )

    if not isinstance(sha256_raw, str):
        raise ColabExecutionError("Colab quantization returned an invalid SHA-256.")
    sha256 = sha256_raw.lower()
    if _SHA256_RE.fullmatch(sha256) is None:
        raise ColabExecutionError("Colab quantization returned an invalid SHA-256.")

    return _ParsedResult(
        remote_path=expected_remote_path,
        filename=expected_filename,
        size=size,
        sha256=sha256,
    )


def _hash_file_bounded(path: Path, max_bytes: int) -> tuple[int, str]:
    hasher = hashlib.sha256()
    total = 0
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(_HASH_CHUNK_BYTES)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise ColabIntegrityError(
                    "Downloaded GGUF exceeds the configured maximum file size."
                )
            hasher.update(chunk)
    return total, hasher.hexdigest()


def _collect_host_paths(dest_dir: Path) -> tuple[str, ...]:
    candidates = [str(dest_dir)]
    try:
        resolved = str(dest_dir.resolve())
        if resolved not in candidates:
            candidates.append(resolved)
    except OSError:
        pass
    return tuple(sorted(candidates, key=len, reverse=True))


def _redact_secrets(text: str, extra_secrets: Iterable[str]) -> str:
    cleaned = text
    for secret in extra_secrets:
        if secret:
            cleaned = cleaned.replace(secret, "[REDACTED]")
    for pattern in _SECRET_PATTERNS:
        if pattern.groups:
            cleaned = pattern.sub(r"\1[REDACTED]", cleaned)
        else:
            cleaned = pattern.sub("[REDACTED]", cleaned)
    return cleaned


def _sanitize_user_message(
    raw: str,
    *,
    fallback: str,
    extra_secrets: Iterable[str],
    host_paths: tuple[str, ...],
    script_body: str,
) -> str:
    if not raw or not raw.strip():
        return fallback
    if script_body and (
        script_body in raw or any(marker in raw for marker in _SCRIPT_LEAK_MARKERS)
    ):
        return fallback

    cleaned = _redact_secrets(raw, extra_secrets)
    for host_path in host_paths:
        if host_path:
            cleaned = cleaned.replace(host_path, "[path]")
    for pattern in _HOST_PATH_PATTERNS:
        cleaned = pattern.sub("[path]", cleaned)
    cleaned = re.sub(r"[\r\n\t]+", " ", cleaned).strip()
    if not cleaned:
        return fallback
    return cleaned[:_MAX_USER_MESSAGE_LEN]


def _map_colab_error(
    err: ColabError,
    *,
    secrets: set[str],
    host_paths: tuple[str, ...],
    script_body: str,
) -> ColabError:
    if isinstance(err, ColabQuotaError):
        reason = _sanitize_user_message(
            err.message,
            fallback="Google Colab quota or capacity limit reached.",
            extra_secrets=secrets,
            host_paths=host_paths,
            script_body=script_body,
        )
        return ColabUnavailableError(reason)
    if isinstance(err, ColabAuthError):
        reason = _sanitize_user_message(
            err.message,
            fallback="Google Colab rejected the credentials.",
            extra_secrets=secrets,
            host_paths=host_paths,
            script_body=script_body,
        )
        return ColabAuthError(reason)
    if isinstance(err, ColabNotFoundError):
        reason = _sanitize_user_message(
            err.message,
            fallback="The requested Colab runtime or file was not found.",
            extra_secrets=secrets,
            host_paths=host_paths,
            script_body=script_body,
        )
        return ColabNotFoundError(reason)
    if isinstance(err, ColabUnavailableError):
        reason = _sanitize_user_message(
            err.message,
            fallback="Google Colab is unavailable right now.",
            extra_secrets=secrets,
            host_paths=host_paths,
            script_body=script_body,
        )
        return ColabUnavailableError(reason)
    reason = _sanitize_user_message(
        err.message,
        fallback="Google Colab request failed.",
        extra_secrets=secrets,
        host_paths=host_paths,
        script_body=script_body,
    )
    return ColabError(err.code, reason)

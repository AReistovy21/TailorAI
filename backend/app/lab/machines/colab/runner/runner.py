"""Colab quantization job runner (P11.8k part 3).

Runs one public Hugging Face -> GGUF quantization on a temporary Colab runtime,
re-attaching across 600 s execute_code cutoffs, streaming logs, verifying the
downloaded artifact's SHA-256 locally, and always deleting the runtime.
"""

import hashlib
import hmac
import json
import logging
import re
import time
import urllib.parse
import uuid
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import cast

from app.lab.machines.colab.errors import (
    ColabAuthError,
    ColabError,
    ColabNotFoundError,
    ColabQuotaError,
    ColabUnavailableError,
)
from app.lab.machines.colab.protocol import ColabApi, ColabRuntime, ExecutionResult
from app.lab.machines.colab.runner.script import RESULT_PREFIX, build_quantize_script
from app.lab.machines.colab.runner.spec import QuantizeSpec, RunResult

DEFAULT_TIMEOUT_S: float = 3 * 60 * 60  # 3 hours overall run limit
_HASH_CHUNK_BYTES: int = 1024 * 1024
_MAX_USER_MESSAGE_LEN: int = 300
_SHA256_RE: re.Pattern[str] = re.compile(r"\A[0-9a-f]{64}\Z")
_FILENAME_RE: re.Pattern[str] = re.compile(r"\A[A-Za-z0-9][A-Za-z0-9._-]{0,254}\Z")
_DEVICE_NAMES: frozenset[str] = frozenset(
    {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"}
    | {f"{port}{n}" for port in ("COM", "LPT") for n in "123456789"}
)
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
class _ParsedResult:
    remote_path: str
    filename: str
    size: int
    sha256: str


class ColabQuantizeRunner:
    """Execute one public-model quantization job on Google Colab and verify output."""

    def __init__(
        self,
        api: ColabApi,
        log: Callable[[str], None],
        is_cancelled: Callable[[], bool],
        dest_dir: Path,
        *,
        timeout_s: float = DEFAULT_TIMEOUT_S,
        clock: Callable[[], float] | None = None,
    ) -> None:
        if timeout_s <= 0:
            raise ValueError("timeout_s must be positive")
        self._api = api
        self._log = log
        self._is_cancelled = is_cancelled
        self._dest_dir = dest_dir
        self._timeout_s = timeout_s
        self._clock: Callable[[], float] = (
            clock if clock is not None else time.monotonic
        )

    def run(self, spec: QuantizeSpec) -> RunResult:
        """Provision a Colab runtime, run quantization, download and verify GGUF."""
        self._check_cancelled()
        deadline = self._clock() + self._timeout_s
        script = build_quantize_script(spec)
        host_paths = _collect_host_paths(self._dest_dir)
        secrets: set[str] = set()

        runtime = self._create_runtime(spec, secrets, host_paths, script)
        if runtime.connection_info is not None and runtime.connection_info.token:
            secrets.add(runtime.connection_info.token)

        self._emit_log(
            f"Colab runtime ready (accelerator: {runtime.accelerator}, "
            f"shape: {runtime.shape})",
            secrets,
        )

        try:
            stdout_lines = self._execute_until_finished(
                runtime,
                script,
                deadline=deadline,
                secrets=secrets,
                host_paths=host_paths,
            )
            self._check_cancelled()
            self._check_deadline(deadline)

            parsed = _parse_result_line(stdout_lines, max_bytes=spec.max_bytes)
            return self._download_and_verify(
                runtime,
                parsed,
                max_bytes=spec.max_bytes,
                deadline=deadline,
                secrets=secrets,
                host_paths=host_paths,
                script=script,
            )
        finally:
            self._cleanup_runtime(runtime.runtime_id, secrets)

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
        except ColabError as err:
            raise _map_colab_error(
                err, secrets=secrets, host_paths=host_paths, script_body=script
            ) from None
        except Exception:  # noqa: BLE001  # never leak raw transport/host exceptions
            raise ColabUnavailableError(
                "Could not provision a Google Colab runtime right now."
            ) from None

    def _execute_until_finished(
        self,
        runtime: ColabRuntime,
        script: str,
        *,
        deadline: float,
        secrets: set[str],
        host_paths: tuple[str, ...],
    ) -> list[str]:
        session = f"quant-{uuid.uuid4().hex[:16]}"
        execution_id = str(uuid.uuid4())
        stdout_lines: list[str] = []

        while True:
            self._check_cancelled()
            self._check_deadline(deadline)

            try:
                res: ExecutionResult = self._api.execute_code(
                    runtime.runtime_id,
                    session,
                    script,
                    execution_id,
                )
            except ColabError as err:
                raise _map_colab_error(
                    err, secrets=secrets, host_paths=host_paths, script_body=script
                ) from None
            except Exception:  # noqa: BLE001
                raise ColabUnavailableError(
                    "Lost connection while executing on Google Colab."
                ) from None

            if res.stdout:
                for line in res.stdout.splitlines():
                    stdout_lines.append(line)
                    self._emit_log(line, secrets)
            if res.stderr:
                for line in res.stderr.splitlines():
                    self._emit_log(line, secrets)

            if res.execution_error is not None:
                raw_detail = (
                    f"{res.execution_error.name}: {res.execution_error.value}".strip(
                        ": "
                    )
                )
                safe_detail = _sanitize_user_message(
                    raw_detail,
                    fallback="Remote quantization script raised an error.",
                    extra_secrets=secrets,
                    host_paths=host_paths,
                    script_body=script,
                )
                raise ColabExecutionError(f"Colab execution failed: {safe_detail}")

            if res.finished:
                return stdout_lines

            self._emit_log(
                "Colab execute_code hit deadline cutoff; re-attaching...",
                secrets,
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
        except OSError:
            raise ColabError(
                "colab_io_error",
                "Could not prepare the local destination folder.",
            ) from None

        candidate = dest_root / parsed.filename
        if candidate.is_symlink() or candidate.is_junction():
            raise ColabIntegrityError("Refused to overwrite a symbolic link.")
        if candidate.is_dir():
            raise ColabIntegrityError("Destination path is a directory.")
        dest_path = candidate.resolve()
        if dest_path.parent != dest_root or not dest_path.is_relative_to(dest_root):
            raise ColabIntegrityError("Output path leaves the destination folder.")

        tmp_path = dest_root / f".{parsed.filename}.{uuid.uuid4().hex[:12]}.part"

        self._check_cancelled()
        self._check_deadline(deadline)
        self._emit_log(f"Downloading {parsed.filename} from Colab...", secrets)

        try:
            try:
                downloaded_size, _reported_sha = self._api.download_to(
                    runtime.runtime_id,
                    parsed.remote_path,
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
            except Exception:  # noqa: BLE001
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
            raise

    def _cleanup_runtime(self, runtime_id: str, secrets: set[str]) -> None:
        try:
            self._api.delete_runtime(runtime_id)
        except Exception:  # noqa: BLE001  # cleanup failure must not hide real error
            logger.warning("Failed to delete Colab runtime %s", runtime_id)
            self._emit_log(
                "Warning: failed to delete Colab runtime during cleanup.",
                secrets,
            )

    def _check_cancelled(self) -> None:
        if self._is_cancelled():
            raise ColabCancelledError()

    def _check_deadline(self, deadline: float) -> None:
        if self._clock() >= deadline:
            raise ColabTimeoutError()

    def _emit_log(self, line: str, secrets: Iterable[str]) -> None:
        self._log(_redact_secrets(line, secrets))


def _parse_result_line(stdout_lines: list[str], *, max_bytes: int) -> _ParsedResult:
    non_empty = [line.strip() for line in stdout_lines if line.strip()]
    if not non_empty or not non_empty[-1].startswith(RESULT_PREFIX):
        raise ColabExecutionError(
            "Colab quantization finished without a valid RESULT output."
        )
    raw_json = non_empty[-1][len(RESULT_PREFIX) :]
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

    if not isinstance(remote_file, str) or not _is_safe_remote_path(remote_file):
        raise ColabExecutionError("Colab quantization returned an unsafe output path.")
    filename = PurePosixPath(remote_file).name
    if not _is_safe_filename(filename):
        raise ColabExecutionError("Colab quantization returned an unsafe file name.")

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
        remote_path=remote_file,
        filename=filename,
        size=size,
        sha256=sha256,
    )


def _is_safe_remote_path(path: str) -> bool:
    if not path:
        return False
    decoded_once = urllib.parse.unquote(path)
    decoded_twice = urllib.parse.unquote(decoded_once)
    for candidate in (path, decoded_once, decoded_twice):
        if candidate.startswith("/") or candidate.endswith("/"):
            return False
        if "\\" in candidate or any(ord(ch) < 0x20 for ch in candidate):
            return False
        for segment in candidate.split("/"):
            if segment in ("", ".", ".."):
                return False
    return True


def _is_safe_filename(name: str) -> bool:
    if _FILENAME_RE.fullmatch(name) is None:
        return False
    return name.partition(".")[0].upper() not in _DEVICE_NAMES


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

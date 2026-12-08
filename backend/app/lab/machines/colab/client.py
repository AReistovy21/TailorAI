"""Synchronous stdlib HTTP client for the official Google Colab API (P11.8k)."""

import base64
import hashlib
import http.client
import ipaddress
import itertools
import json
import logging
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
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
    ColabRuntime,
    ExecutionError,
    ExecutionResult,
    RuntimeConnectionInfo,
    RuntimeShape,
    RuntimeSpec,
    RuntimeVariant,
)

DEFAULT_BASE_URL: str = "https://colaboratory.googleapis.com"
DEFAULT_TIMEOUT_S: float = 60.0
# > 600 s server cutoff so the server's DEADLINE_EXCEEDED arrives first.
EXECUTE_TIMEOUT_S: float = 630.0
CREATE_RUNTIME_TIMEOUT_S: float = 300.0
DOWNLOAD_DEADLINE_S: float = 300.0
# Official proxy limit is < 50 MB per request; 36 MiB raw is ~48 MiB base64.
DEFAULT_UPLOAD_CHUNK_BYTES: int = 32 * 1024 * 1024
MAX_UPLOAD_CHUNK_BYTES: int = 36 * 1024 * 1024
MAX_JSON_BYTES: int = 8 * 1024 * 1024
MAX_DOWNLOAD_BYTES: int = 64 * 1024 * 1024
DOWNLOAD_CHUNK_BYTES: int = 64 * 1024
PROXY_REFRESH_MARGIN_S: float = 60.0
DEFAULT_RETRY_SLEEP_S: float = 1.0
DEFAULT_CONNECTION_RESET_RETRIES: int = 2
PROXY_PUT_ATTEMPTS: int = 5

_LOOPBACK_HOSTS: frozenset[str] = frozenset({"127.0.0.1", "localhost"})
_ID_RE: re.Pattern[str] = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
_DNS_LABEL_RE: re.Pattern[str] = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
_LEADING_STATUS_RE: re.Pattern[str] = re.compile(r"^\s*([A-Z][A-Z0-9_]*)\s*:")
_VALID_VARIANTS: frozenset[str] = frozenset(
    {"VARIANT_CPU", "VARIANT_GPU", "VARIANT_TPU"}
)
_VALID_SHAPES: frozenset[str] = frozenset({"SHAPE_STANDARD", "SHAPE_HIGHMEM"})
_GRPC_CODE_TO_STATUS: dict[int, str] = {
    4: "DEADLINE_EXCEEDED",
    5: "NOT_FOUND",
    7: "PERMISSION_DENIED",
    8: "RESOURCE_EXHAUSTED",
    9: "FAILED_PRECONDITION",
    14: "UNAVAILABLE",
    16: "UNAUTHENTICATED",
}

type JsonDict = dict[str, object]

logger = logging.getLogger(__name__)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Refuse redirects so Bearer and proxy tokens never leave their origin."""

    def redirect_request(self, *args: object, **kwargs: object) -> None:
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


class _DeadlineExceeded(Exception):
    """Internal signal that Colab cut off a long-running call at its deadline."""


class _StreamInterrupted(Exception):
    """Internal signal that an execute_code SSE stream ended or reset early."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class HttpColabApi:
    """Synchronous stdlib client for Colab `/mcp` and the runtime file proxy.

    Tokens come from `access_token_provider` on every control call so OAuth
    refresh lives outside this client. Tokens and Python code are never logged.
    """

    def __init__(
        self,
        access_token_provider: Callable[[], str],
        base_url: str = DEFAULT_BASE_URL,
        *,
        allow_loopback_http: bool = False,
        allowed_proxy_host_suffixes: tuple[str, ...] | None = None,
        request_timeout_s: float = DEFAULT_TIMEOUT_S,
        execute_timeout_s: float = EXECUTE_TIMEOUT_S,
        create_runtime_timeout_s: float = CREATE_RUNTIME_TIMEOUT_S,
        download_deadline_s: float = DOWNLOAD_DEADLINE_S,
        upload_chunk_bytes: int = DEFAULT_UPLOAD_CHUNK_BYTES,
        proxy_refresh_margin_s: float = PROXY_REFRESH_MARGIN_S,
        now: Callable[[], datetime] | None = None,
        sleep: Callable[[float], None] | None = None,
        retry_sleep_s: float = DEFAULT_RETRY_SLEEP_S,
    ) -> None:
        if not (1 <= upload_chunk_bytes <= MAX_UPLOAD_CHUNK_BYTES):
            raise ValueError(
                f"upload_chunk_bytes must be between 1 and {MAX_UPLOAD_CHUNK_BYTES}"
            )
        if (
            request_timeout_s <= 0
            or execute_timeout_s <= 0
            or create_runtime_timeout_s <= 0
            or download_deadline_s <= 0
        ):
            raise ValueError("timeouts must be positive")
        if proxy_refresh_margin_s < 0:
            raise ValueError("proxy_refresh_margin_s must be non-negative")
        if retry_sleep_s < 0:
            raise ValueError("retry_sleep_s must be non-negative")
        if allowed_proxy_host_suffixes is not None:
            normalized_suffixes = tuple(
                s.lower().strip().lstrip(".") for s in allowed_proxy_host_suffixes
            )
            if not normalized_suffixes or any(not s for s in normalized_suffixes):
                raise ValueError("allowed_proxy_host_suffixes must contain DNS names")
            self._allowed_proxy_host_suffixes: tuple[str, ...] | None = (
                normalized_suffixes
            )
        else:
            self._allowed_proxy_host_suffixes = None

        self._access_token_provider = access_token_provider
        self._allow_loopback_http = allow_loopback_http
        self._base_url = _validate_base_url(
            base_url, allow_loopback_http=allow_loopback_http
        )
        self._request_timeout_s = request_timeout_s
        self._execute_timeout_s = execute_timeout_s
        self._create_runtime_timeout_s = create_runtime_timeout_s
        self._download_deadline_s = download_deadline_s
        self._upload_chunk_bytes = upload_chunk_bytes
        self._proxy_refresh_margin_s = proxy_refresh_margin_s
        self._now: Callable[[], datetime] = (
            now if now is not None else lambda: datetime.now(UTC)
        )
        self._sleep: Callable[[float], None] = (
            sleep if sleep is not None else time.sleep
        )
        self._retry_sleep_s = retry_sleep_s
        self._id_counter = itertools.count(1)
        self._lock = threading.Lock()
        self._connection_cache: dict[str, RuntimeConnectionInfo] = {}

    def list_runtime_specs(self) -> list[RuntimeSpec]:
        """List available Colab runtime specs and user eligibility."""
        payload = self._call_mcp_tool(
            "list_runtime_specs",
            {},
            timeout_s=self._request_timeout_s,
            retry_connection_reset=True,
        )
        raw_specs = payload.get("runtimeSpecs", [])
        if not isinstance(raw_specs, list):
            raise ColabUnavailableError()
        return [_parse_runtime_spec(item) for item in raw_specs]

    def list_runtimes(self) -> list[ColabRuntime]:
        """List active Colab runtimes (ids and specs; never includes proxy tokens)."""
        payload = self._call_mcp_tool(
            "list_runtimes",
            {},
            timeout_s=self._request_timeout_s,
            retry_connection_reset=True,
        )
        raw_runtimes = payload.get("runtimes", [])
        if not isinstance(raw_runtimes, list):
            raise ColabUnavailableError()
        runtimes: list[ColabRuntime] = []
        for item in raw_runtimes:
            if not isinstance(item, dict):
                raise ColabUnavailableError()
            runtimes.append(
                _parse_runtime(cast(JsonDict, item), include_connection_info=False)
            )
        return runtimes

    def create_runtime(
        self,
        accelerator: str | None = None,
        high_ram: bool = False,
        variant: RuntimeVariant | None = None,
    ) -> ColabRuntime:
        """Provision a Colab runtime matching the requested hardware spec."""
        normalized_accel = (
            "NONE" if accelerator is None or accelerator == "" else accelerator
        )
        resolved_variant: RuntimeVariant = (
            variant
            if variant is not None
            else ("VARIANT_CPU" if normalized_accel == "NONE" else "VARIANT_GPU")
        )
        if resolved_variant not in _VALID_VARIANTS:
            raise ValueError("Invalid runtime variant")
        shape: RuntimeShape = "SHAPE_HIGHMEM" if high_ram else "SHAPE_STANDARD"
        request_id = str(uuid.uuid4())
        arguments: JsonDict = {
            "runtime": {
                "runtimeSpec": {
                    "variant": resolved_variant,
                    "accelerator": normalized_accel,
                    "shape": shape,
                }
            },
            "requestId": request_id,
        }
        payload = self._call_mcp_tool(
            "create_runtime",
            arguments,
            timeout_s=self._create_runtime_timeout_s,
            retry_connection_reset=True,
        )
        runtime = _parse_runtime(payload)
        if runtime.connection_info is not None:
            with self._lock:
                self._connection_cache[runtime.runtime_id] = runtime.connection_info
        return runtime

    def get_runtime(self, runtime_id: str) -> ColabRuntime:
        """Fetch a runtime and cache its refreshed proxy connection info."""
        clean_id = _validate_id(runtime_id, "runtime_id")
        payload = self._call_mcp_tool(
            "get_runtime",
            {"name": f"runtimes/{clean_id}"},
            timeout_s=self._request_timeout_s,
            retry_connection_reset=True,
        )
        runtime = _parse_runtime(payload)
        if runtime.runtime_id != clean_id:
            raise ColabUnavailableError()
        if runtime.connection_info is not None:
            with self._lock:
                self._connection_cache[runtime.runtime_id] = runtime.connection_info
        return runtime

    def delete_runtime(self, runtime_id: str) -> None:
        """Permanently delete a Colab runtime and drop its cached proxy token."""
        clean_id = _validate_id(runtime_id, "runtime_id")
        try:
            self._call_mcp_tool(
                "delete_runtime",
                {"name": f"runtimes/{clean_id}"},
                timeout_s=self._request_timeout_s,
                retry_connection_reset=True,
                ignore_not_found_on_retry=True,
            )
        finally:
            with self._lock:
                self._connection_cache.pop(clean_id, None)

    def execute_code(
        self,
        runtime_id: str,
        session: str,
        code: str,
        execution_id: str,
        on_output: Callable[[str], None] | None = None,
    ) -> ExecutionResult:
        """Run Python in a session; returns `finished=False` on cutoff/stream drop."""
        clean_rt = _validate_id(runtime_id, "runtime_id")
        session_resource = _format_session_resource(clean_rt, session)
        if not execution_id or not execution_id.strip():
            raise ValueError("execution_id must be non-empty")

        arguments: JsonDict = {
            "session": session_resource,
            "code": code,
            "executionId": execution_id,
        }
        try:
            payload = self._call_mcp_tool(
                "execute_code",
                arguments,
                timeout_s=self._execute_timeout_s,
                treat_timeout_as_deadline=True,
                treat_stream_drop_as_unfinished=True,
                on_output=on_output,
            )
        except _DeadlineExceeded:
            logger.warning(
                "Colab execute_code hit deadline on runtime %s; caller may re-attach",
                clean_rt,
            )
            return ExecutionResult(
                stdout="",
                stderr="",
                result="",
                finished=False,
                session=session_resource,
                execution_id=execution_id,
            )
        except _StreamInterrupted as err:
            logger.warning(
                "Colab execute_code stream interrupted on runtime %s (%s); "
                "caller may re-attach",
                clean_rt,
                err.reason,
            )
            return ExecutionResult(
                stdout="",
                stderr="",
                result="",
                finished=False,
                session=session_resource,
                execution_id=execution_id,
            )
        return _parse_execution_result(payload, session_resource, execution_id)

    def upload(self, runtime_id: str, path: str, data: bytes) -> None:
        """Upload raw bytes to `path` via the runtime proxy, creating parent dirs."""
        clean_rt = _validate_id(runtime_id, "runtime_id")
        segments = _normalize_remote_path(path)

        # Official proxy requires each parent directory to exist before file PUT.
        for depth in range(1, len(segments)):
            dir_suffix = "/api/contents/" + _encode_segments(segments[:depth])
            self._proxy_put(
                clean_rt,
                dir_suffix,
                body=json.dumps({"type": "directory"}).encode("utf-8"),
                accepted_statuses=(200, 201, 409),
            )

        file_suffix = "/api/contents/" + _encode_segments(segments)
        if len(data) <= self._upload_chunk_bytes:
            body = _encode_upload_body(data, chunk=None)
            self._proxy_put(
                clean_rt,
                file_suffix,
                body=body,
                accepted_statuses=(200, 201),
            )
            return

        total_len = len(data)
        chunk_index = 0
        for offset in range(0, total_len, self._upload_chunk_bytes):
            chunk_index += 1
            end = min(offset + self._upload_chunk_bytes, total_len)
            chunk_num = -1 if end >= total_len else chunk_index
            body = _encode_upload_body(data[offset:end], chunk=chunk_num)
            self._proxy_put(
                clean_rt,
                file_suffix,
                body=body,
                accepted_statuses=(200, 201),
            )

    def download(self, runtime_id: str, path: str) -> bytes:
        """Download raw bytes from `path` via the runtime proxy (capped at 64 MiB)."""
        clean_rt = _validate_id(runtime_id, "runtime_id")
        segments = _normalize_remote_path(path)
        file_suffix = "/files/" + _encode_segments(segments)
        buf = bytearray()
        self._proxy_download_stream(
            clean_rt,
            file_suffix,
            max_bytes=MAX_DOWNLOAD_BYTES,
            on_chunk=buf.extend,
        )
        return bytes(buf)

    def download_to(
        self,
        runtime_id: str,
        path: str,
        dest: Path,
        max_bytes: int,
    ) -> tuple[int, str]:
        """Stream raw bytes from `path` to `dest`, returning `(size, sha256_hex)`."""
        clean_rt = _validate_id(runtime_id, "runtime_id")
        segments = _normalize_remote_path(path)
        if max_bytes < 0:
            raise ValueError("max_bytes must be non-negative")
        file_suffix = "/files/" + _encode_segments(segments)

        hasher = hashlib.sha256()
        total = 0
        opened_path: Path | None = None

        def _consume(resp: http.client.HTTPResponse, deadline: float) -> None:
            nonlocal total, opened_path
            expected_len = _check_content_length(resp.headers, max_bytes)
            opened_path = dest
            try:
                with dest.open("wb") as fh:

                    def _write_chunk(chunk: bytes) -> None:
                        nonlocal total
                        fh.write(chunk)
                        hasher.update(chunk)
                        total += len(chunk)

                    _stream_response_body(
                        resp,
                        max_bytes=max_bytes,
                        expected_len=expected_len,
                        deadline=deadline,
                        request_timeout_s=self._request_timeout_s,
                        on_chunk=_write_chunk,
                    )
            except BaseException:
                dest.unlink(missing_ok=True)
                raise

        try:
            self._proxy_open_get(clean_rt, file_suffix, _consume)
        except BaseException:
            if opened_path is not None:
                opened_path.unlink(missing_ok=True)
            raise
        return total, hasher.hexdigest()

    def _call_mcp_tool(
        self,
        tool_name: str,
        arguments: JsonDict,
        *,
        timeout_s: float,
        treat_timeout_as_deadline: bool = False,
        treat_stream_drop_as_unfinished: bool = False,
        retry_connection_reset: bool = False,
        ignore_not_found_on_retry: bool = False,
        on_output: Callable[[str], None] | None = None,
    ) -> JsonDict:
        max_attempts = (
            1 + DEFAULT_CONNECTION_RESET_RETRIES if retry_connection_reset else 1
        )
        succeeded_attempt = 0
        for attempt in range(max_attempts):
            token = self._access_token_provider()
            if not token or not token.strip():
                raise ColabAuthError()

            req_id = next(self._id_counter)
            envelope: JsonDict = {
                "jsonrpc": "2.0",
                "id": req_id,
                "method": "tools/call",
                "params": {
                    "name": tool_name,
                    "arguments": arguments,
                },
            }
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "Accept": "application/json, text/event-stream",
            }
            url = f"{self._base_url}/mcp"
            raw_body = json.dumps(envelope).encode("utf-8")
            request = urllib.request.Request(  # noqa: S310  # validated HTTPS/loopback URL
                url, data=raw_body, headers=headers, method="POST"
            )
            logger.debug("Calling Colab MCP tool %s (id=%d)", tool_name, req_id)
            try:
                with _OPENER.open(request, timeout=timeout_s) as response:
                    content_type = str(response.headers.get("Content-Type", ""))
                    media = content_type.split(";", 1)[0].strip().lower()
                    _check_content_length(response.headers, MAX_JSON_BYTES)
                    if media == "text/event-stream":
                        message = _read_sse_jsonrpc(
                            response,
                            req_id,
                            max_bytes=MAX_JSON_BYTES,
                            on_output=on_output,
                            treat_eof_as_interrupted=treat_stream_drop_as_unfinished,
                        )
                    else:
                        raw_response = _read_bounded_bytes(response, MAX_JSON_BYTES)
                        message = _parse_jsonrpc_body(raw_response, req_id)
                succeeded_attempt = attempt
                break
            except _StreamInterrupted:
                raise
            except urllib.error.HTTPError as err:
                status = err.code
                err.close()
                if status == 404 and attempt > 0 and ignore_not_found_on_retry:
                    logger.warning(
                        "Colab MCP tool %s returned HTTP 404 on retry %d; "
                        "treating as already completed",
                        tool_name,
                        attempt,
                    )
                    return {}
                logger.warning(
                    "Colab MCP tool %s failed with HTTP %d", tool_name, status
                )
                if treat_timeout_as_deadline and status == 504:
                    raise _DeadlineExceeded() from None
                raise _map_http_error(status) from None
            except TimeoutError as err:
                if treat_timeout_as_deadline:
                    raise _DeadlineExceeded() from None
                logger.warning(
                    "Colab MCP tool %s timed out (%s)", tool_name, type(err).__name__
                )
                raise ColabUnavailableError() from None
            except (
                ConnectionResetError,
                ConnectionAbortedError,
                http.client.IncompleteRead,
                http.client.RemoteDisconnected,
                urllib.error.URLError,
                http.client.HTTPException,
                OSError,
                ValueError,
            ) as err:
                cause = _safe_exc_label(err)
                if treat_stream_drop_as_unfinished and _is_connection_reset(err):
                    raise _StreamInterrupted(cause) from None
                if (
                    retry_connection_reset
                    and _is_connection_reset(err)
                    and attempt + 1 < max_attempts
                ):
                    logger.warning(
                        "Colab MCP tool %s hit %s (attempt %d/%d); retrying",
                        tool_name,
                        cause,
                        attempt + 1,
                        max_attempts,
                    )
                    if self._retry_sleep_s > 0:
                        self._sleep(self._retry_sleep_s)
                    continue
                logger.warning("Colab MCP tool %s failed (%s)", tool_name, cause)
                raise ColabUnavailableError() from None

        if "error" in message and message["error"] is not None:
            try:
                _raise_for_jsonrpc_error(
                    message["error"],
                    treat_deadline_separately=treat_timeout_as_deadline,
                )
            except ColabNotFoundError:
                if succeeded_attempt > 0 and ignore_not_found_on_retry:
                    return {}
                raise

        result = message.get("result")
        if not isinstance(result, dict):
            raise ColabUnavailableError()

        result_dict = cast(JsonDict, result)
        if result_dict.get("isError") is True:
            try:
                _raise_for_tool_error(
                    result_dict,
                    treat_deadline_separately=treat_timeout_as_deadline,
                )
            except ColabNotFoundError:
                if succeeded_attempt > 0 and ignore_not_found_on_retry:
                    return {}
                raise

        structured = result_dict.get("structuredContent")
        if isinstance(structured, dict):
            return cast(JsonDict, structured)

        text_fallback = _extract_mcp_text(result_dict)
        if not text_fallback:
            return {}
        try:
            parsed = json.loads(text_fallback)
        except ValueError:
            raise ColabUnavailableError() from None
        if not isinstance(parsed, dict):
            raise ColabUnavailableError()
        return cast(JsonDict, parsed)

    def _get_connection_info(
        self, runtime_id: str, *, force_refresh: bool
    ) -> RuntimeConnectionInfo:
        if not force_refresh:
            with self._lock:
                cached = self._connection_cache.get(runtime_id)
            if cached is not None:
                refresh_at = cached.expire_time - timedelta(
                    seconds=self._proxy_refresh_margin_s
                )
                if self._now() < refresh_at:
                    return cached

        logger.debug("Refreshing Colab proxy token for runtime %s", runtime_id)
        runtime = self.get_runtime(runtime_id)
        if runtime.connection_info is None:
            raise ColabUnavailableError()
        return runtime.connection_info

    def _validated_proxy_base(self, conn: RuntimeConnectionInfo) -> str:
        try:
            return _validate_proxy_url(
                conn.url,
                allow_loopback_http=self._allow_loopback_http,
                allowed_proxy_host_suffixes=self._allowed_proxy_host_suffixes,
            )
        except ValueError:
            raise ColabUnavailableError() from None

    def _proxy_put(
        self,
        runtime_id: str,
        suffix: str,
        *,
        body: bytes,
        accepted_statuses: tuple[int, ...],
    ) -> None:
        refresh = False
        for attempt in range(PROXY_PUT_ATTEMPTS):
            conn = self._get_connection_info(runtime_id, force_refresh=refresh)
            proxy_base = self._validated_proxy_base(conn)
            headers = {
                "X-Colab-Runtime-Proxy-Token": conn.token,
                "Content-Type": "application/json",
            }
            request = urllib.request.Request(  # noqa: S310  # validated proxy URL
                proxy_base + suffix, data=body, headers=headers, method="PUT"
            )
            try:
                with _OPENER.open(request, timeout=self._request_timeout_s) as resp:
                    status = int(resp.status)
                    _check_content_length(resp.headers, MAX_JSON_BYTES)
                    _read_bounded_bytes(resp, MAX_JSON_BYTES)
            except urllib.error.HTTPError as err:
                status = err.code
                err.close()
                if status in accepted_statuses:
                    return
                if attempt == 0 and status in (401, 403, 404):
                    logger.debug(
                        "Proxy returned HTTP %d for runtime %s; refreshing token once",
                        status,
                        runtime_id,
                    )
                    refresh = True
                    continue
                raise _map_http_error(status) from None
            except (
                urllib.error.URLError,
                http.client.HTTPException,
                TimeoutError,
                OSError,
                ValueError,
            ) as err:
                logger.warning(
                    "Colab proxy PUT failed for runtime %s (%s)",
                    runtime_id,
                    _safe_exc_label(err),
                )
                # A fresh runtime's proxy resets the first connections: wait and retry.
                if attempt < PROXY_PUT_ATTEMPTS - 1:
                    self._sleep(self._retry_sleep_s * (attempt + 1))
                    continue
                raise ColabUnavailableError() from None

            if status in accepted_statuses:
                return
            raise _map_http_error(status)

        raise ColabUnavailableError()

    def _proxy_download_stream(
        self,
        runtime_id: str,
        suffix: str,
        *,
        max_bytes: int,
        on_chunk: Callable[[bytes], None],
    ) -> None:
        def _consume(resp: http.client.HTTPResponse, deadline: float) -> None:
            expected_len = _check_content_length(resp.headers, max_bytes)
            _stream_response_body(
                resp,
                max_bytes=max_bytes,
                expected_len=expected_len,
                deadline=deadline,
                request_timeout_s=self._request_timeout_s,
                on_chunk=on_chunk,
            )

        self._proxy_open_get(runtime_id, suffix, _consume)

    def _proxy_open_get(
        self,
        runtime_id: str,
        suffix: str,
        consumer: Callable[[http.client.HTTPResponse, float], None],
    ) -> None:
        deadline = time.monotonic() + self._download_deadline_s
        for attempt in range(2):
            conn = self._get_connection_info(runtime_id, force_refresh=(attempt == 1))
            proxy_base = self._validated_proxy_base(conn)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise ColabUnavailableError()
            headers = {"X-Colab-Runtime-Proxy-Token": conn.token}
            request = urllib.request.Request(  # noqa: S310  # validated proxy URL
                proxy_base + suffix, headers=headers, method="GET"
            )
            try:
                with _OPENER.open(
                    request, timeout=min(self._request_timeout_s, remaining)
                ) as resp:
                    status = int(resp.status)
                    if status != 200:
                        raise _map_http_error(status)
                    consumer(resp, deadline)
                    return
            except urllib.error.HTTPError as err:
                status = err.code
                err.close()
                if attempt == 0 and status in (401, 403, 404):
                    logger.debug(
                        "Proxy returned HTTP %d for runtime %s; refreshing token once",
                        status,
                        runtime_id,
                    )
                    continue
                raise _map_http_error(status) from None
            except ColabError:
                raise
            except (
                urllib.error.URLError,
                http.client.HTTPException,
                TimeoutError,
                OSError,
                ValueError,
            ) as err:
                logger.warning(
                    "Colab proxy GET failed for runtime %s (%s)",
                    runtime_id,
                    _safe_exc_label(err),
                )
                raise ColabUnavailableError() from None

        raise ColabUnavailableError()


def _validate_base_url(url: str, *, allow_loopback_http: bool) -> str:
    parsed = urllib.parse.urlsplit(url)
    if parsed.username or parsed.password:
        raise ValueError("URL must not contain credentials")
    if parsed.query or parsed.fragment:
        raise ValueError("URL must not contain a query or fragment")
    if not parsed.hostname:
        raise ValueError("URL must include a hostname")
    host = parsed.hostname.lower().rstrip(".")
    if parsed.scheme == "https":
        if not _is_valid_dns_name(host):
            raise ValueError("Colab URL must use a valid DNS hostname")
        return url.rstrip("/")
    if parsed.scheme == "http" and allow_loopback_http and host in _LOOPBACK_HOSTS:
        return url.rstrip("/")
    raise ValueError("Colab URLs must use HTTPS")


def _validate_proxy_url(
    url: str,
    *,
    allow_loopback_http: bool,
    allowed_proxy_host_suffixes: tuple[str, ...] | None,
) -> str:
    parsed = urllib.parse.urlsplit(url)
    if parsed.username or parsed.password:
        raise ValueError("Proxy URL must not contain credentials")
    if parsed.query or parsed.fragment:
        raise ValueError("Proxy URL must not contain a query or fragment")
    if not parsed.hostname:
        raise ValueError("Proxy URL must include a hostname")
    host = parsed.hostname.lower().rstrip(".")

    if parsed.scheme == "http" and allow_loopback_http and host in _LOOPBACK_HOSTS:
        return url.rstrip("/")

    if parsed.scheme != "https":
        raise ValueError("Proxy URL must use HTTPS")
    if not _is_valid_dns_name(host):
        raise ValueError("Proxy URL must use a DNS hostname, not an IP or localhost")
    if allowed_proxy_host_suffixes is not None:
        if not any(
            host == suffix or host.endswith("." + suffix)
            for suffix in allowed_proxy_host_suffixes
        ):
            raise ValueError("Proxy hostname is not in the allowed suffix list")
    return url.rstrip("/")


def _is_valid_dns_name(host: str) -> bool:
    if not host or len(host) > 253:
        return False
    if host == "localhost" or host.endswith(".localhost"):
        return False
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        return False
    labels = host.split(".")
    if len(labels) < 2:
        return False
    return all(_DNS_LABEL_RE.fullmatch(label) is not None for label in labels)


def _validate_id(value: str, label: str) -> str:
    if not _ID_RE.fullmatch(value) or ".." in value:
        raise ValueError(f"Invalid {label}")
    return value


def _format_session_resource(runtime_id: str, session: str) -> str:
    prefix = f"runtimes/{runtime_id}/sessions/"
    if session.startswith(prefix):
        session_id = session.removeprefix(prefix)
    else:
        session_id = session
    clean_session = _validate_id(session_id, "session")
    return f"{prefix}{clean_session}"


def _normalize_remote_path(path: str) -> tuple[str, ...]:
    if not path:
        raise ValueError("Remote path must not be empty")
    decoded_once = urllib.parse.unquote(path)
    decoded_twice = urllib.parse.unquote(decoded_once)
    for candidate in (path, decoded_once, decoded_twice):
        if candidate.startswith("/") or candidate.endswith("/"):
            raise ValueError("Remote path must be a relative file path")
        if "\\" in candidate or any(ord(ch) < 0x20 for ch in candidate):
            raise ValueError("Remote path contains forbidden characters")
        for segment in candidate.split("/"):
            if segment in ("", ".", ".."):
                raise ValueError("Remote path contains invalid traversal segment")
    return tuple(path.split("/"))


def _encode_segments(segments: tuple[str, ...]) -> str:
    return "/".join(urllib.parse.quote(seg, safe="") for seg in segments)


def _encode_upload_body(data: bytes, *, chunk: int | None) -> bytes:
    payload: JsonDict = {
        "type": "file",
        "format": "base64",
        "content": base64.b64encode(data).decode("ascii"),
    }
    if chunk is not None:
        payload["chunk"] = chunk
    return json.dumps(payload).encode("utf-8")


def _check_content_length(
    headers: http.client.HTTPMessage, max_bytes: int
) -> int | None:
    raw_len = headers.get("Content-Length")
    if raw_len is None:
        return None
    try:
        length = int(raw_len.strip())
    except ValueError:
        raise ColabUnavailableError() from None
    if length < 0 or length > max_bytes:
        raise ColabUnavailableError()
    return length


def _read_bounded_bytes(resp: http.client.HTTPResponse, max_bytes: int) -> bytes:
    data: bytes = resp.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ColabUnavailableError()
    return data


def _set_response_timeout(resp: http.client.HTTPResponse, timeout_s: float) -> None:
    fp = getattr(resp, "fp", None)
    raw = getattr(fp, "raw", None)
    sock = getattr(raw, "_sock", None)
    settimeout = getattr(sock, "settimeout", None)
    if callable(settimeout):
        settimeout(max(0.01, timeout_s))


def _stream_response_body(
    resp: http.client.HTTPResponse,
    *,
    max_bytes: int,
    expected_len: int | None,
    deadline: float,
    request_timeout_s: float,
    on_chunk: Callable[[bytes], None],
) -> None:
    total = 0
    while True:
        remaining_time = deadline - time.monotonic()
        if remaining_time <= 0:
            raise ColabUnavailableError()
        _set_response_timeout(resp, min(request_timeout_s, remaining_time))
        read_size = min(DOWNLOAD_CHUNK_BYTES, max_bytes - total + 1)
        # Use read1 so a trickling server cannot keep HTTPResponse.read() looping
        # past the overall deadline while waiting to fill the full read_size.
        chunk: bytes = resp.read1(read_size)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise ColabUnavailableError()
        if time.monotonic() > deadline:
            raise ColabUnavailableError()
        on_chunk(chunk)
    if expected_len is not None and total != expected_len:
        raise ColabUnavailableError()


def _parse_jsonrpc_body(raw: bytes, expected_id: int) -> JsonDict:
    try:
        parsed = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise ColabUnavailableError() from None
    if not isinstance(parsed, dict):
        raise ColabUnavailableError()
    msg = cast(JsonDict, parsed)
    _check_jsonrpc_id(msg, expected_id)
    return msg


def _read_sse_jsonrpc(
    resp: http.client.HTTPResponse,
    expected_id: int,
    *,
    max_bytes: int,
    on_output: Callable[[str], None] | None = None,
    treat_eof_as_interrupted: bool = False,
) -> JsonDict:
    """Read SSE frames incrementally, forwarding progress messages to `on_output`."""
    total_bytes = 0
    data_lines: list[bytes] = []
    while True:
        remaining = max_bytes - total_bytes
        try:
            line: bytes = resp.readline(remaining + 1)
        except (
            ConnectionResetError,
            ConnectionAbortedError,
            http.client.IncompleteRead,
            http.client.RemoteDisconnected,
        ) as err:
            if treat_eof_as_interrupted:
                raise _StreamInterrupted(type(err).__name__) from None
            raise
        total_bytes += len(line)
        if total_bytes > max_bytes:
            raise ColabUnavailableError()
        if not line:
            matched = _try_parse_sse_event(data_lines, expected_id, on_output=on_output)
            if matched is not None:
                return matched
            if treat_eof_as_interrupted:
                raise _StreamInterrupted("EOF")
            logger.warning("Colab SSE stream ended before JSON-RPC response")
            raise ColabUnavailableError()
        stripped = line.rstrip(b"\r\n")
        if not stripped:
            matched = _try_parse_sse_event(data_lines, expected_id, on_output=on_output)
            data_lines = []
            if matched is not None:
                return matched
            continue
        if stripped.startswith(b"data:"):
            data_lines.append(stripped[5:].lstrip(b" "))


def _try_parse_sse_event(
    data_lines: list[bytes],
    expected_id: int,
    *,
    on_output: Callable[[str], None] | None = None,
) -> JsonDict | None:
    if not data_lines:
        return None
    try:
        payload_text = b"\n".join(data_lines).decode("utf-8").strip()
    except UnicodeDecodeError:
        return None
    if not payload_text:
        return None
    try:
        event_obj = json.loads(payload_text)
    except ValueError:
        return None
    if not isinstance(event_obj, dict):
        return None
    if event_obj.get("method") == "notifications/progress":
        params = event_obj.get("params")
        if isinstance(params, dict):
            msg = params.get("message")
            if isinstance(msg, str) and on_output is not None:
                for line in msg.splitlines():
                    on_output(line)
        return None
    event_id = event_obj.get("id")
    if type(event_id) is int and event_id == expected_id:
        return cast(JsonDict, event_obj)
    return None


def _safe_exc_label(err: BaseException) -> str:
    """Return exception class names only; never includes URLs, headers, or tokens."""
    if isinstance(err, urllib.error.URLError) and isinstance(err.reason, BaseException):
        return f"URLError({type(err.reason).__name__})"
    return type(err).__name__


def _is_connection_reset(err: BaseException) -> bool:
    drops = (
        ConnectionResetError,
        ConnectionAbortedError,
        http.client.IncompleteRead,
        http.client.RemoteDisconnected,
    )
    if isinstance(err, drops):
        return True
    if isinstance(err, urllib.error.URLError):
        return isinstance(err.reason, drops)
    return False


def _check_jsonrpc_id(msg: JsonDict, expected_id: int) -> None:
    msg_id = msg.get("id")
    if msg_id is not None and not (type(msg_id) is int and msg_id == expected_id):
        raise ColabUnavailableError()


def _extract_mcp_text(result: JsonDict) -> str:
    content = result.get("content")
    if not isinstance(content, list):
        return ""
    parts: list[str] = []
    for item in content:
        if isinstance(item, dict) and item.get("type") == "text":
            text = item.get("text")
            if isinstance(text, str):
                parts.append(text)
    return "\n".join(parts)


def _extract_leading_status(raw_text: str) -> str | None:
    match = _LEADING_STATUS_RE.match(raw_text)
    return match.group(1) if match is not None else None


def _extract_structured_status(obj: JsonDict) -> str | None:
    data = obj.get("data")
    if isinstance(data, dict):
        status = _extract_structured_status(cast(JsonDict, data))
        if status is not None:
            return status
    raw_status = obj.get("status")
    if isinstance(raw_status, str) and raw_status:
        return raw_status.upper()
    raw_code = obj.get("code")
    if type(raw_code) is int and raw_code in _GRPC_CODE_TO_STATUS:
        return _GRPC_CODE_TO_STATUS[raw_code]
    return None


def _raise_for_jsonrpc_error(
    error_obj: object, *, treat_deadline_separately: bool
) -> None:
    status: str | None = None
    if isinstance(error_obj, dict):
        err_dict = cast(JsonDict, error_obj)
        status = _extract_structured_status(err_dict)
        if status is None:
            message = err_dict.get("message")
            if isinstance(message, str):
                status = _extract_leading_status(message)
    elif isinstance(error_obj, str):
        status = _extract_leading_status(error_obj)
    _raise_for_rpc_status(status, treat_deadline_separately=treat_deadline_separately)


def _raise_for_tool_error(result: JsonDict, *, treat_deadline_separately: bool) -> None:
    status: str | None = None
    structured = result.get("structuredContent")
    if isinstance(structured, dict):
        status = _extract_structured_status(cast(JsonDict, structured))
    if status is None:
        text = _extract_mcp_text(result)
        status = _extract_leading_status(text)
        # Colab sends this plain sentence, with no status name, for FAILED_PRECONDITION.
        if status is None and text.lower().startswith("precondition check failed"):
            status = "FAILED_PRECONDITION"
    _raise_for_rpc_status(status, treat_deadline_separately=treat_deadline_separately)


def _raise_for_rpc_status(
    status: str | None, *, treat_deadline_separately: bool
) -> None:
    if treat_deadline_separately and status == "DEADLINE_EXCEEDED":
        raise _DeadlineExceeded()
    if status in ("UNAUTHENTICATED", "PERMISSION_DENIED"):
        raise ColabAuthError()
    # Per official Colab create_runtime docs, FAILED_PRECONDITION means no
    # accelerator capacity, exhausted usage quota, or too many active runtimes.
    if status in ("RESOURCE_EXHAUSTED", "FAILED_PRECONDITION"):
        raise ColabQuotaError()
    if status == "NOT_FOUND":
        raise ColabNotFoundError()
    raise ColabUnavailableError()


def _map_http_error(status: int) -> ColabError:
    if status in (401, 403):
        return ColabAuthError()
    if status == 429:
        return ColabQuotaError()
    if status == 404:
        return ColabNotFoundError()
    return ColabUnavailableError()


def _parse_runtime_spec(raw: object) -> RuntimeSpec:
    if not isinstance(raw, dict):
        raise ColabUnavailableError()
    key = raw.get("key")
    if not isinstance(key, dict):
        raise ColabUnavailableError()
    variant, accelerator, shape = _parse_spec_key(cast(JsonDict, key))
    eligible_raw = raw.get("eligible", False)
    if not isinstance(eligible_raw, bool):
        raise ColabUnavailableError()
    return RuntimeSpec(
        variant=variant,
        accelerator=accelerator,
        shape=shape,
        is_eligible=eligible_raw,
    )


def _parse_spec_key(key: JsonDict) -> tuple[RuntimeVariant, str, RuntimeShape]:
    variant = key.get("variant")
    accelerator = key.get("accelerator")
    shape = key.get("shape")
    if (
        not isinstance(variant, str)
        or variant not in _VALID_VARIANTS
        or not isinstance(accelerator, str)
        or not isinstance(shape, str)
        or shape not in _VALID_SHAPES
    ):
        raise ColabUnavailableError()
    return (
        cast(RuntimeVariant, variant),
        accelerator,
        cast(RuntimeShape, shape),
    )


def _parse_runtime(
    raw: JsonDict, *, include_connection_info: bool = True
) -> ColabRuntime:
    name = raw.get("name")
    spec = raw.get("runtimeSpec")
    if not isinstance(name, str) or not name.startswith("runtimes/"):
        raise ColabUnavailableError()
    if not isinstance(spec, dict):
        raise ColabUnavailableError()
    runtime_id = name.removeprefix("runtimes/")
    if not _ID_RE.fullmatch(runtime_id):
        raise ColabUnavailableError()
    variant, accelerator, shape = _parse_spec_key(cast(JsonDict, spec))

    conn_info: RuntimeConnectionInfo | None = None
    if include_connection_info:
        raw_conn = raw.get("connectionInfo")
        if raw_conn is not None:
            if not isinstance(raw_conn, dict):
                raise ColabUnavailableError()
            conn_info = _parse_connection_info(cast(JsonDict, raw_conn))

    version_raw = raw.get("version")
    version = version_raw if isinstance(version_raw, str) and version_raw else None
    return ColabRuntime(
        runtime_id=runtime_id,
        name=name,
        variant=variant,
        accelerator=accelerator,
        shape=shape,
        connection_info=conn_info,
        version=version,
    )


def _parse_connection_info(raw: JsonDict) -> RuntimeConnectionInfo:
    url = raw.get("url")
    token = raw.get("token")
    expire_raw = raw.get("expireTime")
    if (
        not isinstance(url, str)
        or not url
        or not isinstance(token, str)
        or not token
        or not isinstance(expire_raw, str)
    ):
        raise ColabUnavailableError()
    expire_time = _parse_rfc3339(expire_raw)
    return RuntimeConnectionInfo(url=url, token=token, expire_time=expire_time)


def _parse_rfc3339(value: str) -> datetime:
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError:
        raise ColabUnavailableError() from None
    if dt.tzinfo is None:
        raise ColabUnavailableError()
    return dt.astimezone(UTC)


def _parse_execution_result(
    raw: JsonDict,
    default_session: str,
    default_execution_id: str,
) -> ExecutionResult:
    stdout = _optional_str(raw, "stdout")
    stderr = _optional_str(raw, "stderr")
    result = _optional_str(raw, "result")
    session = _optional_str(raw, "session") or default_session
    execution_id = _optional_str(raw, "executionId") or default_execution_id
    truncated_raw = raw.get("outputTruncated", False)
    if not isinstance(truncated_raw, bool):
        raise ColabUnavailableError()

    exec_error: ExecutionError | None = None
    raw_error = raw.get("executionError")
    if raw_error is not None:
        if not isinstance(raw_error, dict):
            raise ColabUnavailableError()
        err_dict = cast(JsonDict, raw_error)
        tb_raw = err_dict.get("traceback", [])
        if not isinstance(tb_raw, list) or not all(isinstance(f, str) for f in tb_raw):
            raise ColabUnavailableError()
        exec_error = ExecutionError(
            name=_optional_str(err_dict, "name"),
            value=_optional_str(err_dict, "value"),
            traceback=tuple(cast(list[str], tb_raw)),
        )

    return ExecutionResult(
        stdout=stdout,
        stderr=stderr,
        result=result,
        finished=True,
        session=session,
        execution_id=execution_id,
        execution_error=exec_error,
        is_output_truncated=truncated_raw,
    )


def _optional_str(mapping: JsonDict, key: str) -> str:
    value = mapping.get(key, "")
    if not isinstance(value, str):
        raise ColabUnavailableError()
    return value

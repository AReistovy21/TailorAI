"""Synchronous stdlib HTTP client for the official Google Colab API (P11.8k)."""

import base64
import itertools
import json
import logging
import re
import threading
import urllib.error
import urllib.parse
import urllib.request
import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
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
# Official proxy limit is < 50 MB per request; 32 MiB raw is ~42.7 MiB base64 JSON.
DEFAULT_UPLOAD_CHUNK_BYTES: int = 32 * 1024 * 1024
MAX_UPLOAD_CHUNK_BYTES: int = 45 * 1024 * 1024
PROXY_REFRESH_MARGIN_S: float = 60.0

_LOOPBACK_HOSTS: frozenset[str] = frozenset({"127.0.0.1", "localhost"})
_ID_RE: re.Pattern[str] = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
_VALID_VARIANTS: frozenset[str] = frozenset(
    {"VARIANT_CPU", "VARIANT_GPU", "VARIANT_TPU"}
)
_VALID_SHAPES: frozenset[str] = frozenset({"SHAPE_STANDARD", "SHAPE_HIGHMEM"})

type JsonDict = dict[str, object]

logger = logging.getLogger(__name__)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Refuse redirects so Bearer and proxy tokens never leave their origin."""

    def redirect_request(self, *args: object, **kwargs: object) -> None:
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


class _DeadlineExceeded(Exception):
    """Internal signal that Colab cut off a long-running call at its deadline."""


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
        request_timeout_s: float = DEFAULT_TIMEOUT_S,
        execute_timeout_s: float = EXECUTE_TIMEOUT_S,
        create_runtime_timeout_s: float = CREATE_RUNTIME_TIMEOUT_S,
        upload_chunk_bytes: int = DEFAULT_UPLOAD_CHUNK_BYTES,
        proxy_refresh_margin_s: float = PROXY_REFRESH_MARGIN_S,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        if not (1 <= upload_chunk_bytes <= MAX_UPLOAD_CHUNK_BYTES):
            raise ValueError(
                f"upload_chunk_bytes must be between 1 and {MAX_UPLOAD_CHUNK_BYTES}"
            )
        if (
            request_timeout_s <= 0
            or execute_timeout_s <= 0
            or create_runtime_timeout_s <= 0
        ):
            raise ValueError("timeouts must be positive")
        if proxy_refresh_margin_s < 0:
            raise ValueError("proxy_refresh_margin_s must be non-negative")

        self._access_token_provider = access_token_provider
        self._allow_loopback_http = allow_loopback_http
        self._base_url = _validate_url(
            base_url, allow_loopback_http=allow_loopback_http
        )
        self._request_timeout_s = request_timeout_s
        self._execute_timeout_s = execute_timeout_s
        self._create_runtime_timeout_s = create_runtime_timeout_s
        self._upload_chunk_bytes = upload_chunk_bytes
        self._proxy_refresh_margin_s = proxy_refresh_margin_s
        self._now: Callable[[], datetime] = (
            now if now is not None else lambda: datetime.now(UTC)
        )
        self._id_counter = itertools.count(1)
        self._lock = threading.Lock()
        self._connection_cache: dict[str, RuntimeConnectionInfo] = {}

    def list_runtime_specs(self) -> list[RuntimeSpec]:
        """List available Colab runtime specs and user eligibility."""
        payload = self._call_mcp_tool(
            "list_runtime_specs", {}, timeout_s=self._request_timeout_s
        )
        raw_specs = payload.get("runtimeSpecs", [])
        if not isinstance(raw_specs, list):
            raise ColabUnavailableError()
        return [_parse_runtime_spec(item) for item in raw_specs]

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
            "create_runtime", arguments, timeout_s=self._create_runtime_timeout_s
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
        )
        runtime = _parse_runtime(payload)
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
    ) -> ExecutionResult:
        """Run Python in a session; returns `finished=False` on 600 s cutoff."""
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
            )
        except _DeadlineExceeded:
            logger.debug(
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
        return _parse_execution_result(payload, session_resource, execution_id)

    def upload(self, runtime_id: str, path: str, data: bytes) -> None:
        """Upload raw bytes to `path` via the runtime proxy, creating parent dirs."""
        clean_rt = _validate_id(runtime_id, "runtime_id")
        segments = _normalize_remote_path(path)

        # Official proxy requires each parent directory to exist before file PUT.
        for depth in range(1, len(segments)):
            dir_suffix = "/api/contents/" + _encode_segments(segments[:depth])
            self._proxy_request(
                clean_rt,
                "PUT",
                dir_suffix,
                body=json.dumps({"type": "directory"}).encode("utf-8"),
                accepted_statuses=(200, 201, 409),
            )

        file_suffix = "/api/contents/" + _encode_segments(segments)
        if len(data) <= self._upload_chunk_bytes:
            body = _encode_upload_body(data, chunk=None)
            self._proxy_request(
                clean_rt,
                "PUT",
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
            self._proxy_request(
                clean_rt,
                "PUT",
                file_suffix,
                body=body,
                accepted_statuses=(200, 201),
            )

    def download(self, runtime_id: str, path: str) -> bytes:
        """Download raw bytes from `path` via the runtime proxy."""
        clean_rt = _validate_id(runtime_id, "runtime_id")
        segments = _normalize_remote_path(path)
        file_suffix = "/files/" + _encode_segments(segments)
        return self._proxy_request(
            clean_rt,
            "GET",
            file_suffix,
            body=None,
            accepted_statuses=(200,),
        )

    def _call_mcp_tool(
        self,
        tool_name: str,
        arguments: JsonDict,
        *,
        timeout_s: float,
        treat_timeout_as_deadline: bool = False,
    ) -> JsonDict:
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
                raw_response: bytes = response.read()
        except urllib.error.HTTPError as err:
            status = err.code
            err.close()
            logger.warning("Colab MCP tool %s failed with HTTP %d", tool_name, status)
            if treat_timeout_as_deadline and status == 504:
                raise _DeadlineExceeded() from None
            raise _map_http_error(status) from None
        except TimeoutError:
            if treat_timeout_as_deadline:
                raise _DeadlineExceeded() from None
            raise ColabUnavailableError() from None
        except (urllib.error.URLError, OSError, ValueError):
            raise ColabUnavailableError() from None

        message = _parse_mcp_response(raw_response, content_type, req_id)
        if "error" in message and message["error"] is not None:
            err_obj = message["error"]
            err_text = (
                str(err_obj.get("message", ""))
                if isinstance(err_obj, dict)
                else str(err_obj)
            )
            _raise_for_rpc_error(
                err_text, treat_deadline_separately=treat_timeout_as_deadline
            )

        result = message.get("result")
        if not isinstance(result, dict):
            raise ColabUnavailableError()

        if result.get("isError") is True:
            err_text = _extract_mcp_text(cast(JsonDict, result))
            _raise_for_rpc_error(
                err_text, treat_deadline_separately=treat_timeout_as_deadline
            )

        structured = result.get("structuredContent")
        if isinstance(structured, dict):
            return cast(JsonDict, structured)

        # Fallback when an MCP server returns JSON inside text content blocks.
        text_fallback = _extract_mcp_text(cast(JsonDict, result))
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

    def _proxy_request(
        self,
        runtime_id: str,
        method: str,
        suffix: str,
        *,
        body: bytes | None,
        accepted_statuses: tuple[int, ...],
    ) -> bytes:
        for attempt in range(2):
            conn = self._get_connection_info(runtime_id, force_refresh=(attempt == 1))
            try:
                proxy_base = _validate_url(
                    conn.url, allow_loopback_http=self._allow_loopback_http
                )
            except ValueError:
                raise ColabUnavailableError() from None

            headers: dict[str, str] = {"X-Colab-Runtime-Proxy-Token": conn.token}
            if body is not None:
                headers["Content-Type"] = "application/json"

            request = urllib.request.Request(  # noqa: S310  # validated proxy URL
                proxy_base + suffix, data=body, headers=headers, method=method
            )
            try:
                with _OPENER.open(request, timeout=self._request_timeout_s) as resp:
                    status = int(resp.status)
                    raw: bytes = resp.read()
            except urllib.error.HTTPError as err:
                status = err.code
                err.close()
                if status in accepted_statuses:
                    return b""
                if attempt == 0 and status in (401, 403, 404):
                    logger.debug(
                        "Proxy returned HTTP %d for runtime %s; refreshing token once",
                        status,
                        runtime_id,
                    )
                    continue
                raise _map_http_error(status) from None
            except (urllib.error.URLError, TimeoutError, OSError, ValueError):
                raise ColabUnavailableError() from None

            if status in accepted_statuses:
                return raw
            raise _map_http_error(status)

        raise ColabUnavailableError()


def _validate_url(url: str, *, allow_loopback_http: bool) -> str:
    parsed = urllib.parse.urlsplit(url)
    if parsed.username or parsed.password:
        raise ValueError("URL must not contain credentials")
    if parsed.query or parsed.fragment:
        raise ValueError("URL must not contain a query or fragment")
    if not parsed.hostname:
        raise ValueError("URL must include a hostname")
    if parsed.scheme == "https":
        return url.rstrip("/")
    if (
        parsed.scheme == "http"
        and allow_loopback_http
        and parsed.hostname in _LOOPBACK_HOSTS
    ):
        return url.rstrip("/")
    raise ValueError("Colab URLs must use HTTPS")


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
    if "\x00" in path:
        raise ValueError("Invalid remote path")
    stripped = path.lstrip("/")
    if not stripped or stripped.endswith("/"):
        raise ValueError("Remote path must point to a file")
    segments = tuple(stripped.split("/"))
    for segment in segments:
        if segment in ("", ".", ".."):
            raise ValueError("Remote path contains invalid traversal segment")
    return segments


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


def _parse_mcp_response(raw: bytes, content_type: str, expected_id: int) -> JsonDict:
    media = content_type.split(";", 1)[0].strip().lower()
    if media == "text/event-stream":
        return _parse_sse_jsonrpc(raw, expected_id)
    try:
        parsed = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise ColabUnavailableError() from None
    if not isinstance(parsed, dict):
        raise ColabUnavailableError()
    msg = cast(JsonDict, parsed)
    _check_jsonrpc_id(msg, expected_id)
    return msg


def _parse_sse_jsonrpc(raw: bytes, expected_id: int) -> JsonDict:
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise ColabUnavailableError() from None
    normalized = text.replace("\r\n", "\n")
    matched: JsonDict | None = None
    for block in normalized.split("\n\n"):
        data_lines = [
            line[5:].lstrip(" ")
            for line in block.split("\n")
            if line.startswith("data:")
        ]
        if not data_lines:
            continue
        payload_text = "\n".join(data_lines).strip()
        if not payload_text:
            continue
        try:
            event_obj = json.loads(payload_text)
        except ValueError:
            continue
        if not isinstance(event_obj, dict):
            continue
        event_id = event_obj.get("id")
        if type(event_id) is int and event_id == expected_id:
            matched = cast(JsonDict, event_obj)
    if matched is None:
        raise ColabUnavailableError()
    return matched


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


def _raise_for_rpc_error(raw_text: str, *, treat_deadline_separately: bool) -> None:
    upper = raw_text.upper()
    if treat_deadline_separately and "DEADLINE_EXCEEDED" in upper:
        raise _DeadlineExceeded()
    if "UNAUTHENTICATED" in upper or "PERMISSION_DENIED" in upper:
        raise ColabAuthError()
    if "RESOURCE_EXHAUSTED" in upper or "FAILED_PRECONDITION" in upper:
        raise ColabQuotaError()
    if "NOT_FOUND" in upper:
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


def _parse_runtime(raw: JsonDict) -> ColabRuntime:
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


def _check_protocol(provider: Callable[[], str]) -> ColabApi:
    """Static type check helper proving HttpColabApi satisfies ColabApi."""
    return HttpColabApi(provider)

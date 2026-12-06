"""The HTTP API plugin: one native plugin, many services, configured by presets.

It runs on the host with the secrets the credential broker resolved. Security:
HTTPS only, the URL is built here from the preset (the model supplies values,
never a host or a path), redirects are never followed, time and size are capped,
and the secret appears only in the auth header.
"""

import builtins
import json
import logging
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from email.message import Message
from typing import IO, Any
from urllib.parse import quote, urlencode, urlsplit

from app.lab.plugins.broker import redact
from app.lab.plugins.manifest import PluginManifest
from app.lab.plugins.presets import HttpCall, Preset, PresetTool
from app.lab.plugins.protocols import ToolResult, ToolSpec

TIMEOUT_SECONDS = 20.0
MAX_RESPONSE_BYTES = 1_048_576
_TYPES: dict[str, type | tuple[type, ...]] = {
    "string": str,
    "integer": int,
    "boolean": bool,
}

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class HttpRequest:
    method: str
    url: str
    headers: dict[str, str] = field(repr=False)  # carries the auth secret
    body: bytes | None
    timeout_s: float
    max_bytes: int


@dataclass(frozen=True)
class HttpResponse:
    status: int
    headers: Mapping[str, str] = field(default_factory=dict)
    body: bytes = b""


type Transport = Callable[[HttpRequest], HttpResponse]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:  # noqa: ANN401
        return None  # the 3xx answer comes back as an error, never followed


def urllib_transport(request: HttpRequest) -> HttpResponse:
    """Real transport. Reads at most `max_bytes + 1`, so the caller sees oversize."""
    if not request.url.startswith("https://"):
        raise ValueError("https only")
    http_request = urllib.request.Request(  # noqa: S310  # https checked above
        request.url, request.body, request.headers, method=request.method
    )
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(http_request, timeout=request.timeout_s) as response:
            return _response(response.status, response.headers, response, request)
    except urllib.error.HTTPError as error:
        with error:
            return _response(error.code, error.headers, error, request)


def _response(
    status: int, headers: "Message[str, str]", stream: IO[bytes], request: HttpRequest
) -> HttpResponse:
    lowered = {k.lower(): v for k, v in headers.items()}
    # the socket timeout is per read: bound the whole read too (slow-drip server)
    deadline = time.monotonic() + request.timeout_s
    data = b""
    while len(data) <= request.max_bytes:
        chunk = stream.read(min(65_536, request.max_bytes + 1 - len(data)))
        if not chunk:
            break
        data += chunk
        if time.monotonic() > deadline:
            raise TimeoutError("response too slow")
    return HttpResponse(status, lowered, data)


def _fail(error: str, content: str) -> ToolResult:
    return ToolResult(ok=False, content=content, error=error)


def _check_args(tool: PresetTool, args: Mapping[str, object]) -> str | None:
    """None when `args` fit the tool's schema, else why not."""
    props: dict[str, Any] = tool.input_schema.get("properties", {})  # type: ignore[assignment]
    required = tool.input_schema.get("required", [])
    if unknown := sorted(set(args) - set(props)):
        return f"unknown argument {unknown[0]}"
    if missing := [n for n in required if n not in args]:  # type: ignore[attr-defined]
        return f"missing argument {missing[0]}"
    for name, value in args.items():
        spec = props[name]
        # bool is an int in Python: a boolean is not an integer argument
        if not isinstance(value, _TYPES[spec["type"]]) or (
            spec["type"] == "integer" and isinstance(value, bool)
        ):
            return f"argument {name} must be a {spec['type']}"
        if isinstance(value, str) and len(value) > spec.get("maxLength", 1000):
            return f"argument {name} is too long"
    return None


def _segment_ok(value: str) -> bool:
    return bool(value) and not value.startswith(".") and "\\" not in value


def _path(tool: PresetTool, args: Mapping[str, object]) -> str | None:
    path = tool.call.path
    for name in tool.call.path_args:
        value = str(args[name])
        slashed = name in tool.path_args  # only a catalog tool may carry `/`
        parts = value.split("/") if slashed else [value]
        if not all(_segment_ok(p) for p in parts) or (not slashed and "/" in value):
            return None
        path = path.replace("{" + name + "}", quote(value, safe="/" if slashed else ""))
    return path


def _body(call: HttpCall, args: Mapping[str, object]) -> dict[str, object]:
    body: dict[str, object] = dict(call.fixed_body)
    for dotted, arg in call.body.items():
        if arg not in args:
            continue
        *parents, leaf = dotted.split(".")
        node = body
        for key in parents:
            node = node.setdefault(key, {})  # type: ignore[assignment]
        node[leaf] = args[arg]
    return body


class HttpApiPlugin:
    """A `Plugin` built from a preset and the secrets of one run."""

    def __init__(
        self,
        preset: Preset,
        secrets: Mapping[str, str],
        transport: Transport = urllib_transport,
    ) -> None:
        self._preset = preset
        self._secrets = dict(secrets)
        self._transport = transport
        self._manifest = preset.manifest()
        self._started = False

    @property
    def manifest(self) -> PluginManifest:
        return self._manifest

    def start(self) -> None:
        self._started = True

    def stop(self) -> None:
        self._started = False

    def health(self) -> bool:
        return self._started

    def list_tools(self) -> builtins.list[ToolSpec]:
        return [
            ToolSpec(t.id, t.description, t.input_schema) for t in self._preset.tools
        ]

    def call_tool(self, name: str, args: Mapping[str, object]) -> ToolResult:
        tool = next((t for t in self._preset.tools if t.id == name), None)
        if tool is None:
            return _fail("unknown_tool", "The plugin has no such tool.")
        if (problem := _check_args(tool, args)) is not None:
            return _fail("invalid_args", problem)
        secret = self._secrets.get(self._preset.auth.secret)
        if not secret:
            return _fail("secret_missing", "A required key is not set.")
        request = self._request(tool, args, secret)
        if request is None:
            return _fail("invalid_args", "A path argument is not allowed.")
        return self._send(request, secret)

    def _request(
        self, tool: PresetTool, args: Mapping[str, object], secret: str
    ) -> HttpRequest | None:
        call = tool.call
        if (path := _path(tool, args)) is None:
            return None
        query = {q: args[a] for q, a in call.query.items() if a in args}
        url = f"https://{call.host}{path}" + (f"?{urlencode(query)}" if query else "")
        parts = urlsplit(url)
        if parts.hostname != call.host or parts.scheme != "https":
            return None  # defense in depth: the built URL must still be the preset's
        auth = self._preset.auth
        headers = {**call.headers, auth.header: auth.prefix + secret}
        body = None
        if call.body or call.fixed_body:
            body = json.dumps(_body(call, args)).encode()
            headers["Content-Type"] = "application/json"
        return HttpRequest(
            call.method, url, headers, body, TIMEOUT_SECONDS, MAX_RESPONSE_BYTES
        )

    def _send(self, request: HttpRequest, secret: str) -> ToolResult:
        try:
            response = self._transport(request)
        except TimeoutError:
            return _fail("timeout", "The service did not answer in time.")
        except Exception as exc:  # noqa: BLE001  # the text may hold the secret
            logger.warning("http api call failed: %s", type(exc).__name__)
            return _fail("request_failed", "The request failed.")
        if 300 <= response.status < 400:
            return _fail("redirect_refused", "The service answered with a redirect.")
        if len(response.body) > MAX_RESPONSE_BYTES:
            return _fail("response_too_large", "The answer is too large.")
        if not 200 <= response.status < 300:
            return _fail("http_error", f"The service answered {response.status}.")
        try:
            text = response.body.decode()
            json.loads(text)
        except ValueError:
            return _fail("invalid_response", "The answer is not JSON.")
        return ToolResult(ok=True, content=redact(text, [secret]))

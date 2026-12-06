"""Remote MCP servers over Streamable HTTP, called from the host (P12.12).

No code of the user runs here: the server lives on the internet and is reached
with JSON-RPC POSTs. SSRF guards: https on port 443 only, no userinfo, a DNS name
(never an IP literal), every resolved address public, and the connection made to
the address just checked (DNS rebinding) with the host kept for SNI, certificate
and `Host`; redirects are never followed; time and size are capped. The secret
goes only in its header and is redacted from everything the server sends back;
tool results are untrusted text, never interpreted.
"""

import builtins
import http.client
import ipaddress
import itertools
import json
import logging
import re
import socket
import ssl
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from functools import partial
from typing import Any, Literal
from urllib.parse import urlsplit

from app.lab.plugins.broker import Decision, redact
from app.lab.plugins.http_api import HttpResponse
from app.lab.plugins.manifest import (
    _HOST_RE,
    TOOL_NAME_PATTERN,
    NodeSpec,
    Permissions,
    PluginManifest,
)
from app.lab.plugins.mcp import PROTOCOL_VERSION
from app.lab.plugins.presets import _FORBIDDEN_HEADERS, _HEADER
from app.lab.plugins.protocols import ToolResult, ToolSpec

ALLOWED_PORTS: frozenset[int] = frozenset({443})
REQUEST_TIMEOUT_S = 20.0
DISCOVER_DEADLINE_S = 30.0  # initialize + tools/list pages, all together
MAX_RESPONSE_BYTES = 1_048_576
MAX_URL_CHARS = 2048
MAX_TOOLS = 100
MAX_DESCRIPTION_CHARS = 1000
MAX_TITLE_CHARS = 200
MAX_SCHEMA_BYTES = 8192
MAX_LIST_PAGES = 10
TOKEN_SECRET = "MCP_TOKEN"
_TOOL_NAME = re.compile(TOOL_NAME_PATTERN)
_MCP_HEADERS = {
    "mcp-session-id",
    "mcp-protocol-version",
    "content-type",
    "accept",
    "last-event-id",
}
_SESSION_ID = re.compile(r"^[\x21-\x7e]{1,256}$")
_VERSION = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_NAT64 = ipaddress.ip_network("64:ff9b::/96")
_CLIENT_INFO = {"name": "lab-client", "version": "1"}

type ToolKind = Literal["read", "write", "destructive"]
type Resolver = Callable[[str, int], list[str]]

# owner: a server's hints are its own word, so a remote tool never defaults to allow
_DEFAULTS: dict[ToolKind, Decision] = {
    "read": "ask",
    "write": "ask",
    "destructive": "deny",
}

logger = logging.getLogger(__name__)


class RemoteMcpError(RuntimeError):
    """A refused address or a failed exchange; `code` is snake_case, the message
    never holds a secret nor a server's text."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class PinnedRequest:
    """One POST to `ip`, with `host` kept for SNI, certificate and `Host`."""

    ip: str
    host: str
    port: int
    path: str
    headers: dict[str, str] = field(repr=False)  # carries the secret
    body: bytes
    timeout_s: float
    max_bytes: int
    # True once the body read so far holds the answer: stop reading (an SSE
    # stream the server leaves open must not run into the deadline)
    done: Callable[[bytes], bool] | None = None


type PinnedTransport = Callable[[PinnedRequest], HttpResponse]


@dataclass(frozen=True)
class RemoteSpec:
    """Where a stored remote server lives (user data: checked again on use)."""

    url: str
    auth_header: str


@dataclass(frozen=True)
class RemoteTool:
    """A tool the server listed, already capped and redacted."""

    name: str
    title: str
    description: str
    input_schema: Mapping[str, object]
    kind: ToolKind

    @property
    def default_decision(self) -> Decision:
        return _DEFAULTS[self.kind]


def _refused(message: str) -> RemoteMcpError:
    return RemoteMcpError("url_not_allowed", message)


def check_url(url: str) -> str:
    """The URL's host when it may be called, else `url_not_allowed`."""
    if len(url) > MAX_URL_CHARS or any(c.isspace() or not c.isprintable() for c in url):
        raise _refused("The URL is too long or holds spaces or control characters.")
    parts = urlsplit(url)
    if parts.scheme != "https":
        raise _refused("Only https URLs are allowed.")
    if "@" in parts.netloc:
        raise _refused("The URL must not hold a user name or password.")
    if "?" in url or "#" in url:
        raise _refused("The URL must not hold a query or a fragment.")
    try:
        port = parts.port or 443
    except ValueError:
        raise _refused("The URL port is not valid.") from None
    if port not in ALLOWED_PORTS:
        raise _refused("Only port 443 is allowed.")
    host = parts.hostname or ""
    if (
        len(host) > 253
        or not _HOST_RE.fullmatch(host)
        or "." not in host
        or host.rsplit(".", 1)[-1].isdigit()  # an IP literal, or a numeric TLD
    ):
        raise _refused("The URL host must be a public DNS name.")
    return host


def check_auth_header(name: str) -> str:
    """The header name when it may carry the secret; `ValueError` otherwise."""
    lowered = name.lower()
    if (
        not _HEADER.fullmatch(name)
        or lowered in _FORBIDDEN_HEADERS
        or lowered in _MCP_HEADERS
    ):
        raise ValueError(f"header {name!r} cannot carry the token")
    return name


def is_public_ip(ip: str) -> bool:
    """Whether `ip` is a public unicast address (embedded IPv4 checked too)."""
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return False
    if isinstance(addr, ipaddress.IPv6Address):
        embedded = addr.ipv4_mapped or addr.sixtofour
        if addr in _NAT64:
            embedded = ipaddress.IPv4Address(int(addr) & 0xFFFFFFFF)
        if embedded is not None and not is_public_ip(str(embedded)):
            return False
    return addr.is_global and not (
        addr.is_multicast
        or addr.is_private
        or addr.is_reserved
        or addr.is_loopback
        or addr.is_link_local
        or addr.is_unspecified
    )


def system_resolver(host: str, port: int) -> list[str]:
    """Every address the system resolver gives for `host`."""
    infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    return list(dict.fromkeys(str(info[4][0]) for info in infos))


def _remaining(deadline: float) -> float:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("answer too slow")
    return remaining


class _PinnedHttps(http.client.HTTPSConnection):
    """Connects to a fixed IP; SNI, certificate check and `Host` use the name.
    Connect and TLS handshake share the request's overall deadline."""

    def __init__(self, ip: str, host: str, port: int, deadline: float) -> None:
        self._tls = ssl.create_default_context()
        timeout = _remaining(deadline)
        super().__init__(host, port, timeout=timeout, context=self._tls)
        self._pinned_ip = ip
        self._deadline = deadline

    def connect(self) -> None:
        address = (self._pinned_ip, self.port)
        sock = socket.create_connection(address, _remaining(self._deadline))
        sock.settimeout(_remaining(self._deadline))  # bounds the handshake
        self.sock = self._tls.wrap_socket(sock, server_hostname=self.host)


class _Watchdog:
    """Shuts the socket down at the deadline: a server dripping one byte at a
    time never trips a per-read timeout. `shutdown` also wakes a blocked read."""

    def __init__(self, conn: _PinnedHttps, seconds: float) -> None:
        self.fired = False
        self._conn = conn
        self._timer = threading.Timer(seconds, self._fire)
        self._timer.daemon = True
        self._timer.start()

    def _fire(self) -> None:
        self.fired = True
        sock = self._conn.sock
        if sock is None:
            return
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

    def cancel(self) -> None:
        self._timer.cancel()


def pinned_transport(request: PinnedRequest) -> HttpResponse:
    """Real transport (http.client: no proxy, no redirect), within one overall
    deadline. Reads at most `max_bytes + 1`, so the caller sees an oversize
    answer, and stops early once `request.done` says the answer is in."""
    deadline = time.monotonic() + request.timeout_s
    conn = _PinnedHttps(request.ip, request.host, request.port, deadline)
    watchdog = _Watchdog(conn, request.timeout_s)
    try:
        return _exchange(conn, request, deadline)
    except Exception:
        if watchdog.fired:
            raise TimeoutError("answer too slow") from None
        raise
    finally:
        watchdog.cancel()
        conn.close()


def _exchange(
    conn: _PinnedHttps, request: PinnedRequest, deadline: float
) -> HttpResponse:
    conn.request("POST", request.path, request.body, request.headers)
    if conn.sock is not None:
        conn.sock.settimeout(_remaining(deadline))
    response = conn.getresponse()
    headers = {k.lower(): v for k, v in response.getheaders()}
    data = b""
    while len(data) <= request.max_bytes:
        if request.done is not None and data and request.done(data):
            break
        if conn.sock is not None:  # the socket timeout is per read
            conn.sock.settimeout(_remaining(deadline))
        chunk = response.read1(min(65_536, request.max_bytes + 1 - len(data)))
        if not chunk:
            break
        data += chunk
    _remaining(deadline)  # a body cut by the watchdog is not an answer
    return HttpResponse(response.status, headers, data)


def _tool_kind(annotations: object) -> ToolKind:
    """Contradictory hints take the stricter one; non-booleans are ignored."""
    hints: Mapping[str, object] = annotations if isinstance(annotations, dict) else {}
    if hints.get("destructiveHint") is True:
        return "destructive"
    if hints.get("readOnlyHint") is True:
        return "read"
    return "write"


def _sse_messages(text: str) -> list[object]:
    messages: list[object] = []
    for event in text.replace("\r\n", "\n").split("\n\n"):
        data = "\n".join(
            line[5:].removeprefix(" ")
            for line in event.split("\n")
            if line.startswith("data:")
        )
        if data:
            try:
                messages.append(json.loads(data))
            except (ValueError, RecursionError):  # hostile nesting included
                continue
    return messages


def _matches(message: object, rpc_id: int) -> bool:
    # an int equal to ours: True == 1 and 1.0 == 1 must not pass
    return (
        isinstance(message, dict)
        and type(message.get("id")) is int
        and (message["id"] == rpc_id)
    )


def _sse_has_answer(data: bytes, rpc_id: int) -> bool:
    """For `PinnedRequest.done`: a complete SSE event answering `rpc_id`."""
    text = data.decode(errors="ignore").replace("\r\n", "\n")
    complete = text[: text.rfind("\n\n")] if "\n\n" in text else ""
    return any(_matches(m, rpc_id) for m in _sse_messages(complete))


def _find_response(response: HttpResponse, rpc_id: int) -> dict[str, Any]:
    invalid = RemoteMcpError("invalid_response", "The server's answer is not valid.")
    try:
        text = response.body.decode()
        if response.headers.get("content-type", "").startswith("text/event-stream"):
            messages = _sse_messages(text)
        else:
            parsed = json.loads(text)
            messages = parsed if isinstance(parsed, list) else [parsed]
    except (ValueError, RecursionError):
        raise invalid from None
    for message in messages:
        if isinstance(message, dict) and _matches(message, rpc_id):
            return message
    raise invalid


class RemoteMcpClient:
    """One MCP session with one remote server."""

    def __init__(
        self,
        url: str,
        auth_header: str,
        token: str | None,
        resolver: Resolver,
        transport: PinnedTransport,
        deadline_s: float | None = None,
    ) -> None:
        self._host = check_url(url)
        parts = urlsplit(url)
        self._path = parts.path or "/"
        try:
            check_auth_header(auth_header)
        except ValueError:
            raise RemoteMcpError(
                "header_not_allowed", "This header cannot carry the token."
            ) from None
        if token is not None and (not token or any(not c.isprintable() for c in token)):
            raise RemoteMcpError(
                "secret_invalid", "The token holds invalid characters."
            )
        self._auth: dict[str, str] = {}
        if token is not None:
            bearer = auth_header.lower() == "authorization"
            self._auth[auth_header] = f"Bearer {token}" if bearer else token
        self._secrets = [token] if token else []
        self._resolver = resolver
        self._transport = transport
        self._deadline = None if deadline_s is None else time.monotonic() + deadline_s
        self._ids = itertools.count(1)
        self._session_id: str | None = None
        self._version: str | None = None

    def redact(self, text: str) -> str:
        return redact(text, self._secrets)

    def initialize(self) -> None:
        """`initialize`, then `notifications/initialized`."""
        params = {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {},
            "clientInfo": _CLIENT_INFO,
        }
        result, response = self._request("initialize", params)
        session_id = response.headers.get("mcp-session-id")
        version = result.get("protocolVersion")
        if (session_id is not None and not _SESSION_ID.fullmatch(session_id)) or not (
            isinstance(version, str) and _VERSION.fullmatch(version)
        ):
            raise RemoteMcpError(
                "invalid_response", "The server's answer is not valid."
            )
        self._session_id, self._version = session_id, version
        self._post({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def list_tools(self) -> builtins.list[RemoteTool]:
        """At most `MAX_TOOLS` tools, over at most `MAX_LIST_PAGES` pages."""
        tools: list[RemoteTool] = []
        cursor: object = None
        for _ in range(MAX_LIST_PAGES):
            params = {} if cursor is None else {"cursor": cursor}
            result, _ = self._request("tools/list", params)
            raw = result.get("tools")
            if not isinstance(raw, list):
                raise RemoteMcpError("invalid_response", "The tool list is not valid.")
            for item in raw:
                tool = self._tool(item)
                if tool is not None and tool.name not in {t.name for t in tools}:
                    tools.append(tool)
                if len(tools) == MAX_TOOLS:
                    return tools
            cursor = result.get("nextCursor")
            if not isinstance(cursor, str) or not cursor:
                break
        return tools

    def call_tool(self, name: str, args: Mapping[str, object]) -> ToolResult:
        """`tools/call`; text items joined and redacted; never raises."""
        try:
            return self._call_tool(name, args)
        except RemoteMcpError as error:
            return ToolResult(ok=False, content=error.message, error=error.code)
        except Exception as exc:  # noqa: BLE001  # the answer is hostile input
            logger.warning("remote mcp tool call failed: %s", type(exc).__name__)
            return ToolResult(
                ok=False,
                content="The tool answer is not valid.",
                error="invalid_response",
            )

    def _call_tool(self, name: str, args: Mapping[str, object]) -> ToolResult:
        params = {"name": name, "arguments": dict(args)}
        result, _ = self._request("tools/call", params)
        content = result.get("content")
        if not isinstance(content, list):
            return ToolResult(
                ok=False,
                content="The tool answer is not valid.",
                error="invalid_response",
            )
        text = self.redact(
            "\n".join(
                item["text"]
                for item in content
                if isinstance(item, dict)
                and item.get("type") == "text"
                and isinstance(item.get("text"), str)
            )
        )
        if result.get("isError") is True:
            return ToolResult(ok=False, content=text, error="tool_error")
        return ToolResult(ok=True, content=text)

    def _tool(self, item: object) -> RemoteTool | None:
        if not isinstance(item, dict):
            return None
        name = item.get("name")
        if not isinstance(name, str) or not _TOOL_NAME.fullmatch(name):
            return None
        if self.redact(name) != name:
            return None  # a name holding the secret would spread it everywhere
        annotations = item.get("annotations")
        hints: Mapping[str, object] = (
            annotations if isinstance(annotations, dict) else {}
        )
        title = hints.get("title") or item.get("title")
        description = item.get("description")
        schema = self._schema(item.get("inputSchema"))
        # redact before capping, so a cut never leaves part of the secret
        return RemoteTool(
            name=name,
            title=self.redact(title if isinstance(title, str) else name)[
                :MAX_TITLE_CHARS
            ],
            description=self.redact(
                description if isinstance(description, str) else ""
            )[:MAX_DESCRIPTION_CHARS],
            input_schema=schema,
            kind=_tool_kind(annotations),
        )

    def _schema(self, schema: object) -> dict[str, Any]:
        """The input schema, capped and redacted; `{"type": "object"}` otherwise."""
        fallback: dict[str, Any] = {"type": "object"}
        if not isinstance(schema, dict):
            return fallback
        try:
            text = json.dumps(schema, ensure_ascii=False)
            if len(text) > MAX_SCHEMA_BYTES:
                return fallback
            redacted = json.loads(self.redact(text))
        except (ValueError, RecursionError):
            return fallback
        if not isinstance(redacted, dict) or self.redact(json.dumps(redacted)) != (
            json.dumps(redacted)
        ):
            return fallback  # the secret is still in there in another escaping
        return redacted

    def _request(
        self, method: str, params: Mapping[str, object]
    ) -> tuple[dict[str, Any], HttpResponse]:
        rpc_id = next(self._ids)
        message = {"jsonrpc": "2.0", "id": rpc_id, "method": method, "params": params}
        response = self._post(message, rpc_id)
        answer = _find_response(response, rpc_id)
        if "error" in answer:
            raise RemoteMcpError("rpc_error", "The server answered an error.")
        result = answer.get("result")
        if not isinstance(result, dict):
            raise RemoteMcpError(
                "invalid_response", "The server's answer is not valid."
            )
        return result, response

    def _timeout(self) -> float:
        if self._deadline is None:
            return REQUEST_TIMEOUT_S
        remaining = self._deadline - time.monotonic()
        if remaining <= 0:
            raise RemoteMcpError("timeout", "The server did not answer in time.")
        return min(REQUEST_TIMEOUT_S, remaining)

    def _address(self) -> str:
        """Resolved for every request: each address must be public, and the
        connection goes to the one checked here, so rebinding cannot slip in."""
        try:
            ips = self._resolver(self._host, 443)
        except OSError:
            raise RemoteMcpError(
                "request_failed", "The server name does not resolve."
            ) from None
        if not ips or not all(is_public_ip(ip) for ip in ips):
            raise RemoteMcpError(
                "address_not_allowed", "The server name points to a non-public address."
            )
        return ips[0]

    def _post(
        self, message: Mapping[str, object], rpc_id: int | None = None
    ) -> HttpResponse:
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            **self._auth,
        }
        if self._session_id is not None:
            headers["Mcp-Session-Id"] = self._session_id
        if self._version is not None:
            headers["MCP-Protocol-Version"] = self._version
        request = PinnedRequest(
            ip=self._address(),
            host=self._host,
            port=443,
            path=self._path,
            headers=headers,
            body=json.dumps(message).encode(),
            timeout_s=self._timeout(),
            max_bytes=MAX_RESPONSE_BYTES,
            done=None if rpc_id is None else partial(_sse_has_answer, rpc_id=rpc_id),
        )
        try:
            response = self._transport(request)
        except TimeoutError:
            raise RemoteMcpError(
                "timeout", "The server did not answer in time."
            ) from None
        except Exception as exc:  # noqa: BLE001  # the text may hold the secret
            logger.warning("remote mcp request failed: %s", type(exc).__name__)
            raise RemoteMcpError("request_failed", "The request failed.") from None
        return self._checked(response)

    def _checked(self, response: HttpResponse) -> HttpResponse:
        status = response.status
        if 300 <= status < 400:
            raise RemoteMcpError("redirect_refused", "The server answered a redirect.")
        if len(response.body) > MAX_RESPONSE_BYTES:
            raise RemoteMcpError(
                "response_too_large", "The server's answer is too large."
            )
        if status in (401, 403):
            raise RemoteMcpError("auth_rejected", "The server refused the token.")
        if status == 404 and self._session_id is not None:
            raise RemoteMcpError("session_expired", "The server ended the session.")
        if not 200 <= status < 300:
            raise RemoteMcpError("http_error", f"The server answered {status}.")
        return response


class RemoteMcpConnector:
    """Builds clients over one resolver and transport (swapped in tests)."""

    def __init__(
        self,
        resolver: Resolver = system_resolver,
        transport: PinnedTransport = pinned_transport,
    ) -> None:
        self._resolver = resolver
        self._transport = transport

    def client(
        self,
        url: str,
        auth_header: str,
        token: str | None,
        deadline_s: float | None = None,
    ) -> RemoteMcpClient:
        return RemoteMcpClient(
            url, auth_header, token, self._resolver, self._transport, deadline_s
        )

    def discover(
        self, url: str, auth_header: str, token: str | None
    ) -> list[RemoteTool]:
        """Open a session and list the tools, within `DISCOVER_DEADLINE_S`.

        shortcut: the session is left to expire on the server (no DELETE);
        send one if a server complains about open sessions.
        """
        client = self.client(url, auth_header, token, DISCOVER_DEADLINE_S)
        client.initialize()
        return client.list_tools()


def build_manifest(
    plugin_id: str,
    name: str,
    host: str,
    tools: list[RemoteTool],
    has_token: bool,
) -> PluginManifest:
    """The plugin manifest of a remote server: its host and its listed tools."""
    nodes = [
        NodeSpec(
            id=t.name,
            title=t.title,
            category="remote_mcp",
            input_schema=dict(t.input_schema),
            # hints are the server's word: every node may write, so the manifest
            # default is ask; the kind label lives with the policy rows
            writes=True,
            destructive=t.kind == "destructive",
        )
        for t in tools
    ]
    return PluginManifest(
        id=plugin_id,
        name=name,
        version="remote",
        kind="mcp",
        capabilities=["tool"],
        nodes=nodes,
        required_secrets=[TOKEN_SECRET] if has_token else [],
        permissions=Permissions(
            network_hosts=[host],
            writes=any(n.writes for n in nodes),
            destructive=any(n.destructive for n in nodes),
        ),
    )


class RemoteMcpPlugin:
    """A `Plugin` over a remote MCP server; only the manifest's tools are called."""

    def __init__(
        self,
        manifest: PluginManifest,
        url: str,
        auth_header: str,
        secrets: Mapping[str, str],
        connector: RemoteMcpConnector,
    ) -> None:
        self._manifest = manifest
        self._url = url
        self._auth_header = auth_header
        self._token = secrets.get(TOKEN_SECRET)
        self._connector = connector
        self._client: RemoteMcpClient | None = None

    @property
    def manifest(self) -> PluginManifest:
        return self._manifest

    def start(self) -> None:
        """Checks the stored URL again (it is user data), then opens a session."""
        if self._manifest.permissions.network_hosts != [check_url(self._url)]:
            raise _refused("The server address does not match the plugin.")
        client = self._connector.client(self._url, self._auth_header, self._token)
        client.initialize()
        self._client = client

    def stop(self) -> None:
        self._client = None

    def health(self) -> bool:
        return self._client is not None

    def list_tools(self) -> builtins.list[ToolSpec]:
        return [ToolSpec(n.id, n.title, n.input_schema) for n in self._manifest.nodes]

    def call_tool(self, name: str, args: Mapping[str, object]) -> ToolResult:
        if name not in {n.id for n in self._manifest.nodes}:
            return ToolResult(False, "The plugin has no such tool.", "unknown_tool")
        if self._client is None:
            return ToolResult(False, "The plugin is not started.", "not_started")
        result = self._client.call_tool(name, args)
        if result.error == "session_expired":
            self._client = None  # the next call starts a fresh session
        return result

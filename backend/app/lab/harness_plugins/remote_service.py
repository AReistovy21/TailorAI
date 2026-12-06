"""Remote MCP servers (P12.12) and the per-tool policy rows of every plugin.

A remote server is a `harness_plugins` row of kind `mcp` with `remote` set and no
command: nothing runs on this host. Its token is a plugin secret (`MCP_TOKEN`,
encrypted at rest), never returned. Each create or refresh calls the server, so
both are rate limited per user like the RunPod save.
"""

import asyncio
import uuid
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth.stores import AttemptCounter
from app.core.errors import (
    ConflictError,
    NotFoundError,
    ServiceUnavailableError,
    TooManyRequestsError,
    UnprocessableError,
)
from app.core.hf_token.crypto import TokenCipher
from app.lab.harness_plugins import service
from app.lab.harness_plugins.models import HarnessPlugin, HarnessPluginSecret
from app.lab.harness_plugins.schemas import (
    RemoteMcpCreate,
    RemoteMcpList,
    RemoteMcpRead,
    ToolKind,
    ToolPolicy,
    ToolPolicyList,
    ToolPolicyUpdate,
)
from app.lab.plugins.broker import ApprovalPolicy, Decision
from app.lab.plugins.manifest import NodeSpec, PluginManifest
from app.lab.plugins.remote_mcp import (
    TOKEN_SECRET,
    RemoteMcpConnector,
    RemoteMcpError,
    RemoteTool,
    build_manifest,
    check_url,
)

MAX_REMOTE_SERVERS = 10
MAX_REMOTE_CONNECTS = 20
CONNECT_WINDOW_SECONDS = 15 * 60
_DECISIONS: frozenset[str] = frozenset({"allow", "ask", "deny"})
_STRICTNESS: tuple[str, ...] = ("allow", "ask", "deny")
_KINDS: frozenset[str] = frozenset({"read", "write", "destructive"})
_URL_CODES = {"url_not_allowed", "address_not_allowed"}
_MESSAGES = {
    "auth_rejected": "The server refused the token.",
    "timeout": "The server did not answer in time.",
    "redirect_refused": "The server answered a redirect (not followed).",
    "response_too_large": "The server's answer is over 1 MiB.",
}


def _reserve_connect(counter: AttemptCounter, owner_id: UUID) -> None:
    key = f"remote_mcp_connects:{owner_id}"
    if counter.incr(key, CONNECT_WINDOW_SECONDS) > MAX_REMOTE_CONNECTS:
        raise TooManyRequestsError(
            "too_many_attempts",
            "Too many attempts, try again later",
            retry_after=max(counter.ttl(key), 1),
        )


def _host(url: str) -> str:
    try:
        return check_url(url)
    except RemoteMcpError as error:
        raise UnprocessableError("url_not_allowed", error.message) from None


async def _discover(
    connector: RemoteMcpConnector, url: str, header: str, token: str | None
) -> list[RemoteTool]:
    try:
        return await asyncio.to_thread(connector.discover, url, header, token)
    except RemoteMcpError as error:
        if error.code in _URL_CODES:
            raise UnprocessableError("url_not_allowed", error.message) from None
        if error.code == "auth_rejected":
            raise UnprocessableError(
                "remote_mcp_auth_rejected", _MESSAGES["auth_rejected"]
            ) from None
        message = _MESSAGES.get(error.code, "The server could not be reached.")
        raise ServiceUnavailableError("remote_mcp_unavailable", message) from None


def _bare_token(header: str, token: str | None) -> str | None:
    """The secret alone: a pasted `Bearer x` keeps redaction exact."""
    if token is None:
        return None
    if header.lower() == "authorization" and token.lower().startswith("bearer "):
        return token[7:].strip() or None
    return token.strip() or None


def _remote_of(row: HarnessPlugin) -> dict[str, object]:
    if row.remote is None:
        raise NotFoundError("plugin_not_found", "Plugin not found.")
    return row.remote


def _read(row: HarnessPlugin, has_token: bool) -> RemoteMcpRead:
    remote = _remote_of(row)
    manifest = PluginManifest.model_validate(row.manifest)
    url = str(remote["url"])
    return RemoteMcpRead(
        plugin_id=row.plugin_id,
        name=manifest.name,
        url=url,
        host=manifest.permissions.network_hosts[0],
        auth_header=str(remote["authHeader"]),
        has_token=has_token,
        tool_count=len(manifest.nodes),
    )


def _stored_tools(tools: list[RemoteTool]) -> list[dict[str, str]]:
    # the kind label from the hints lives here: every remote node writes
    return [
        {"name": t.name, "description": t.description, "kind": t.kind} for t in tools
    ]


def _stored_kinds(row: HarnessPlugin) -> dict[str, ToolKind]:
    tools = [] if row.remote is None else row.remote.get("tools", [])
    return {t["name"]: t["kind"] for t in tools if t.get("kind") in _KINDS}


async def create_remote(
    session: AsyncSession,
    cipher: TokenCipher | None,
    counter: AttemptCounter,
    connector: RemoteMcpConnector,
    owner_id: UUID,
    data: RemoteMcpCreate,
) -> RemoteMcpRead:
    """Check the URL, list the server's tools, then store it with the defaults."""
    host = _host(data.url)
    token = _bare_token(data.auth_header, data.token)
    ciphertext = (
        None if token is None else service.require_cipher(cipher).encrypt(token)
    )
    taken = await session.scalar(
        select(HarnessPlugin.id).where(
            HarnessPlugin.owner_id == owner_id,
            HarnessPlugin.plugin_id == data.plugin_id,
        )
    )
    if taken is not None:
        raise ConflictError("plugin_exists", "A plugin with this id already exists.")
    count = await session.scalar(
        select(func.count()).where(
            HarnessPlugin.owner_id == owner_id, HarnessPlugin.remote.is_not(None)
        )
    )
    if (count or 0) >= MAX_REMOTE_SERVERS:
        raise ConflictError(
            "remote_mcp_limit",
            f"At most {MAX_REMOTE_SERVERS} remote MCP servers per account.",
        )
    _reserve_connect(counter, owner_id)
    tools = await _discover(connector, data.url, data.auth_header, token)
    manifest = build_manifest(data.plugin_id, data.name, host, tools, token is not None)
    row = HarnessPlugin(
        id=uuid.uuid4(),
        owner_id=owner_id,
        plugin_id=data.plugin_id,
        manifest=manifest.model_dump(by_alias=True, mode="json"),
        command=[],
        remote={
            "url": data.url,
            "authHeader": data.auth_header,
            "tools": _stored_tools(tools),
        },
        tool_policies={t.name: t.default_decision for t in tools},
    )
    session.add(row)
    if ciphertext is not None:
        await session.flush()  # the secret's foreign key needs the plugin row
        session.add(
            HarnessPluginSecret(
                owner_id=owner_id,
                plugin_id=data.plugin_id,
                name=TOKEN_SECRET,
                ciphertext=ciphertext,
            )
        )
    try:
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        raise ConflictError(
            "plugin_exists", "A plugin with this id already exists."
        ) from error
    return _read(row, token is not None)


async def list_remote(session: AsyncSession, owner_id: UUID) -> RemoteMcpList:
    rows = list(
        await session.scalars(
            select(HarnessPlugin)
            .where(
                HarnessPlugin.owner_id == owner_id, HarnessPlugin.remote.is_not(None)
            )
            .order_by(HarnessPlugin.plugin_id)
        )
    )
    names = await service._secret_names(session, owner_id)  # noqa: SLF001
    items = [_read(r, TOKEN_SECRET in names.get(r.plugin_id, [])) for r in rows]
    return RemoteMcpList(items=items, total=len(items))


async def delete_remote(session: AsyncSession, owner_id: UUID, plugin_id: str) -> None:
    _remote_of(await service.get_row(session, owner_id, plugin_id))
    await service.delete_plugin(session, owner_id, plugin_id)


def _kind(node: NodeSpec) -> ToolKind:
    if node.destructive:
        return "destructive"
    return "write" if node.writes else "read"


async def refresh_remote(
    session: AsyncSession,
    cipher: TokenCipher | None,
    counter: AttemptCounter,
    connector: RemoteMcpConnector,
    owner_id: UUID,
    plugin_id: str,
) -> RemoteMcpRead:
    """List the tools again; when a tool's kind changed, the stricter of the
    saved decision and the new default wins."""
    row = await service.get_row(session, owner_id, plugin_id)
    remote = _remote_of(row)
    old = PluginManifest.model_validate(row.manifest)
    secrets = await service.plugin_secrets(session, cipher, owner_id, plugin_id)
    token = secrets.get(TOKEN_SECRET)
    if TOKEN_SECRET in old.required_secrets and token is None:
        raise UnprocessableError("secret_missing", "The server's token is not set.")
    url, header = str(remote["url"]), str(remote["authHeader"])
    host = _host(url)
    _reserve_connect(counter, owner_id)
    tools = await _discover(connector, url, header, token)
    manifest = build_manifest(
        plugin_id, old.name, host, tools, TOKEN_SECRET in old.required_secrets
    )
    old_kinds = _stored_kinds(row)
    policies: dict[str, str] = {}
    for tool in tools:
        kept = row.tool_policies.get(tool.name)
        if kept not in _DECISIONS:
            policies[tool.name] = tool.default_decision
        elif old_kinds.get(tool.name) == tool.kind:
            policies[tool.name] = str(kept)
        else:
            choices = (str(kept), tool.default_decision)
            policies[tool.name] = max(choices, key=_STRICTNESS.index)
    row.manifest = manifest.model_dump(by_alias=True, mode="json")
    row.remote = {"url": url, "authHeader": header, "tools": _stored_tools(tools)}
    row.tool_policies = policies
    await session.commit()
    return _read(row, token is not None)


def _policies(row: HarnessPlugin) -> ToolPolicyList:
    manifest = service._manifest_of(row)  # noqa: SLF001
    described: dict[str, str] = {}
    if row.remote is not None:
        described = {t["name"]: t["description"] for t in row.remote.get("tools", [])}
    kinds = _stored_kinds(row)
    policy = ApprovalPolicy()
    items: list[ToolPolicy] = []
    for node in manifest.nodes:
        saved = row.tool_policies.get(node.id)
        decision: Decision = (
            saved  # type: ignore[assignment]  # checked against _DECISIONS
            if saved in _DECISIONS
            else policy.decide(manifest, node.id)
        )
        items.append(
            ToolPolicy(
                name=node.id,
                description=described.get(node.id, node.title),
                kind=kinds.get(node.id, _kind(node)),
                decision=decision,
            )
        )
    return ToolPolicyList(items=items, total=len(items))


async def get_tools(
    session: AsyncSession, owner_id: UUID, plugin_id: str
) -> ToolPolicyList:
    return _policies(await service.get_row(session, owner_id, plugin_id))


async def put_tools(
    session: AsyncSession, owner_id: UUID, plugin_id: str, data: ToolPolicyUpdate
) -> ToolPolicyList:
    """Change the listed decisions only; every name must be a tool of the plugin."""
    row = await service.get_row(session, owner_id, plugin_id)
    names = {n.id for n in service._manifest_of(row).nodes}  # noqa: SLF001
    unknown = sorted({item.name for item in data.items} - names)
    if unknown:
        raise UnprocessableError("tool_not_found", f"Unknown tool: {unknown[0]}.")
    merged = {k: v for k, v in row.tool_policies.items() if k in names}
    merged.update({item.name: item.decision for item in data.items})
    row.tool_policies = merged  # a new dict, so the JSON column is saved
    await session.commit()
    return _policies(row)

"""HTTP routes of plugins and control files (`contracts/P12.2.openapi.json`),
remote MCP servers and tool policies (`contracts/P12.12.openapi.json`)."""

from pathlib import Path

from flask import Blueprint, Response, current_app, jsonify, request
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.auth.guard import current_user, require_login
from app.core.errors import ServiceUnavailableError
from app.core.hf_token.crypto import TokenCipher
from app.core.schemas import parse, parse_query, parse_uuid
from app.lab.harness_plugins import remote_service, service
from app.lab.harness_plugins.schemas import (
    ComposeQuery,
    ControlFileWrite,
    ControlPathQuery,
    McpPluginCreate,
    PresetInstall,
    RemoteMcpCreate,
    SecretWrite,
    ToolPolicyUpdate,
)
from app.lab.plugins.remote_mcp import RemoteMcpConnector

blueprint = Blueprint("lab_harness_plugins", __name__, url_prefix="/api/lab/harness")


def _maker() -> async_sessionmaker[AsyncSession]:
    maker: async_sessionmaker[AsyncSession] | None = current_app.extensions.get(
        "lab_sessionmaker"
    )
    if maker is None:
        raise ServiceUnavailableError(
            "lab_database_unavailable", "The Lab database is not configured."
        )
    return maker


def _data_dir() -> Path:
    data_dir: Path = current_app.extensions["lab_data_dir"]
    return data_dir


def _cipher() -> TokenCipher | None:
    cipher: TokenCipher | None = current_app.extensions["hf_token_cipher"]
    return cipher


def _connector() -> RemoteMcpConnector:
    connector: RemoteMcpConnector = current_app.extensions["lab_remote_mcp"]
    return connector


def _json(body: BaseModel, status: int = 200) -> tuple[Response, int]:
    response = jsonify(body.model_dump(by_alias=True, mode="json"))
    response.headers["Cache-Control"] = "no-store"
    return response, status


@blueprint.get("/plugins")
@require_login
async def list_plugins() -> tuple[Response, int]:
    async with _maker()() as session:
        return _json(await service.list_plugins(session, current_user().user_id))


@blueprint.post("/plugins/mcp")
@require_login
async def register_mcp() -> tuple[Response, int]:
    data = parse(McpPluginCreate, request.get_json(silent=True), "body")
    async with _maker()() as session:
        plugin = await service.register_mcp(
            session, current_user().user_id, data.manifest, data.command
        )
    return _json(plugin, 201)


@blueprint.get("/plugins/presets")
@require_login
async def list_presets() -> tuple[Response, int]:
    async with _maker()() as session:
        return _json(await service.list_presets(session, current_user().user_id))


@blueprint.post("/plugins/preset")
@require_login
async def install_preset() -> tuple[Response, int]:
    data = parse(PresetInstall, request.get_json(silent=True), "body")
    async with _maker()() as session:
        plugin = await service.install_preset(
            session, current_user().user_id, data.preset_id
        )
    return _json(plugin, 201)


@blueprint.delete("/plugins/<pluginId>")
@require_login
async def delete_plugin(pluginId: str) -> tuple[str, int]:  # noqa: N803  # matches the contract
    async with _maker()() as session:
        await service.delete_plugin(session, current_user().user_id, pluginId)
    return "", 204


@blueprint.get("/plugins/remote-mcp")
@require_login
async def list_remote_mcp() -> tuple[Response, int]:
    async with _maker()() as session:
        return _json(await remote_service.list_remote(session, current_user().user_id))


@blueprint.post("/plugins/remote-mcp")
@require_login
async def create_remote_mcp() -> tuple[Response, int]:
    data = parse(RemoteMcpCreate, request.get_json(silent=True), "body")
    async with _maker()() as session:
        server = await remote_service.create_remote(
            session,
            _cipher(),
            current_app.extensions["session_store"],
            _connector(),
            current_user().user_id,
            data,
        )
    return _json(server, 201)


@blueprint.delete("/plugins/remote-mcp/<pluginId>")
@require_login
async def delete_remote_mcp(pluginId: str) -> tuple[str, int]:  # noqa: N803
    async with _maker()() as session:
        await remote_service.delete_remote(session, current_user().user_id, pluginId)
    return "", 204


@blueprint.post("/plugins/remote-mcp/<pluginId>/refresh")
@require_login
async def refresh_remote_mcp(pluginId: str) -> tuple[Response, int]:  # noqa: N803
    async with _maker()() as session:
        server = await remote_service.refresh_remote(
            session,
            _cipher(),
            current_app.extensions["session_store"],
            _connector(),
            current_user().user_id,
            pluginId,
        )
    return _json(server)


@blueprint.get("/plugins/<pluginId>/tools")
@require_login
async def get_tools(pluginId: str) -> tuple[Response, int]:  # noqa: N803
    async with _maker()() as session:
        return _json(
            await remote_service.get_tools(session, current_user().user_id, pluginId)
        )


@blueprint.put("/plugins/<pluginId>/tools")
@require_login
async def put_tools(pluginId: str) -> tuple[Response, int]:  # noqa: N803
    data = parse(ToolPolicyUpdate, request.get_json(silent=True), "body")
    async with _maker()() as session:
        return _json(
            await remote_service.put_tools(
                session, current_user().user_id, pluginId, data
            )
        )


@blueprint.put("/plugins/<pluginId>/secrets/<name>")
@require_login
async def put_secret(pluginId: str, name: str) -> tuple[str, int]:  # noqa: N803
    data = parse(SecretWrite, request.get_json(silent=True), "body")
    async with _maker()() as session:
        await service.put_secret(
            session, _cipher(), current_user().user_id, pluginId, name, data.value
        )
    return "", 204


@blueprint.delete("/plugins/<pluginId>/secrets/<name>")
@require_login
async def delete_secret(pluginId: str, name: str) -> tuple[str, int]:  # noqa: N803
    async with _maker()() as session:
        await service.delete_secret(session, current_user().user_id, pluginId, name)
    return "", 204


@blueprint.get("/projects/<projectId>/control")
@require_login
async def scan_control(projectId: str) -> tuple[Response, int]:  # noqa: N803
    async with _maker()() as session:
        return _json(
            await service.scan(
                session,
                _data_dir(),
                current_user().user_id,
                parse_uuid(projectId, "projectId"),
            )
        )


@blueprint.put("/projects/<projectId>/control/files/content")
@require_login
async def write_file(projectId: str) -> tuple[Response, int]:  # noqa: N803
    query = parse_query(ControlPathQuery, request.args)
    data = parse(ControlFileWrite, request.get_json(silent=True), "body")
    async with _maker()() as session:
        entry = await service.write_file(
            session,
            _data_dir(),
            current_user().user_id,
            parse_uuid(projectId, "projectId"),
            query.path,
            data.content,
        )
    return _json(entry)


@blueprint.delete("/projects/<projectId>/control/files/content")
@require_login
async def delete_file(projectId: str) -> tuple[str, int]:  # noqa: N803
    query = parse_query(ControlPathQuery, request.args)
    async with _maker()() as session:
        await service.delete_file(
            session,
            _data_dir(),
            current_user().user_id,
            parse_uuid(projectId, "projectId"),
            query.path,
        )
    return "", 204


@blueprint.get("/projects/<projectId>/control/hooks")
@require_login
async def get_hooks(projectId: str) -> Response:  # noqa: N803
    async with _maker()() as session:
        hooks = await service.get_hooks(
            session,
            _data_dir(),
            current_user().user_id,
            parse_uuid(projectId, "projectId"),
        )
    return jsonify(hooks=hooks)


@blueprint.put("/projects/<projectId>/control/hooks")
@require_login
async def put_hooks(projectId: str) -> Response:  # noqa: N803
    async with _maker()() as session:
        hooks = await service.put_hooks(
            session,
            _data_dir(),
            current_user().user_id,
            parse_uuid(projectId, "projectId"),
            request.get_json(silent=True),
        )
    return jsonify(hooks=hooks)


@blueprint.get("/projects/<projectId>/control/compose")
@require_login
async def compose(projectId: str) -> tuple[Response, int]:  # noqa: N803
    query = parse_query(ComposeQuery, request.args)
    async with _maker()() as session:
        return _json(
            await service.compose(
                session,
                _data_dir(),
                current_user().user_id,
                parse_uuid(projectId, "projectId"),
                query.node_id,
                query.role,
            )
        )

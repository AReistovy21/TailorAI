"""HTTP routes of the cloud providers."""

from flask import Blueprint, Response, current_app, jsonify, request

from app.core.auth.guard import current_user, require_login
from app.core.hf_token.crypto import TokenCipher
from app.core.schemas import parse
from app.db.core import get_core_session
from app.lab.machines.providers import service
from app.lab.machines.providers.registry import ProviderRegistry
from app.lab.machines.providers.schemas import (
    InstanceList,
    ProviderCredentialsWrite,
    ProviderList,
    ProviderRead,
    RemoteInstanceRead,
)

blueprint = Blueprint(
    "lab_providers", __name__, url_prefix="/api/lab/machines/providers"
)


def _registry() -> ProviderRegistry:
    registry: ProviderRegistry = current_app.extensions["lab_providers"]
    return registry


def _cipher() -> TokenCipher | None:
    cipher: TokenCipher | None = current_app.extensions["hf_token_cipher"]
    return cipher


def _json(
    body: ProviderRead | ProviderList | InstanceList | RemoteInstanceRead,
) -> Response:
    response = jsonify(body.model_dump(by_alias=True, mode="json"))
    response.headers["Cache-Control"] = "no-store"
    return response


@blueprint.get("")
@require_login
async def list_providers() -> Response:
    async with get_core_session() as session:
        rows = await service.list_providers(
            session, _cipher(), _registry(), current_user().user_id
        )
    items = [ProviderRead.from_domain(meta, connected) for meta, connected in rows]
    return _json(ProviderList(items=items, total=len(items)))


@blueprint.put("/<providerId>/credentials")
@require_login
async def put_credentials(providerId: str) -> Response:
    provider = _registry().get(providerId)
    data = parse(ProviderCredentialsWrite, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        meta = await service.connect(
            session,
            _cipher(),
            current_app.extensions["session_store"],
            provider,
            current_user().user_id,
            data.credentials,
        )
    return _json(ProviderRead.from_domain(meta, True))


@blueprint.delete("/<providerId>/credentials")
@require_login
async def delete_credentials(providerId: str) -> Response:
    _registry().get(providerId)
    async with get_core_session() as session:
        await service.disconnect(session, current_user().user_id, providerId)
    return Response(status=204)


@blueprint.get("/<providerId>/instances")
@require_login
async def list_instances(providerId: str) -> Response:
    provider = _registry().get(providerId)
    async with get_core_session() as session:
        instances = await service.list_instances(
            session, _cipher(), provider, current_user().user_id
        )
    items = [RemoteInstanceRead.from_domain(i) for i in instances]
    return _json(InstanceList(items=items, total=len(items)))


@blueprint.post("/<providerId>/instances/<instanceId>/start")
@require_login
async def start_instance(providerId: str, instanceId: str) -> Response:
    provider = _registry().get(providerId)
    async with get_core_session() as session:
        instance = await service.start_instance(
            session, _cipher(), provider, current_user().user_id, instanceId
        )
    return _json(RemoteInstanceRead.from_domain(instance))


@blueprint.post("/<providerId>/instances/<instanceId>/stop")
@require_login
async def stop_instance(providerId: str, instanceId: str) -> Response:
    provider = _registry().get(providerId)
    async with get_core_session() as session:
        await service.stop_instance(
            session, _cipher(), provider, current_user().user_id, instanceId
        )
    return Response(status=204)

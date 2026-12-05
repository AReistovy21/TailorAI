"""HTTP routes of model provider instances."""

from flask import Blueprint, Response, current_app, jsonify, request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.auth.guard import current_user, require_login
from app.core.errors import ServiceUnavailableError
from app.core.hf_token.crypto import TokenCipher
from app.core.schemas import parse
from app.db.core import get_core_session
from app.lab.model_providers import service
from app.lab.model_providers.models import ModelProvider
from app.lab.model_providers.probe import Probe
from app.lab.model_providers.schemas import (
    ModelProviderCreate,
    ModelProviderList,
    ModelProviderRead,
    ModelProviderUpdate,
)

blueprint = Blueprint(
    "lab_model_providers", __name__, url_prefix="/api/lab/model-providers"
)


def _maker() -> async_sessionmaker[AsyncSession]:
    maker: async_sessionmaker[AsyncSession] | None = current_app.extensions.get(
        "lab_sessionmaker"
    )
    if maker is None:
        raise ServiceUnavailableError(
            "lab_database_unavailable", "The Lab database is not configured."
        )
    return maker


def _cipher() -> TokenCipher | None:
    cipher: TokenCipher | None = current_app.extensions["hf_token_cipher"]
    return cipher


def _read(row: ModelProvider, has_secret: bool) -> ModelProviderRead:
    return ModelProviderRead(
        id=row.id,
        driver=row.driver,
        label=row.label,
        base_url=row.base_url,
        enabled=row.enabled,
        has_secret=has_secret,
        models=list(row.models),
        status=row.status,
        checked_at=row.checked_at,
        created_at=row.created_at,
    )


def _json(body: ModelProviderRead | ModelProviderList, status: int = 200) -> Response:
    response = jsonify(body.model_dump(by_alias=True, mode="json"))
    response.status_code = status
    response.headers["Cache-Control"] = "no-store"
    return response


@blueprint.get("")
@require_login
async def list_providers() -> Response:
    async with _maker()() as lab, get_core_session() as core:
        rows, total = await service.list_providers(
            lab, core, _cipher(), current_user().user_id
        )
    return _json(ModelProviderList(items=[_read(r, s) for r, s in rows], total=total))


@blueprint.post("")
@require_login
async def create_provider() -> Response:
    data = parse(ModelProviderCreate, request.get_json(silent=True), "body")
    async with _maker()() as lab, get_core_session() as core:
        row, secret = await service.create_provider(
            lab, core, _cipher(), current_user().user_id, data
        )
        return _json(_read(row, secret), 201)


@blueprint.patch("/<providerId>")
@require_login
async def update_provider(providerId: str) -> Response:  # noqa: N803  # matches the contract
    data = parse(ModelProviderUpdate, request.get_json(silent=True), "body")
    async with _maker()() as lab, get_core_session() as core:
        row, secret = await service.update_provider(
            lab,
            core,
            _cipher(),
            current_user().user_id,
            providerId,
            data.model_dump(exclude_unset=True),
        )
        return _json(_read(row, secret))


@blueprint.delete("/<providerId>")
@require_login
async def delete_provider(providerId: str) -> Response:  # noqa: N803  # matches the contract
    async with _maker()() as lab, get_core_session() as core:
        await service.delete_provider(lab, core, current_user().user_id, providerId)
    return Response(status=204)


@blueprint.post("/<providerId>/refresh")
@require_login
async def refresh_provider(providerId: str) -> Response:  # noqa: N803  # matches the contract
    probe: Probe = current_app.extensions["model_provider_probe"]
    async with _maker()() as lab, get_core_session() as core:
        row, secret = await service.refresh_provider(
            lab,
            core,
            _cipher(),
            probe,
            current_app.extensions["session_store"],
            current_user().user_id,
            providerId,
        )
        return _json(_read(row, secret))

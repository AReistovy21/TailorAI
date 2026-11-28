"""HTTP routes of inference profiles."""

from flask import Blueprint, Response, current_app, jsonify, request
from pydantic import ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.auth.guard import current_user, require_login
from app.core.errors import ServiceUnavailableError
from app.core.schemas import ApiModel, parse, parse_query, parse_uuid
from app.lab.engines.registry import EngineRegistry
from app.lab.inference_profiles import service
from app.lab.inference_profiles.models import InferenceProfile
from app.lab.inference_profiles.schemas import (
    InferenceProfileCreate,
    InferenceProfileList,
    InferenceProfileRead,
    InferenceProfileUpdate,
)

blueprint = Blueprint("lab_inference_profiles", __name__, url_prefix="/api/lab")


class _Page(ApiModel):
    model_config = ConfigDict(extra="ignore")

    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


def _maker() -> async_sessionmaker[AsyncSession]:
    maker: async_sessionmaker[AsyncSession] | None = current_app.extensions.get(
        "lab_sessionmaker"
    )
    if maker is None:
        raise ServiceUnavailableError(
            "lab_database_unavailable", "The Lab database is not configured."
        )
    return maker


def _engines() -> EngineRegistry:
    engines: EngineRegistry = current_app.extensions["lab_engines"]
    return engines


def _json(profile: InferenceProfile) -> Response:
    body = InferenceProfileRead.model_validate(profile)
    return jsonify(body.model_dump(by_alias=True, mode="json"))


@blueprint.get("/inference-profiles")
@require_login
async def list_profiles() -> Response:
    page = parse_query(_Page, request.args)
    async with _maker()() as session:
        rows, total = await service.list_profiles(
            session, current_user().user_id, page.limit, page.offset
        )
    body = InferenceProfileList(
        items=[InferenceProfileRead.model_validate(r) for r in rows], total=total
    )
    return jsonify(body.model_dump(by_alias=True, mode="json"))


@blueprint.post("/inference-profiles")
@require_login
async def create_profile() -> tuple[Response, int]:
    data = parse(InferenceProfileCreate, request.get_json(silent=True), "body")
    async with _maker()() as session:
        profile = await service.create_profile(
            session, _engines(), current_user().user_id, data
        )
        return _json(profile), 201


@blueprint.get("/inference-profiles/<profileId>")
@require_login
async def get_profile(profileId: str) -> Response:  # noqa: N803  # matches the contract
    async with _maker()() as session:
        profile = await service.get_profile(
            session, current_user().user_id, parse_uuid(profileId, "profileId")
        )
        return _json(profile)


@blueprint.patch("/inference-profiles/<profileId>")
@require_login
async def update_profile(profileId: str) -> Response:  # noqa: N803  # matches the contract
    data = parse(InferenceProfileUpdate, request.get_json(silent=True), "body")
    async with _maker()() as session:
        profile = await service.update_profile(
            session,
            _engines(),
            current_user().user_id,
            parse_uuid(profileId, "profileId"),
            data.model_dump(exclude_unset=True),
        )
        return _json(profile)


@blueprint.delete("/inference-profiles/<profileId>")
@require_login
async def delete_profile(profileId: str) -> tuple[str, int]:  # noqa: N803  # matches the contract
    async with _maker()() as session:
        await service.delete_profile(
            session, current_user().user_id, parse_uuid(profileId, "profileId")
        )
    return "", 204

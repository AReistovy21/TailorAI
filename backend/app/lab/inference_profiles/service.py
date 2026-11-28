"""Saved inference profiles of one user, checked against the engine capabilities."""

from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError, UnprocessableError
from app.lab.engines.registry import EngineRegistry
from app.lab.inference_profiles.models import InferenceProfile
from app.lab.inference_profiles.schemas import InferenceProfileCreate
from app.lab.quantization.wiring import engine_capabilities
from app.lab.recipes.runtime import RuntimeOptions, check_engine_options


def _check(engines: EngineRegistry, values: dict[str, Any]) -> None:
    caps = engine_capabilities(engines, values["engine"])
    options = RuntimeOptions(
        kv_cache_type=values["kv_cache_type"], cuda_graphs=values["cuda_graphs"]
    )
    validity = check_engine_options(options, caps)
    if not validity.valid:
        raise UnprocessableError("profile_invalid", " ".join(validity.reasons))


async def _save(session: AsyncSession) -> None:
    try:
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        raise ConflictError(
            "profile_name_taken", "You already have a profile with this name."
        ) from error


async def create_profile(
    session: AsyncSession,
    engines: EngineRegistry,
    owner_id: UUID,
    data: InferenceProfileCreate,
) -> InferenceProfile:
    values = data.model_dump()
    _check(engines, values)
    profile = InferenceProfile(owner_id=owner_id, **values)
    session.add(profile)
    await _save(session)
    await session.refresh(profile)
    return profile


async def get_profile(
    session: AsyncSession, owner_id: UUID, profile_id: UUID
) -> InferenceProfile:
    profile = await session.scalar(
        select(InferenceProfile).where(
            InferenceProfile.id == profile_id, InferenceProfile.owner_id == owner_id
        )
    )
    if profile is None:
        raise NotFoundError("profile_not_found", "Inference profile not found.")
    return profile


async def list_profiles(
    session: AsyncSession, owner_id: UUID, limit: int, offset: int
) -> tuple[list[InferenceProfile], int]:
    total = await session.scalar(
        select(func.count())
        .select_from(InferenceProfile)
        .where(InferenceProfile.owner_id == owner_id)
    )
    rows = await session.scalars(
        select(InferenceProfile)
        .where(InferenceProfile.owner_id == owner_id)
        .order_by(InferenceProfile.created_at.desc(), InferenceProfile.id)
        .limit(limit)
        .offset(offset)
    )
    return list(rows), total or 0


async def update_profile(
    session: AsyncSession,
    engines: EngineRegistry,
    owner_id: UUID,
    profile_id: UUID,
    changes: dict[str, Any],
) -> InferenceProfile:
    profile = await get_profile(session, owner_id, profile_id)
    merged = {
        field: changes.get(field, getattr(profile, field))
        for field in ("engine", "kv_cache_type", "cuda_graphs")
    }
    _check(engines, merged)
    for field, value in changes.items():
        setattr(profile, field, value)
    await _save(session)
    await session.refresh(profile)
    return profile


async def delete_profile(
    session: AsyncSession, owner_id: UUID, profile_id: UUID
) -> None:
    await session.delete(await get_profile(session, owner_id, profile_id))
    await session.commit()

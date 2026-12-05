"""Model provider instances of one user; the key is kept by the Core credentials."""

import asyncio
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth.stores import AttemptCounter
from app.core.errors import (
    ConflictError,
    NotFoundError,
    TooManyRequestsError,
    UnprocessableError,
)
from app.core.hf_token.crypto import TokenCipher
from app.core.provider_credentials import service as credentials
from app.lab.engines.adapters.api_chat.endpoint import (
    ApiEndpointError,
    validate_api_base_url,
)
from app.lab.model_providers.drivers import DRIVER_URLS
from app.lab.model_providers.models import ModelProvider
from app.lab.model_providers.probe import Probe
from app.lab.model_providers.schemas import ModelProviderCreate

MAX_PROVIDERS = 20
KEY_FIELD = "apiKey"
MAX_REFRESHES = 10
REFRESH_WINDOW_SECONDS = 15 * 60


def _check_url(url: str) -> str:
    try:
        return validate_api_base_url(url)
    except ApiEndpointError as error:
        raise UnprocessableError("invalid_base_url", str(error)) from error


async def _has_secret_ids(
    core: AsyncSession, cipher: TokenCipher | None, owner_id: UUID
) -> set[str]:
    return await credentials.connected_ids(core, cipher, owner_id)


async def get_provider(
    lab: AsyncSession, owner_id: UUID, provider_id: str
) -> ModelProvider:
    row = await lab.scalar(
        select(ModelProvider).where(
            ModelProvider.id == provider_id, ModelProvider.owner_id == owner_id
        )
    )
    if row is None:
        raise NotFoundError("model_provider_not_found", "Model provider not found.")
    return row


async def list_providers(
    lab: AsyncSession, core: AsyncSession, cipher: TokenCipher | None, owner_id: UUID
) -> tuple[list[tuple[ModelProvider, bool]], int]:
    rows = list(
        await lab.scalars(
            select(ModelProvider)
            .where(ModelProvider.owner_id == owner_id)
            .order_by(ModelProvider.created_at.desc(), ModelProvider.id)
        )
    )
    with_key = await _has_secret_ids(core, cipher, owner_id)
    return [(r, r.id in with_key) for r in rows], len(rows)


async def create_provider(
    lab: AsyncSession,
    core: AsyncSession,
    cipher: TokenCipher | None,
    owner_id: UUID,
    data: ModelProviderCreate,
) -> tuple[ModelProvider, bool]:
    if data.api_key is not None:
        credentials.require_cipher(cipher)
    base_url = DRIVER_URLS[data.driver] or _check_url(data.base_url or "")
    # One lock per user serializes count + insert, so two requests cannot pass 20.
    await lab.execute(
        text("SELECT pg_advisory_xact_lock(hashtext(:owner))"), {"owner": str(owner_id)}
    )
    count = await lab.scalar(
        select(func.count())
        .select_from(ModelProvider)
        .where(ModelProvider.owner_id == owner_id)
    )
    if (count or 0) >= MAX_PROVIDERS:
        raise ConflictError(
            "too_many_providers", f"At most {MAX_PROVIDERS} providers per user."
        )
    row = ModelProvider(
        owner_id=owner_id,
        driver=data.driver,
        label=data.label,
        base_url=base_url,
        models=data.models,
    )
    lab.add(row)
    await lab.flush()
    provider_id = row.id
    await lab.commit()
    if data.api_key is not None and cipher is not None:
        try:
            await credentials.save(
                core, cipher, owner_id, provider_id, {KEY_FIELD: data.api_key}
            )
        except BaseException:
            # No instance without the key the user gave: undo, then report.
            await lab.delete(await get_provider(lab, owner_id, provider_id))
            await lab.commit()
            raise
    await lab.refresh(row)
    return row, data.api_key is not None


async def update_provider(
    lab: AsyncSession,
    core: AsyncSession,
    cipher: TokenCipher | None,
    owner_id: UUID,
    provider_id: str,
    changes: dict[str, Any],
) -> tuple[ModelProvider, bool]:
    row = await get_provider(lab, owner_id, provider_id)
    api_key = changes.pop("api_key", None)
    if api_key is not None:
        credentials.require_cipher(cipher)
    if "base_url" in changes:
        if DRIVER_URLS[row.driver] is not None:
            raise UnprocessableError(
                "invalid_base_url", "Only custom providers have their own address."
            )
        changes["base_url"] = _check_url(changes["base_url"])
        # The old key was given for the old address: never keep it for another one.
        await credentials.delete_credentials(core, owner_id, provider_id)
    if api_key is not None or "base_url" in changes:
        row.status, row.checked_at = "unknown", None
    for field, value in changes.items():
        setattr(row, field, value)
    await lab.commit()
    if api_key is not None and cipher is not None:
        await credentials.save(
            core, cipher, owner_id, provider_id, {KEY_FIELD: api_key}
        )
    await lab.refresh(row)
    return row, provider_id in await _has_secret_ids(core, cipher, owner_id)


async def delete_provider(
    lab: AsyncSession, core: AsyncSession, owner_id: UUID, provider_id: str
) -> None:
    row = await get_provider(lab, owner_id, provider_id)
    # Key first: if it fails the instance stays and the user can retry.
    await credentials.delete_credentials(core, owner_id, provider_id)
    await lab.delete(row)
    await lab.commit()


def _reserve_refresh(counter: AttemptCounter, owner_id: UUID, provider_id: str) -> None:
    """Each refresh calls the provider, so a user cannot hammer it."""
    key = f"model_provider_refresh:{owner_id}:{provider_id}"
    if counter.incr(key, REFRESH_WINDOW_SECONDS) > MAX_REFRESHES:
        raise TooManyRequestsError(
            "too_many_attempts",
            "Too many attempts, try again later",
            retry_after=max(counter.ttl(key), 1),
        )


async def refresh_provider(
    lab: AsyncSession,
    core: AsyncSession,
    cipher: TokenCipher | None,
    probe: Probe,
    counter: AttemptCounter,
    owner_id: UUID,
    provider_id: str,
) -> tuple[ModelProvider, bool]:
    row = await get_provider(lab, owner_id, provider_id)
    _reserve_refresh(counter, owner_id, provider_id)
    driver, base_url, seen = row.driver, row.base_url, row.updated_at
    saved = await credentials.get(core, cipher, owner_id, provider_id)
    key = (saved or {}).get(KEY_FIELD)
    await lab.rollback()  # no transaction open while the provider answers
    status = (
        await asyncio.to_thread(probe, driver, base_url, key)
        if key
        else "not_authenticated"
    )
    # Only if nobody changed the instance meanwhile (a new key or address resets it).
    await lab.execute(
        update(ModelProvider)
        .where(
            ModelProvider.id == provider_id,
            ModelProvider.owner_id == owner_id,
            ModelProvider.updated_at == seen,
        )
        .values(status=status, checked_at=datetime.now(UTC))
    )
    await lab.commit()
    lab.expire_all()
    return await get_provider(lab, owner_id, provider_id), bool(key)

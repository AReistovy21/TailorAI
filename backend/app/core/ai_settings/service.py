"""A user's tutor model: provider API keys and the chosen provider and model.

Everything is stored in `provider_credentials` (encrypted); the choice sits in a
row named `ai_prefs`, so no table of its own.
"""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.ai_settings.schemas import PROVIDERS, AiProvider, AiSettingsRead
from app.core.crypto import TokenCipher
from app.core.errors import ConflictError, NotFoundError
from app.core.provider_credentials import service as credentials

PREFS_ID = "ai_prefs"  # shortcut: one more credentials row, a table when prefs grow


async def read_settings(
    session: AsyncSession, cipher: TokenCipher | None, user_id: uuid.UUID
) -> AiSettingsRead:
    ids = await credentials.connected_ids(session, cipher, user_id)
    configured = [p for p in PROVIDERS if p in ids]
    prefs = await credentials.get(session, cipher, user_id, PREFS_ID) or {}
    provider = prefs.get("provider")
    if provider not in configured:  # key removed or server key changed
        return AiSettingsRead(configured=configured, provider=None, model=None)
    return AiSettingsRead(
        configured=configured, provider=provider, model=prefs.get("model")
    )


async def save_key(
    session: AsyncSession,
    cipher: TokenCipher,
    user_id: uuid.UUID,
    provider: AiProvider,
    api_key: str,
) -> None:
    await credentials.save(session, cipher, user_id, provider, {"apiKey": api_key})


async def delete_key(
    session: AsyncSession,
    cipher: TokenCipher | None,
    user_id: uuid.UUID,
    provider: AiProvider,
) -> None:
    if not await credentials.exists(session, user_id, provider):
        raise NotFoundError("ai_key_not_found", "No key saved for this provider")
    await credentials.delete_credentials(session, user_id, provider)
    prefs = await credentials.get(session, cipher, user_id, PREFS_ID) or {}
    if prefs.get("provider") == provider:
        await credentials.delete_credentials(session, user_id, PREFS_ID)


async def save_preference(
    session: AsyncSession,
    cipher: TokenCipher,
    user_id: uuid.UUID,
    provider: AiProvider,
    model: str,
) -> None:
    if provider not in await credentials.connected_ids(session, cipher, user_id):
        raise ConflictError(
            "ai_provider_not_configured", "Save a key for this provider first"
        )
    await credentials.save(
        session, cipher, user_id, PREFS_ID, {"provider": provider, "model": model}
    )


async def get_api_key(
    session: AsyncSession,
    cipher: TokenCipher | None,
    user_id: uuid.UUID,
    provider: AiProvider,
) -> str | None:
    """The plain key, for the tutor's model client only; never put it in a response."""
    saved = await credentials.get(session, cipher, user_id, provider)
    return saved.get("apiKey") if saved else None

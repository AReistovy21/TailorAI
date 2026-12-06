"""Save, read and remove a user's keys for a cloud provider."""

import json
import uuid
from collections.abc import Mapping

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ServiceUnavailableError
from app.core.hf_token.crypto import TokenCipher
from app.core.provider_credentials.models import ProviderCredentials


def require_cipher(cipher: TokenCipher | None) -> TokenCipher:
    """The server key for secrets at rest; without it nothing can be saved."""
    if cipher is None:
        raise ServiceUnavailableError(
            "credentials_unavailable", "Saving keys is not configured on this server"
        )
    return cipher


async def save(
    session: AsyncSession,
    cipher: TokenCipher,
    user_id: uuid.UUID,
    provider_id: str,
    credentials: Mapping[str, str],
) -> None:
    ciphertext = cipher.encrypt(json.dumps(dict(credentials)))
    # One statement, so two first saves at once cannot collide on the primary key.
    insert_row = insert(ProviderCredentials).values(
        user_id=user_id, provider_id=provider_id, ciphertext=ciphertext
    )
    await session.execute(
        insert_row.on_conflict_do_update(
            index_elements=["user_id", "provider_id"],
            set_={"ciphertext": ciphertext, "updated_at": func.now()},
        )
    )
    await session.commit()


def _read(cipher: TokenCipher | None, ciphertext: str) -> dict[str, str] | None:
    plain = cipher.decrypt(ciphertext) if cipher else None
    if plain is None:
        return None
    data = json.loads(plain)
    return data if isinstance(data, dict) else None


async def get(
    session: AsyncSession,
    cipher: TokenCipher | None,
    user_id: uuid.UUID,
    provider_id: str,
) -> dict[str, str] | None:
    """The keys, or None when none are saved or the server key changed."""
    row = await session.get(ProviderCredentials, (user_id, provider_id))
    return None if row is None else _read(cipher, row.ciphertext)


async def exists(session: AsyncSession, user_id: uuid.UUID, provider_id: str) -> bool:
    """A row is saved, readable or not."""
    return await session.get(ProviderCredentials, (user_id, provider_id)) is not None


async def connected_ids(
    session: AsyncSession, cipher: TokenCipher | None, user_id: uuid.UUID
) -> set[str]:
    """Providers whose saved keys can be read, so the status never lies."""
    rows = await session.scalars(
        select(ProviderCredentials).where(ProviderCredentials.user_id == user_id)
    )
    return {r.provider_id for r in rows if _read(cipher, r.ciphertext) is not None}


async def delete_credentials(
    session: AsyncSession, user_id: uuid.UUID, provider_id: str
) -> None:
    await session.execute(
        delete(ProviderCredentials).where(
            ProviderCredentials.user_id == user_id,
            ProviderCredentials.provider_id == provider_id,
        )
    )
    await session.commit()

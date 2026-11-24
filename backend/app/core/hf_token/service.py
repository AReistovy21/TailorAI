"""Save, read and remove the user's Hugging Face token."""

import asyncio
import uuid
from collections.abc import Callable

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth.stores import AttemptCounter
from app.core.errors import TooManyRequestsError, UnprocessableError
from app.core.hf_token.crypto import TokenCipher
from app.core.hf_token.models import UserHfToken

MAX_SAVES = 10
SAVE_WINDOW_SECONDS = 15 * 60

# Returns False when the Hub rejects the token; raises when the Hub is unreachable.
type TokenValidator = Callable[[str], bool]


async def is_set(
    session: AsyncSession, cipher: TokenCipher | None, user_id: uuid.UUID
) -> bool:
    """True only when the saved token can be read, so the status never lies."""
    return await get_token(session, cipher, user_id) is not None


async def get_token(
    session: AsyncSession, cipher: TokenCipher | None, user_id: uuid.UUID
) -> str | None:
    row = await session.get(UserHfToken, user_id)
    if row is None or cipher is None:
        return None
    return cipher.decrypt(row.ciphertext)


async def save_token(
    session: AsyncSession,
    cipher: TokenCipher,
    validate: TokenValidator,
    user_id: uuid.UUID,
    token: str,
) -> None:
    if not await asyncio.to_thread(validate, token):
        raise UnprocessableError(
            "invalid_hf_token", "Hugging Face did not accept this token"
        )
    ciphertext = cipher.encrypt(token)
    row = await session.get(UserHfToken, user_id)
    if row is None:
        session.add(UserHfToken(user_id=user_id, ciphertext=ciphertext))
    else:
        row.ciphertext = ciphertext
    await session.commit()


async def delete_token(session: AsyncSession, user_id: uuid.UUID) -> None:
    await session.execute(delete(UserHfToken).where(UserHfToken.user_id == user_id))
    await session.commit()


def reserve_save(counter: AttemptCounter, user_id: uuid.UUID) -> None:
    """Count one save; each one calls the Hub, so a user cannot probe tokens freely."""
    key = f"hf_token_saves:{user_id}"
    if counter.incr(key, SAVE_WINDOW_SECONDS) > MAX_SAVES:
        raise TooManyRequestsError(
            "too_many_attempts",
            "Too many attempts, try again later",
            retry_after=max(counter.ttl(key), 1),
        )

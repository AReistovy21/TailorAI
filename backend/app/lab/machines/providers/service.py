"""Use cases of the cloud providers: connect with keys, list, start and stop."""

import asyncio
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth.stores import AttemptCounter
from app.core.errors import TooManyRequestsError, UnprocessableError
from app.core.hf_token.crypto import TokenCipher
from app.core.provider_credentials import service as credentials
from app.lab.machines.providers.errors import (
    CredentialsMissingError,
    InvalidProviderCredentialsError,
)
from app.lab.machines.providers.protocol import (
    Credentials,
    MachineProvider,
    ProviderMetadata,
    RemoteInstance,
)
from app.lab.machines.providers.registry import ProviderRegistry

MAX_SAVES = 10
SAVE_WINDOW_SECONDS = 15 * 60


async def list_providers(
    session: AsyncSession,
    cipher: TokenCipher | None,
    registry: ProviderRegistry,
    user_id: uuid.UUID,
) -> list[tuple[ProviderMetadata, bool]]:
    connected = await credentials.connected_ids(session, cipher, user_id)
    return [(p.metadata(), p.metadata().id in connected) for p in registry.all()]


def _reserve_save(
    counter: AttemptCounter, user_id: uuid.UUID, provider_id: str
) -> None:
    """Each save calls the provider, so a user cannot probe keys freely."""
    key = f"provider_saves:{user_id}:{provider_id}"
    if counter.incr(key, SAVE_WINDOW_SECONDS) > MAX_SAVES:
        raise TooManyRequestsError(
            "too_many_attempts",
            "Too many attempts, try again later",
            retry_after=max(counter.ttl(key), 1),
        )


async def connect(
    session: AsyncSession,
    cipher: TokenCipher | None,
    counter: AttemptCounter,
    provider: MachineProvider,
    user_id: uuid.UUID,
    creds: Credentials,
) -> ProviderMetadata:
    """Check the keys with the provider, then save them encrypted."""
    meta = provider.metadata()
    if set(creds) != set(meta.auth_fields):
        raise UnprocessableError(
            "invalid_credential_fields",
            f"Expected exactly these fields: {', '.join(meta.auth_fields)}",
        )
    saving = credentials.require_cipher(cipher)
    _reserve_save(counter, user_id, meta.id)
    status = await asyncio.to_thread(provider.validate_credentials, creds)
    if not status.is_valid:
        raise InvalidProviderCredentialsError()
    await credentials.save(session, saving, user_id, meta.id, creds)
    return meta


async def disconnect(
    session: AsyncSession, user_id: uuid.UUID, provider_id: str
) -> None:
    await credentials.delete_credentials(session, user_id, provider_id)


async def _keys(
    session: AsyncSession,
    cipher: TokenCipher | None,
    user_id: uuid.UUID,
    provider_id: str,
) -> dict[str, str]:
    keys = await credentials.get(session, cipher, user_id, provider_id)
    if keys is None:
        raise CredentialsMissingError()
    return keys


async def list_instances(
    session: AsyncSession,
    cipher: TokenCipher | None,
    provider: MachineProvider,
    user_id: uuid.UUID,
) -> list[RemoteInstance]:
    keys = await _keys(session, cipher, user_id, provider.metadata().id)
    return await asyncio.to_thread(provider.list_instances, keys)


async def start_instance(
    session: AsyncSession,
    cipher: TokenCipher | None,
    provider: MachineProvider,
    user_id: uuid.UUID,
    instance_id: str,
) -> RemoteInstance:
    keys = await _keys(session, cipher, user_id, provider.metadata().id)
    return await asyncio.to_thread(provider.start_instance, keys, instance_id)


async def stop_instance(
    session: AsyncSession,
    cipher: TokenCipher | None,
    provider: MachineProvider,
    user_id: uuid.UUID,
    instance_id: str,
) -> None:
    keys = await _keys(session, cipher, user_id, provider.metadata().id)
    await asyncio.to_thread(provider.stop_instance, keys, instance_id)

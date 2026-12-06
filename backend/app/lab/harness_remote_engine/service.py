"""Save, read and remove a user's RunPod engine; the Core credentials keep it encrypted.

The base URL is always built here from a checked pod id and port, never taken from
the client, so the server only ever calls `https://<pod>-<port>.proxy.runpod.net`.
"""

import asyncio
import re
import uuid
from collections.abc import Callable

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth.stores import AttemptCounter
from app.core.errors import (
    ConflictError,
    ServiceUnavailableError,
    TooManyRequestsError,
    UnprocessableError,
)
from app.core.hf_token.crypto import TokenCipher
from app.core.provider_credentials import service as credentials
from app.lab.harness.service import Engine
from app.lab.harness_remote_engine.client import (
    RemoteEngineKeyRejectedError,
    RemoteEngineUnreachableError,
)
from app.lab.harness_remote_engine.schemas import (
    POD_ID_PATTERN,
    RemoteEngineRead,
    RemoteEngineSave,
)

PROVIDER_ID = "runpod_endpoint"
_POD_ID = re.compile(POD_ID_PATTERN)
# Each save calls the pod: as the provider credentials, a user cannot probe freely.
MAX_SAVES = 10
SAVE_WINDOW_SECONDS = 15 * 60

ListModels = Callable[[str, str | None], list[str]]


def build_base_url(pod_id: str, port: int) -> str:
    # fullmatch, so "abc\n" never passes as "$" alone would let it
    if not _POD_ID.fullmatch(pod_id) or not 1 <= port <= 65535:
        raise ValueError("invalid pod id or port")
    return f"https://{pod_id}-{port}.proxy.runpod.net/v1"


def _read(saved: dict[str, str] | None) -> RemoteEngineRead:
    if saved is None:
        return RemoteEngineRead(configured=False)
    port = int(saved["port"])
    return RemoteEngineRead(
        configured=True,
        pod_id=saved["podId"],
        port=port,
        model=saved["model"],
        base_url=build_base_url(saved["podId"], port),
        has_api_key="apiKey" in saved,
    )


def _reserve_save(counter: AttemptCounter, user_id: uuid.UUID) -> None:
    key = f"remote_engine_saves:{user_id}"
    if counter.incr(key, SAVE_WINDOW_SECONDS) > MAX_SAVES:
        raise TooManyRequestsError(
            "too_many_attempts",
            "Too many attempts, try again later",
            retry_after=max(counter.ttl(key), 1),
        )


async def get_status(
    session: AsyncSession, cipher: TokenCipher | None, user_id: uuid.UUID
) -> RemoteEngineRead:
    return _read(await credentials.get(session, cipher, user_id, PROVIDER_ID))


async def save(
    session: AsyncSession,
    cipher: TokenCipher | None,
    counter: AttemptCounter,
    list_models: ListModels,
    user_id: uuid.UUID,
    data: RemoteEngineSave,
) -> RemoteEngineRead:
    """Check that the engine answers and serves the model, then store it."""
    saving = credentials.require_cipher(cipher)
    _reserve_save(counter, user_id)
    base_url = build_base_url(data.pod_id, data.port)
    try:
        served = await asyncio.to_thread(list_models, base_url, data.api_key)
    except RemoteEngineKeyRejectedError:
        raise UnprocessableError(
            "remote_engine_key_rejected", "The engine did not accept the API key."
        ) from None
    except RemoteEngineUnreachableError:
        raise ServiceUnavailableError(
            "remote_engine_unreachable",
            "The engine did not answer GET /v1/models on that pod and port.",
        ) from None
    if data.model not in served:
        raise UnprocessableError(
            "remote_engine_model_not_found", "The engine does not serve that model."
        )
    saved = {"podId": data.pod_id, "port": str(data.port), "model": data.model}
    if data.api_key is not None:
        saved["apiKey"] = data.api_key
    await credentials.save(session, saving, user_id, PROVIDER_ID, saved)
    return _read(saved)


async def delete(session: AsyncSession, user_id: uuid.UUID) -> None:
    await credentials.delete_credentials(session, user_id, PROVIDER_ID)


async def load_engine(
    session: AsyncSession, cipher: TokenCipher | None, user_id: uuid.UUID
) -> Engine | None:
    """What pi needs to use the saved engine, key included; None when none is saved.

    A saved engine that cannot be read raises: never a silent fallback to local.
    """
    saved = await credentials.get(session, cipher, user_id, PROVIDER_ID)
    if saved is None:
        if await credentials.exists(session, user_id, PROVIDER_ID):
            raise ConflictError(
                "remote_engine_unavailable",
                "The saved remote engine cannot be read: save it again.",
            )
        return None
    base_url = build_base_url(saved["podId"], int(saved["port"]))
    return Engine(base_url, saved["model"], saved.get("apiKey"))

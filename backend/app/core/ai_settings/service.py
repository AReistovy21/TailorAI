"""A user's tutor model: provider API keys and the chosen provider and model.

Everything is stored in `provider_credentials` (encrypted); the choice sits in a
row named `ai_prefs`, so no table of its own.
"""

import uuid
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.core import agy_cli, bedrock
from app.core.ai_settings.schemas import (
    KEYLESS_PROVIDERS,
    PROVIDERS,
    AiProvider,
    AiSettingsRead,
)
from app.core.cli_accounts import CLI_PROVIDERS, CliAccounts
from app.core.crypto import TokenCipher
from app.core.errors import ConflictError, NotFoundError, UnprocessableError
from app.core.provider_credentials import service as credentials
from app.core.provider_credentials.service import require_cipher

PREFS_ID = "ai_prefs"  # shortcut: one more credentials row, a table when prefs grow


def _cli_ready(provider: AiProvider, cli_mode: bool) -> bool:
    """`cli_mode` is the owner's switch for local CLIs; agy must also be installed."""
    if provider == "bedrock":
        return bedrock.is_available()
    return cli_mode and (provider != "agy_gemini" or agy_cli.is_available())


async def _configured(
    session: AsyncSession,
    cipher: TokenCipher | None,
    user_id: uuid.UUID,
    claude_code: bool,
    cli: CliAccounts | None = None,
) -> list[AiProvider]:
    """`cli` (per-user mode): a CLI provider also needs this user's own login."""
    ids = await credentials.connected_ids(session, cipher, user_id)
    ready: list[AiProvider] = []
    for p in PROVIDERS:
        if p not in KEYLESS_PROVIDERS:
            ok = p in ids
        else:
            ok = _cli_ready(p, claude_code)
            if ok and cli and p in CLI_PROVIDERS:
                ok = await cli.connected(user_id, p)
        if ok:
            ready.append(p)
    return ready


async def _require_connected(
    cli: CliAccounts | None, user_id: uuid.UUID, provider: AiProvider
) -> None:
    if cli and provider in CLI_PROVIDERS and not await cli.connected(user_id, provider):
        raise ConflictError(
            "cli_not_connected", "Connect your own login for this provider first"
        )


async def read_settings(
    session: AsyncSession,
    cipher: TokenCipher | None,
    user_id: uuid.UUID,
    claude_code: bool = False,
    cli: CliAccounts | None = None,
) -> AiSettingsRead:
    configured = await _configured(session, cipher, user_id, claude_code, cli)
    prefs = await credentials.get(session, cipher, user_id, PREFS_ID) or {}
    main = next((p for p in configured if p == prefs.get("provider")), None)
    ocr = next((p for p in configured if p == prefs.get("ocrProvider")), None)
    return AiSettingsRead(
        configured=configured,
        provider=main,
        model=prefs.get("model") if main else None,
        ocr_provider=ocr,
        ocr_model=prefs.get("ocrModel") if ocr else None,
    )


@dataclass(frozen=True)
class ResolvedAi:
    provider: AiProvider
    model: str
    key: str | None  # None for the keyless provider


async def _resolve(
    session: AsyncSession,
    cipher: TokenCipher | None,
    user_id: uuid.UUID,
    provider: AiProvider | None,
    model: str | None,
) -> ResolvedAi | None:
    if not (provider and model):
        return None
    if provider in KEYLESS_PROVIDERS:
        return ResolvedAi(provider, model, None)
    key = await get_api_key(session, cipher, user_id, provider)
    return ResolvedAi(provider, model, key) if key else None


async def resolve_ai(
    session: AsyncSession,
    cipher: TokenCipher | None,
    user_id: uuid.UUID,
    claude_code: bool,
    cli: CliAccounts | None = None,
) -> ResolvedAi:
    """The user's chosen provider, model and key, or 409 `ai_not_configured`."""
    prefs = await read_settings(session, cipher, user_id, claude_code, cli)
    found = await _resolve(session, cipher, user_id, prefs.provider, prefs.model)
    if found is None:
        raise ConflictError(
            "ai_not_configured", "Choose a provider, a model and save its key first"
        )
    return found


async def resolve_choice(
    session: AsyncSession,
    cipher: TokenCipher | None,
    user_id: uuid.UUID,
    claude_code: bool,
    provider: AiProvider,
    model: str,
    cli: CliAccounts | None = None,
) -> ResolvedAi:
    """A one-off provider and model, with the rules of the saved preference."""
    await _require_connected(cli, user_id, provider)
    if provider in await _configured(session, cipher, user_id, claude_code, cli):
        found = await _resolve(session, cipher, user_id, provider, model)
        if found:
            return found
    raise ConflictError(
        "ai_provider_not_configured", "This provider has no key or is not available"
    )


async def resolve_ocr(
    session: AsyncSession,
    cipher: TokenCipher | None,
    user_id: uuid.UUID,
    claude_code: bool,
    cli: CliAccounts | None = None,
) -> ResolvedAi | None:
    """The OCR preference, else the main one; None when neither is usable."""
    prefs = await read_settings(session, cipher, user_id, claude_code, cli)
    if prefs.ocr_provider:
        return await _resolve(
            session, cipher, user_id, prefs.ocr_provider, prefs.ocr_model
        )
    return await _resolve(session, cipher, user_id, prefs.provider, prefs.model)


async def save_key(
    session: AsyncSession,
    cipher: TokenCipher,
    user_id: uuid.UUID,
    provider: AiProvider,
    api_key: str,
) -> None:
    if provider in KEYLESS_PROVIDERS:
        raise UnprocessableError(
            "ai_provider_has_no_key", "This provider uses your own CLI login"
        )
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
    kept = dict(prefs)
    for name in ("provider", "ocrProvider"):
        if prefs.get(name) == provider:
            kept.pop(name)
            kept.pop("model" if name == "provider" else "ocrModel", None)
    if kept == prefs:
        return
    if kept:
        await credentials.save(session, require_cipher(cipher), user_id, PREFS_ID, kept)
    else:
        await credentials.delete_credentials(session, user_id, PREFS_ID)


async def save_preference(
    session: AsyncSession,
    cipher: TokenCipher,
    user_id: uuid.UUID,
    provider: AiProvider,
    model: str,
    claude_code: bool,
    ocr: bool = False,
    cli: CliAccounts | None = None,
) -> None:
    """Save the main choice, or the OCR one; the other part stays as it was."""
    await _require_connected(cli, user_id, provider)
    if provider not in await _configured(session, cipher, user_id, claude_code, cli):
        raise ConflictError(
            "ai_provider_not_configured", "Save a key for this provider first"
        )
    prefs = await credentials.get(session, cipher, user_id, PREFS_ID) or {}
    names = ("ocrProvider", "ocrModel") if ocr else ("provider", "model")
    prefs |= {names[0]: provider, names[1]: model}
    await credentials.save(session, cipher, user_id, PREFS_ID, prefs)


async def get_api_key(
    session: AsyncSession,
    cipher: TokenCipher | None,
    user_id: uuid.UUID,
    provider: AiProvider,
) -> str | None:
    """The plain key, for the tutor's model client only; never put it in a response."""
    saved = await credentials.get(session, cipher, user_id, provider)
    return saved.get("apiKey") if saved else None

"""What the AI routes need from the app: who is asking and whether the CLI is on."""

from collections.abc import Callable

from flask import current_app
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.ai_settings import service
from app.core.ai_settings.schemas import AiProvider
from app.core.auth.guard import current_user
from app.core.crypto import TokenCipher


def _args() -> tuple[TokenCipher | None, bool]:
    cipher: TokenCipher | None = current_app.extensions["credentials_cipher"]
    available: Callable[[], bool] = current_app.extensions["claude_code_available"]
    return cipher, available()


async def user_ai(session: AsyncSession) -> service.ResolvedAi:
    cipher, claude_code = _args()
    return await service.resolve_ai(
        session, cipher, current_user().user_id, claude_code
    )


async def user_ai_choice(
    session: AsyncSession, provider: AiProvider, model: str
) -> service.ResolvedAi:
    cipher, claude_code = _args()
    return await service.resolve_choice(
        session, cipher, current_user().user_id, claude_code, provider, model
    )


async def user_ocr_ai(session: AsyncSession) -> service.ResolvedAi | None:
    cipher, claude_code = _args()
    return await service.resolve_ocr(
        session, cipher, current_user().user_id, claude_code
    )

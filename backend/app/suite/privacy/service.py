"""Authentication log retention and GDPR data subject operations."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import CursorResult, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError
from app.core.sessions import SessionStore, revoke_user_sessions
from app.suite.api_keys.models import ApiKey
from app.suite.api_keys.schemas import ApiKeyRead
from app.suite.privacy.models import AuthLog
from app.suite.roles.catalogue import ADMIN_ROLE
from app.suite.roles.models import Role
from app.suite.users.models import User
from app.suite.users.schemas import UserRead
from app.suite.users.service import get_active_user_with_access

DEFAULT_RETENTION_DAYS = 90


async def record_auth_event(
    session: AsyncSession,
    *,
    event: str,
    email: str,
    ip_address: str,
    user_id: uuid.UUID | None = None,
) -> None:
    """Persist an authentication audit log entry."""
    session.add(
        AuthLog(
            user_id=user_id,
            email=email.strip().lower(),
            event=event,
            ip_address=ip_address,
        )
    )
    await session.commit()


async def list_auth_logs(
    session: AsyncSession, limit: int, offset: int
) -> tuple[list[AuthLog], int]:
    """Return a page of authentication logs ordered newest-first."""
    total = await session.scalar(select(func.count()).select_from(AuthLog)) or 0
    rows = list(
        await session.scalars(
            select(AuthLog)
            .order_by(AuthLog.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
    )
    return rows, total


async def purge_expired_auth_logs(
    session: AsyncSession, retention_days: int = DEFAULT_RETENTION_DAYS
) -> int:
    """Delete authentication logs older than `retention_days`."""
    cutoff = datetime.now(UTC) - timedelta(days=retention_days)
    result = await session.execute(delete(AuthLog).where(AuthLog.created_at < cutoff))
    await session.commit()
    return int(result.rowcount or 0) if isinstance(result, CursorResult) else 0


async def export_user_data(
    session: AsyncSession, user_id: uuid.UUID
) -> tuple[User, list[ApiKeyRead], list[AuthLog]]:
    """Collect all personal data stored in Suite for `user_id`."""
    user = await get_active_user_with_access(session, user_id)
    if user is None:
        raise NotFoundError("user_not_found", "User not found")
    keys = [
        ApiKeyRead.model_validate(row)
        for row in await session.scalars(
            select(ApiKey)
            .where(ApiKey.user_id == user_id)
            .order_by(ApiKey.created_at.desc())
        )
    ]
    logs = list(
        await session.scalars(
            select(AuthLog)
            .where(AuthLog.user_id == user_id)
            .order_by(AuthLog.created_at.desc())
            .limit(200)
        )
    )
    return user, keys, logs


def build_export_payload(
    user: User, keys: list[ApiKeyRead], logs: list[AuthLog]
) -> dict[str, object]:
    """Serialize exported data into camelCase dict via DataExportRead."""
    from app.suite.privacy.schemas import AuthLogRead, DataExportRead

    payload = DataExportRead(
        exported_at=datetime.now(UTC),
        account=UserRead.from_user(user),
        api_keys=keys,
        auth_logs=[AuthLogRead.model_validate(row) for row in logs],
    )
    return payload.model_dump(mode="json", by_alias=True)


async def delete_own_account(
    session: AsyncSession, store: SessionStore, user_id: uuid.UUID
) -> None:
    """Delete the caller's own account and revoke all active sessions."""
    user = await get_active_user_with_access(session, user_id)
    if user is None:
        raise NotFoundError("user_not_found", "User not found")
    if user.role.name == ADMIN_ROLE:
        other_admins = (
            await session.scalar(
                select(func.count())
                .select_from(User)
                .join(Role, User.role_id == Role.id)
                .where(
                    Role.name == ADMIN_ROLE,
                    User.is_active.is_(True),
                    User.id != user_id,
                )
            )
            or 0
        )
        if other_admins == 0:
            raise ConflictError(
                "last_admin_protected",
                "The last active admin account cannot be deleted",
            )
    await session.execute(delete(AuthLog).where(AuthLog.user_id == user_id))
    await session.delete(user)
    await session.commit()
    revoke_user_sessions(store, user_id)

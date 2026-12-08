"""Chats and messages of one user; every function takes the owner id."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.tutor.models import TutorChat, TutorMessage

TITLE_CHARS = 60
type NewMessage = tuple[str, str, dict[str, Any]]  # role, content, data


async def create_chat(
    session: AsyncSession, user_id: uuid.UUID, title: str = ""
) -> TutorChat:
    chat = TutorChat(user_id=user_id, title=title)
    session.add(chat)
    await session.commit()
    await session.refresh(chat)
    return chat


async def get_chat(
    session: AsyncSession, user_id: uuid.UUID, chat_id: uuid.UUID
) -> TutorChat:
    chat = await session.get(TutorChat, chat_id)
    if chat is None or chat.user_id != user_id:
        raise NotFoundError("chat_not_found", "Chat not found")
    return chat


async def list_chats(
    session: AsyncSession, user_id: uuid.UUID, limit: int, offset: int
) -> tuple[list[TutorChat], int]:
    where = TutorChat.user_id == user_id
    total = await session.scalar(
        select(func.count()).select_from(TutorChat).where(where)
    )
    rows = await session.scalars(
        select(TutorChat)
        .where(where)
        .order_by(TutorChat.updated_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(rows), total or 0


async def delete_chat(
    session: AsyncSession, user_id: uuid.UUID, chat_id: uuid.UUID
) -> None:
    await session.delete(await get_chat(session, user_id, chat_id))
    await session.commit()


async def list_messages(
    session: AsyncSession, chat_id: uuid.UUID
) -> list[TutorMessage]:
    rows = await session.scalars(
        select(TutorMessage)
        .where(TutorMessage.chat_id == chat_id)
        .order_by(TutorMessage.seq)
    )
    return list(rows)


async def add_messages(
    session: AsyncSession,
    user_id: uuid.UUID,
    chat_id: uuid.UUID,
    items: list[NewMessage],
) -> list[TutorMessage]:
    """Append messages in order; the first user text titles an untitled chat."""
    chat = await get_chat(session, user_id, chat_id)
    last = await session.scalar(
        select(func.max(TutorMessage.seq)).where(TutorMessage.chat_id == chat_id)
    )
    saved = [
        TutorMessage(
            chat_id=chat_id,
            seq=(last if last is not None else -1) + i + 1,
            role=role,
            content=content,
            data=data,
        )
        for i, (role, content, data) in enumerate(items)
    ]
    session.add_all(saved)
    if not chat.title and items and items[0][0] == "user":
        chat.title = items[0][1][:TITLE_CHARS]
    chat.updated_at = datetime.now(UTC)
    await session.commit()
    return saved


def history(rows: list[TutorMessage]) -> list[dict[str, Any]]:
    """The saved messages as the model's internal message dicts."""
    out: list[dict[str, Any]] = []
    for row in rows:
        if row.role == "tool":
            out.append(
                {
                    "role": "tool",
                    "toolCallId": row.data["toolCallId"],
                    "content": row.content,
                }
            )
        elif row.role == "assistant":
            out.append(
                {
                    "role": "assistant",
                    "content": row.content,
                    "toolCalls": row.data.get("toolCalls", []),
                }
            )
        else:
            out.append({"role": "user", "content": row.content})
    return out


def visible(rows: list[TutorMessage]) -> list[TutorMessage]:
    """What the student sees: his messages and the final answers, not tool traffic."""
    return [
        r
        for r in rows
        if r.role == "user" or (r.role == "assistant" and not r.data.get("toolCalls"))
    ]

"""Flashcards of one user: CRUD, spaced-repetition review, generation."""

import uuid
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import case, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError, UnprocessableError
from app.exams.service import ModelFailedError, _ask  # shared JSON retry loop
from app.files import service as files
from app.flashcards.models import Flashcard, FlashcardReview
from app.flashcards.scheduler import Grade
from app.flashcards.scheduler import review as next_state
from app.flashcards.schemas import (
    DeckSummary,
    FlashcardCreate,
    FlashcardPatch,
    GenerateBody,
    GeneratedCards,
)
from app.tutor.model import ChatModel
from app.tutor.tools import wrap_note

NOTE_CHARS = 20000  # per file, as in the exams
FRONT_CHARS = 300
BACK_CHARS = 1200
PROMPT = Path(__file__).parent / "prompts" / "10-generate.md"


async def _check_area(
    session: AsyncSession, user_id: uuid.UUID, area_id: uuid.UUID | None
) -> None:
    if area_id is None:
        return
    area = await files.get_visible_entry(session, user_id, area_id)
    if area.kind != "folder":
        raise NotFoundError("file_not_found", "File or folder not found")


async def get_card(
    session: AsyncSession, user_id: uuid.UUID, card_id: uuid.UUID
) -> Flashcard:
    card = await session.get(Flashcard, card_id)
    if card is None or card.user_id != user_id:
        raise NotFoundError("flashcard_not_found", "Flashcard not found")
    return card


async def create_card(
    session: AsyncSession, user_id: uuid.UUID, data: FlashcardCreate
) -> Flashcard:
    await _check_area(session, user_id, data.area_folder_id)
    card = Flashcard(
        user_id=user_id,
        front=data.front,
        back=data.back,
        area_folder_id=data.area_folder_id,
    )
    session.add(card)
    await session.commit()
    await session.refresh(card)
    return card


async def update_card(
    session: AsyncSession,
    user_id: uuid.UUID,
    card_id: uuid.UUID,
    data: FlashcardPatch,
) -> Flashcard:
    card = await get_card(session, user_id, card_id)
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(card, field, value)
    await session.commit()
    await session.refresh(card)
    return card


async def delete_card(
    session: AsyncSession, user_id: uuid.UUID, card_id: uuid.UUID
) -> None:
    await session.delete(await get_card(session, user_id, card_id))
    await session.commit()


async def delete_deck(
    session: AsyncSession, user_id: uuid.UUID, area_folder_id: uuid.UUID | None
) -> None:
    """Delete the user's deck (None = no area); review stats stay."""
    where = Flashcard.user_id == user_id
    where = where & (
        Flashcard.area_folder_id.is_(None)
        if area_folder_id is None
        else Flashcard.area_folder_id == area_folder_id
    )
    await session.execute(delete(Flashcard).where(where))
    await session.commit()


async def review_card(
    session: AsyncSession, user_id: uuid.UUID, card_id: uuid.UUID, grade: Grade
) -> Flashcard:
    card = await get_card(session, user_id, card_id)
    session.add(
        FlashcardReview(
            user_id=user_id,
            card_id=card.id,
            area_folder_id=card.area_folder_id,
            grade=grade,
            interval_before=card.interval_days,
        )
    )
    state = next_state(
        card.interval_days, card.ease, card.reps, grade, datetime.now(UTC)
    )
    card.interval_days, card.ease = state.interval_days, state.ease
    card.reps, card.due_at = state.reps, state.due_at
    await session.commit()
    await session.refresh(card)
    return card


async def list_cards(
    session: AsyncSession,
    user_id: uuid.UUID,
    limit: int,
    offset: int,
    area_folder_id: uuid.UUID | None = None,
    due: bool = False,
) -> tuple[list[Flashcard], int]:
    where = Flashcard.user_id == user_id
    if area_folder_id is not None:
        where = where & (Flashcard.area_folder_id == area_folder_id)
    if due:
        where = where & (Flashcard.due_at <= datetime.now(UTC))
    total = await session.scalar(
        select(func.count()).select_from(Flashcard).where(where)
    )
    rows = await session.scalars(
        select(Flashcard)
        .where(where)
        .order_by(Flashcard.due_at, Flashcard.id)
        .limit(limit)
        .offset(offset)
    )
    return list(rows), total or 0


async def summary(session: AsyncSession, user_id: uuid.UUID) -> list[DeckSummary]:
    overdue = func.count(case((Flashcard.due_at <= datetime.now(UTC), 1)))
    rows = await session.execute(
        select(Flashcard.area_folder_id, func.count(), overdue)
        .where(Flashcard.user_id == user_id)
        .group_by(Flashcard.area_folder_id)
    )
    return [DeckSummary(area_folder_id=a, total=t, due=d) for a, t, d in rows]


async def generate(
    session: AsyncSession,
    user_id: uuid.UUID,
    data: GenerateBody,
    model: ChatModel,
    data_dir: Path,
) -> list[Flashcard]:
    """Cards from the notes; fronts the user already has in that area are dropped."""
    await _check_area(session, user_id, data.area_folder_id)
    notes = await files.load_sources(
        session, user_id, data_dir, data.note_ids, max_chars=NOTE_CHARS
    )
    if not notes:
        raise UnprocessableError("no_sources", "There are no md or pdf files to read")
    notes_text = "\n\n".join(wrap_note(n.id, n.title, n.text, n.path) for n in notes)
    generated = await _ask(
        model,
        PROMPT.read_text(encoding="utf-8").strip(),
        f"Scrivi {data.count} flashcard.\n\nAppunti:\n\n{notes_text}",
        GeneratedCards,
        "generation_failed",
    )
    seen = set(
        await session.scalars(
            select(func.lower(Flashcard.front)).where(
                Flashcard.user_id == user_id,
                Flashcard.area_folder_id == data.area_folder_id
                if data.area_folder_id
                else Flashcard.area_folder_id.is_(None),
            )
        )
    )
    cards: list[Flashcard] = []
    for g in generated.cards:
        front, back = g.front.strip()[:FRONT_CHARS], g.back.strip()[:BACK_CHARS]
        if not front or not back or front.lower() in seen:
            continue
        seen.add(front.lower())
        cards.append(
            Flashcard(
                user_id=user_id,
                front=front,
                back=back,
                area_folder_id=data.area_folder_id,
                source_file_id=notes[0].id if len(notes) == 1 else None,
            )
        )
    if not generated.cards:
        raise ModelFailedError("generation_failed", "The model returned no cards")
    cards = cards[: data.count]
    session.add_all(cards)
    await session.commit()
    for c in cards:
        await session.refresh(c)
    return cards
